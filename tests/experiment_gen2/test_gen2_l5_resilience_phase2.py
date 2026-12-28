"""Phase 2 resilience tests for Gen II-L5 storage guards (real SQLite WAL + subprocesses)."""

from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

from beta_engine.experiment_gen2.l5_resilience_guard import (
    CompactOptions,
    L5RetryPolicy,
    L5StorageFault,
    L5StorageFaultError,
    busy_retry_delay_seconds,
    classify_l5_sqlite_error,
    commit_revision_atomic_safe,
    compact_cold_safe,
    configure_l5_busy_timeout,
    preflight_draft_recovery,
    run_with_busy_retry,
)
from beta_engine.experiment_gen2.l5store import HEADER_L5, XZ_MAGIC, L5Store
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    draft_link_of,
    sha,
    u_text,
)

RUN_ID = "run-p2"
BRANCH_ID = "branch-1"


def _xz_friendly_text(seed: int) -> str:
    block = "".join(hashlib.sha256(f"{seed}:{i}".encode()).hexdigest()[:16] for i in range(2500))
    return block + block


def _header(revision_id: str, sequence: int, parent: tuple[str | None, str | None]) -> dict:
    return {
        "format": HEADER_L5, "run_id": RUN_ID, "revision_id": revision_id,
        "branch_id": BRANCH_ID, "sequence": sequence, "parent_revision_id": parent[0],
        "parent_root": parent[1], "summary": "0" * 64, "components": {}, "top": {}, "steps": [],
    }


def _new_store(tmp_path: Path, name: str = "l5.db") -> tuple[Path, L5Store]:
    db_path = tmp_path / name
    return db_path, L5Store(db_path, create=True, run_id=RUN_ID)


def _insert_draft(store: L5Store, base_root: str, parent_link: str, spec: tuple[int, str]) -> str:
    seq, action = spec
    body = u_text({"request": {"command": {"action": action}}, "components": []})
    link = draft_link_of(RUN_ID, BRANCH_ID, base_root, parent_link, seq, sha(body))
    store.db.execute(
        "INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)",
        (BRANCH_ID, seq, base_root, parent_link, link, body.encode()),
    )
    return link


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    src = str(Path(__file__).resolve().parents[2] / "src")
    env["PYTHONPATH"] = f"{src}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else src
    return env


def _spawn_lock_holder(db_path: Path, hold_seconds: float | None) -> subprocess.Popen[str]:
    hold_expr = f"time.sleep({hold_seconds!r})" if hold_seconds is not None else "sys.stdin.readline()"
    code = (
        "import sqlite3, sys, time\n"
        f"db = sqlite3.connect({str(db_path)!r}, isolation_level=None)\n"
        "db.execute('BEGIN IMMEDIATE'); print('LOCKED', flush=True)\n"
        f"{hold_expr}\n"
        "db.execute('ROLLBACK'); db.close()\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", code],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=_child_env(),
    )
    assert proc.stdout is not None and proc.stdout.readline().strip() == "LOCKED"
    return proc


def _fake_sqlite_err(msg: str, code: int | None = None, name: str | None = None) -> sqlite3.Error:
    err = sqlite3.OperationalError(msg)
    if code is not None:
        err.sqlite_errorcode = code  # type: ignore[attr-defined]
    if name is not None:
        err.sqlite_errorname = name  # type: ignore[attr-defined]
    return err


def _assert_blobs_equal(store: L5Store, digests: list[str]) -> None:
    assert [store.get_blob(d) for d in digests] == [_xz_friendly_text(i) for i in range(len(digests))]


@pytest.mark.pr_critical
@pytest.mark.parametrize(
    ("exc", "expected_kind", "expected_recoverable"),
    [
        (_fake_sqlite_err("database or disk is full", 13, "SQLITE_FULL"), "storage_full", True),
        (_fake_sqlite_err("snapshot busy", 517, "SQLITE_BUSY_SNAPSHOT"), "storage_busy", True),
        (_fake_sqlite_err("table locked", 6, "SQLITE_LOCKED"), "storage_busy", True),
        (_fake_sqlite_err("disk I/O error", 10, "SQLITE_IOERR"), "storage_io", False),
        (_fake_sqlite_err("malformed", 11, "SQLITE_CORRUPT"), "storage_corrupt", False),
        (_fake_sqlite_err("file is not a database", 26, "SQLITE_NOTADB"), "storage_corrupt", False),
        (_fake_sqlite_err("generic failure", 1, "SQLITE_ERROR"), "storage_other", False),
        (_fake_sqlite_err("Database is locked"), "storage_busy", True),
        (_fake_sqlite_err("hit max_page_count limit"), "storage_full", True),
        (_fake_sqlite_err("disk i/o error on read"), "storage_io", False),
        (_fake_sqlite_err("database disk image is malformed"), "storage_corrupt", False),
    ],
)
def test_classify_l5_sqlite_error(exc: sqlite3.Error, expected_kind: str, expected_recoverable: bool) -> None:
    fault = classify_l5_sqlite_error(exc)
    assert (fault.kind, fault.recoverable) == (expected_kind, expected_recoverable)


@pytest.mark.pr_critical
def test_retry_policy_backoff_and_validation() -> None:
    policy = L5RetryPolicy(busy_timeout_ms=100, max_attempts=4, base_delay_ms=10, max_delay_ms=35)
    assert [busy_retry_delay_seconds(i, policy) for i in range(1, 5)] == [0.01, 0.02, 0.035, 0.035]
    with pytest.raises(ValueError):
        L5RetryPolicy(max_attempts=0)
    with pytest.raises(ValueError):
        CompactOptions(batch=0)
    with pytest.raises(ValueError):
        CompactOptions(preset=10)


@pytest.mark.pr_critical
def test_retry_skips_non_busy_and_preserves_wrapped_error() -> None:
    attempts = 0

    def _fail_full() -> None:
        nonlocal attempts
        attempts += 1
        raise _fake_sqlite_err("disk is full", 13, "SQLITE_FULL")

    with pytest.raises(L5StorageFaultError) as info:
        run_with_busy_retry(_fail_full, L5RetryPolicy(max_attempts=3, base_delay_ms=0))
    assert (info.value.fault.kind, attempts) == ("storage_full", 1)

    wrapped = L5StorageFaultError(L5StorageFault("storage_busy", 5, True, "locked"))
    with pytest.raises(L5StorageFaultError) as same:
        run_with_busy_retry(lambda: (_ for _ in ()).throw(wrapped), L5RetryPolicy(max_attempts=1))
    assert same.value is wrapped
    assert same.value.__cause__ is None


@pytest.mark.pr_critical
def test_compact_cold_sqlite_full_and_recovery(tmp_path: Path) -> None:
    _, store = _new_store(tmp_path, "compact_full.db")
    try:
        digests = [store.put_blob(_xz_friendly_text(i)) for i in range(4)]
        page_count = store.db.execute("PRAGMA page_count").fetchone()[0]
        store.db.execute(f"PRAGMA max_page_count={page_count}")
        with pytest.raises(sqlite3.OperationalError) as raw_full:
            store.compact_cold(digests, preset=6, batch=4)
        assert getattr(raw_full.value, "sqlite_errorcode", None) == 13
        # SQLite may already have rolled back SQLITE_FULL on WAL UPDATE.
        assert not store.db.in_transaction
        with pytest.raises(L5StorageFaultError) as safe_full:
            compact_cold_safe(store, digests, CompactOptions(preset=6, batch=4))
        assert safe_full.value.fault.kind == "storage_full"
        assert not store.db.in_transaction
        _assert_blobs_equal(store, digests)

        store.db.execute(f"PRAGMA max_page_count={page_count + 100}")
        stats = compact_cold_safe(store, digests, CompactOptions(preset=6, batch=4))
        assert stats["recompressed"] == 4
        assert stats["bytes_after"] < stats["bytes_before"]
        bodies = [store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (d,)).fetchone()[0] for d in digests]
        assert all(b[:6] == XZ_MAGIC for b in bodies)
        _assert_blobs_equal(store, digests)
    finally:
        store.close()


@pytest.mark.pr_critical
def test_compact_cold_abort_dangling_tx_defect_and_safe_fix(tmp_path: Path) -> None:
    _, store = _new_store(tmp_path, "compact_abort.db")
    try:
        digests = [store.put_blob(_xz_friendly_text(i)) for i in range(2)]
        bodies = "SELECT digest, body FROM l5_blobs ORDER BY digest"
        before = store.db.execute(bodies).fetchall()
        # Abort the second UPDATE only, independent of the order SQLite returns the two blobs.
        store.db.execute(
            "CREATE TRIGGER abort_mid_batch BEFORE UPDATE ON l5_blobs "
            "WHEN EXISTS (SELECT 1 FROM l5_blobs WHERE substr(body, 1, 6) = X'FD377A585A00') "
            "BEGIN SELECT RAISE(ABORT, 'simulated mid-batch abort'); END"
        )
        with pytest.raises(sqlite3.IntegrityError, match="simulated mid-batch abort"):
            store.compact_cold(digests, preset=6, batch=2)
        assert not store.db.in_transaction
        assert store.db.execute(bodies).fetchall() == before

        with pytest.raises(L5StorageFaultError):
            compact_cold_safe(store, digests, CompactOptions(preset=6, batch=2))
        assert not store.db.in_transaction
        assert store.db.execute(bodies).fetchall() == before
        store.db.execute("DROP TRIGGER abort_mid_batch")
        assert store.compact_cold(digests, batch=2)["recompressed"] == 2
        _assert_blobs_equal(store, digests)
        assert store.put_blob("post-abort-write-ok")
    finally:
        store.close()


@pytest.mark.pr_critical
def test_compact_cold_preserves_callers_transaction(tmp_path: Path) -> None:
    _, store = _new_store(tmp_path)
    try:
        digest = store.put_blob(_xz_friendly_text(0))
        store.db.execute("BEGIN IMMEDIATE")
        pending = store.put_blob("caller-pending")
        with pytest.raises(sqlite3.OperationalError, match="within a transaction"):
            store.compact_cold([digest])
        assert store.db.in_transaction and store.has_blob(pending)
        store.db.execute("ROLLBACK")
        assert not store.has_blob(pending)
        assert store.compact_cold([digest])["recompressed"] == 1
    finally:
        store.close()


@pytest.mark.pr_critical
def test_busy_timeout_and_retry_across_child_subprocess(tmp_path: Path) -> None:
    db_path, store = _new_store(tmp_path, "busy.db")
    try:
        configure_l5_busy_timeout(store, 0)
        holder = _spawn_lock_holder(db_path, hold_seconds=None)
        try:
            with pytest.raises(sqlite3.OperationalError) as raw_busy:
                store.put_blob("blocked-no-retry")
            assert classify_l5_sqlite_error(raw_busy.value).kind == "storage_busy"
            assert not store.has_blob(sha("blocked-no-retry"))
            exhaust = L5RetryPolicy(busy_timeout_ms=15, max_attempts=2, base_delay_ms=5, max_delay_ms=10)
            configure_l5_busy_timeout(store, exhaust.busy_timeout_ms)
            with pytest.raises(L5StorageFaultError) as info:
                run_with_busy_retry(lambda: store.put_blob("blocked-exhausted"), exhaust)
            assert info.value.fault.kind == "storage_busy"
            assert info.value.fault.recoverable
            assert not store.has_blob(sha("blocked-exhausted"))
        finally:
            assert holder.stdin is not None
            holder.stdin.write("\n")
            holder.stdin.flush()
            holder.wait(timeout=5)

        timed_holder = _spawn_lock_holder(db_path, hold_seconds=0.15)
        try:
            policy = L5RetryPolicy(busy_timeout_ms=60, max_attempts=6, base_delay_ms=10, max_delay_ms=40)
            configure_l5_busy_timeout(store, policy.busy_timeout_ms)
            t0 = time.monotonic()
            digest = run_with_busy_retry(lambda: store.put_blob("retry-succeeded"), policy)
            assert time.monotonic() - t0 >= 0.05
            assert store.get_blob(digest) == "retry-succeeded"
        finally:
            timed_holder.wait(timeout=5)
    finally:
        store.close()


@pytest.mark.pr_critical
def test_commit_revision_atomic_safe_cas_and_busy(tmp_path: Path) -> None:
    db_path, store = _new_store(tmp_path, "commit_cas.db")
    try:
        r1 = commit_revision_atomic_safe(store, _header("rev-1", 1, (None, None)))
        with pytest.raises(G2ConflictError):
            commit_revision_atomic_safe(store, _header("rev-cas", 2, ("rev-1", r1)), ("rev-1", "f" * 64))
        assert not store.db.in_transaction
        assert store.revision_root("rev-cas") is None

        holder = sqlite3.connect(str(db_path), isolation_level=None)
        configure_l5_busy_timeout(store, 0)
        try:
            holder.execute("BEGIN IMMEDIATE")
            with pytest.raises(L5StorageFaultError) as busy:
                commit_revision_atomic_safe(store, _header("rev-busy", 2, ("rev-1", r1)), ("rev-1", r1))
            assert busy.value.fault.kind == "storage_busy"
            assert not store.db.in_transaction
        finally:
            holder.execute("ROLLBACK")
            holder.close()
        assert store.branch_head(RUN_ID, BRANCH_ID) == ("rev-1", r1)
    finally:
        store.close()


@pytest.mark.pr_critical
def test_commit_revision_atomic_safe_sqlite_full(tmp_path: Path) -> None:
    _, store = _new_store(tmp_path, "commit_full.db")
    try:
        r1 = commit_revision_atomic_safe(store, _header("rev-1", 1, (None, None)))
        page_count = store.db.execute("PRAGMA page_count").fetchone()[0]
        store.db.execute(f"PRAGMA max_page_count={page_count}")
        large_hdr = _header("rev-full", 2, ("rev-1", r1))
        large_hdr["change_summary"] = {"pad": "x" * 20000}
        with pytest.raises(L5StorageFaultError) as full:
            commit_revision_atomic_safe(store, large_hdr, ("rev-1", r1))
        assert full.value.fault.kind == "storage_full"
        assert not store.db.in_transaction
        assert store.revision_root("rev-full") is None
        assert store.branch_head(RUN_ID, BRANCH_ID) == ("rev-1", r1)
    finally:
        store.close()


def _run_crash_child(script: str) -> None:
    res = subprocess.run([sys.executable, "-c", script], check=False, env=_child_env(), timeout=10)
    assert res.returncode == 137


def test_subprocess_crash_mid_compact_and_mid_commit(tmp_path: Path) -> None:
    db_path, store = _new_store(tmp_path, "crash.db")
    digests = [store.put_blob(_xz_friendly_text(i)) for i in range(2)]
    r1 = commit_revision_atomic_safe(store, _header("rev-1", 1, (None, None)))
    store.close()

    preamble = (
        "import os\n"
        "from beta_engine.experiment_gen2.l5store import HEADER_L5, L5Store\n"
        "from beta_engine.experiment_gen2.l5_resilience_guard import compact_cold_safe, commit_revision_atomic_safe\n"
        "class CrashProxy:\n"
        "    def __init__(self, db): self._db = db\n"
        "    def __getattr__(self, n): return getattr(self._db, n)\n"
        "    def execute(self, sql, *args):\n"
        "        if sql == 'COMMIT': os._exit(137)\n"
        "        return self._db.execute(sql, *args)\n"
        f"s = L5Store({str(db_path)!r}, run_id={RUN_ID!r})\n"
        "s.db = CrashProxy(s.db)\n"
    )
    _run_crash_child(preamble + f"compact_cold_safe(s, {digests!r})\n")
    _run_crash_child(
        preamble
        + f"hdr = {{'format': HEADER_L5, 'run_id': {RUN_ID!r}, 'revision_id': 'rev-crash', "
        + f"'branch_id': {BRANCH_ID!r}, 'sequence': 2, 'parent_revision_id': 'rev-1', "
        + f"'parent_root': {r1!r}, 'summary': '0'*64, 'components': {{}}, 'top': {{}}, 'steps': []}}\n"
        + f"commit_revision_atomic_safe(s, hdr, ('rev-1', {r1!r}))\n"
    )

    reopened = L5Store(db_path, run_id=RUN_ID)
    try:
        _assert_blobs_equal(reopened, digests)
        assert reopened.branch_head(RUN_ID, BRANCH_ID) == ("rev-1", r1)
        assert reopened.revision_root("rev-crash") is None
    finally:
        reopened.close()


@pytest.mark.pr_critical
def test_preflight_draft_recovery_statuses_non_mutating(tmp_path: Path) -> None:
    _, store = _new_store(tmp_path, "drafts.db")
    try:
        r1 = commit_revision_atomic_safe(store, _header("rev-1", 1, (None, None)))
        assert preflight_draft_recovery(store, BRANCH_ID).status == "empty"
        link1 = _insert_draft(store, r1, GENESIS, (1, "next-slot"))
        _insert_draft(store, r1, link1, (2, "transition"))
        before_rows = store.db.execute("SELECT * FROM l5_drafts ORDER BY seq").fetchall()
        ok = preflight_draft_recovery(store, BRANCH_ID)
        assert (ok.status, ok.entry_count, ok.base_root, ok.reasons) == ("recoverable", 2, r1, ())
        assert store.db.execute("SELECT * FROM l5_drafts ORDER BY seq").fetchall() == before_rows

        r2 = commit_revision_atomic_safe(store, _header("rev-2", 2, ("rev-1", r1)), ("rev-1", r1))
        stale = preflight_draft_recovery(store, BRANCH_ID)
        assert (stale.status, stale.entry_count, stale.base_root) == ("stale", 2, r1)
        assert stale.reasons == ("draft_base_root_differs_from_head",)

        store.db.execute("UPDATE l5_drafts SET parent_link=? WHERE seq=2", ("a" * 64,))
        corrupt = preflight_draft_recovery(store, BRANCH_ID)
        assert (corrupt.status, corrupt.reasons) == ("corrupt", ("draft_broken_parent_link",))

        store.db.execute("DELETE FROM l5_drafts")
        bad_body = "{not-json"
        bad_link = draft_link_of(RUN_ID, BRANCH_ID, r2, GENESIS, 1, sha(bad_body))
        store.db.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)", (BRANCH_ID, 1, r2, GENESIS, bad_link, bad_body.encode()))
        bad_json = preflight_draft_recovery(store, BRANCH_ID)
        assert (bad_json.status, bad_json.reasons) == ("corrupt", ("draft_body_invalid_json",))
    finally:
        store.close()
