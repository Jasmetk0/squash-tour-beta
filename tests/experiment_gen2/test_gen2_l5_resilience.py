"""Gen II-L5 Resilience Phase 1: diagnostics, fault-injection, and corruption matrix.

Uses real ``L5Store``, real SQLite WAL, real ``ClosedSeq`` / ``Bloom``, and real
child OS subprocesses (``os._exit`` / ``SIGKILL``). Zero mocks of SQLite or
filesystem durability. Pure stdlib + ``beta_engine.experiment_gen2`` (no
``sqlalchemy`` dependency).
"""

from __future__ import annotations

import hashlib
import json
import lzma
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import zlib
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine import storage_check
from beta_engine.experiment_gen2 import l5_storage_health
from beta_engine.experiment_gen2.l2 import CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY
from beta_engine.experiment_gen2.l5_storage_health import (
    SCHEMA_VERSION,
    inspect_l5_storage,
)
from beta_engine.experiment_gen2.l5store import (
    HEADER_L5,
    XZ_MAGIC,
    ClosedSeq,
    L5Store,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    G2IntegrityError,
    draft_link_of,
    sha,
    u_text,
)

RUN_ID = "run-resilience"
BRANCH_ID = "timeline-1"


@pytest.fixture(autouse=True)
def _ample_free_space(monkeypatch):
    usage = shutil._ntuple_diskusage(total=1_000 * 1024**3, used=0, free=100 * 1024**3)
    monkeypatch.setattr(l5_storage_health.shutil, "disk_usage", lambda _path: usage)


def _reason_codes(report: dict) -> set[str]:
    return {reason["code"] for reason in report["reasons"]}


def _file_snapshot(db_path: Path) -> dict[str, tuple[int, str]]:
    """Capture exact size + SHA-256 of database, -wal, and -shm files."""
    snap: dict[str, tuple[int, str]] = {}
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(db_path) + suffix)
        if candidate.exists():
            data = candidate.read_bytes()
            snap[candidate.name] = (len(data), hashlib.sha256(data).hexdigest())
    return snap


def _make_header(
    *,
    run_id: str = RUN_ID,
    branch_id: str = BRANCH_ID,
    revision_id: str,
    sequence: int,
    parent_revision_id: str | None,
    parent_root: str | None,
    summary_digest: str,
    components: dict[str, str],
    top: dict[str, str | None],
    steps: list[str],
) -> dict:
    return {
        "format": HEADER_L5,
        "run_id": run_id,
        "revision_id": revision_id,
        "branch_id": branch_id,
        "sequence": sequence,
        "parent_revision_id": parent_revision_id,
        "parent_root": parent_root,
        "kind": "calendar_tour_authority",
        "payload_schema_version": "test.v1",
        "change_summary": {"kind": "calendar_tour_authority", "summary": "fixture"},
        "top": top,
        "components": components,
        "summary": summary_digest,
        "steps": steps,
        "tour_fingerprint": digest_text(f"tour:{revision_id}"),
        "checkpoint_fingerprint": digest_text(f"cp:{revision_id}"),
    }


def _xz_favorable_payload(seed_label: str) -> str:
    """Deterministic text where xz (large window) beats zlib (32 KB window)."""
    block = "".join(
        hashlib.sha256(f"{seed_label}:{i}".encode()).hexdigest() for i in range(620)
    )  # ~39.7 KB, exceeds zlib's 32 KB sliding window
    return u_text({"kind": "receipt", "id": seed_label, "part_a": block, "part_b": block})


def _build_healthy_store(
    path: Path,
    *,
    run_id: str = RUN_ID,
    compact_cold: bool = False,
    with_draft: bool = False,
    with_fork: bool = False,
) -> dict:
    """Create a realistic L5 store with frozen Bloom page, tail segment, index, and 2+ revisions."""
    store = L5Store(path, create=True, run_id=run_id)
    try:
        # Build compressible closed element blobs where xz strictly beats zlib.
        cold_digests: list[str] = []
        seq = ClosedSeq("tour.receipts")
        page_keys = [f"cmd:c-{i:03d}" for i in range(4)]
        page_elems = [
            store.put_blob(_xz_favorable_payload(k))
            for k in page_keys
        ]
        cold_digests.extend(page_elems)
        seg_frozen = seq.append(store, page_elems, page_keys, start=0)
        seq._freeze(store)  # real frozen page with authenticated Bloom filter

        tail_keys = [f"cmd:t-{i:03d}" for i in range(2)]
        tail_elems = [
            store.put_blob(_xz_favorable_payload(k))
            for k in tail_keys
        ]
        cold_digests.extend(tail_elems)
        seg_tail = seq.append(store, tail_elems, tail_keys, start=len(page_elems))

        # Index rows (unauthenticated locator cache).
        index_rows = [
            ("cmd", k.split(":", 1)[1], seg_frozen, i) for i, k in enumerate(page_keys)
        ] + [
            ("cmd", k.split(":", 1)[1], seg_tail, i) for i, k in enumerate(tail_keys)
        ]
        store.index_put(index_rows)

        # Component manifests referencing real window blobs.
        root_tour = store.put_blob(u_text({"root": "tour"}))
        root_cp = store.put_blob(u_text({"root": "cp"}))
        win_event = store.put_blob(u_text({"event": "slot-1"}))
        win_receipt = store.put_blob(u_text({"receipt": "r-open"}))

        components = {
            TOUR_KEY: store.put_blob(
                u_text({
                    "kind": "g2.l5.fp.tour.v1",
                    "root_tour": root_tour,
                    "seqs": {"tour.receipts": {"window": [win_receipt]}},
                })
            ),
            CP_KEY: store.put_blob(
                u_text({
                    "kind": "g2.l5.fp.checkpoint.v1",
                    "root_cp": root_cp,
                    "seqs": {"cp.events": {"window": [win_event]}},
                })
            ),
            LIFECYCLE_KEY: store.put_blob(
                u_text({"kind": "g2.l5.list.lifecycle.states.v1", "seqs": {"lifecycle.states": {"window": []}}})
            ),
            HEALTH_KEY: store.put_blob(
                u_text({"kind": "g2.l5.list.health.states.v1", "seqs": {"health.states": {"window": []}}})
            ),
        }
        top = {"run": store.put_blob(u_text({"run_id": run_id})), "optional": None}
        summary = store.put_blob(
            u_text({
                "kind": "g2.l5.summary.v1",
                "closing_policy": "g2.l5.closing.v1",
                "closed": {"tour.receipts": seq.to_json()},
            })
        )
        step1 = store.put_blob(u_text({"action": "next-slot", "n": 1}))
        step2 = store.put_blob(u_text({"action": "next-slot", "n": 2}))

        h1 = _make_header(
            run_id=run_id,
            branch_id=BRANCH_ID,
            revision_id="rev-0001",
            sequence=1,
            parent_revision_id=None,
            parent_root=None,
            summary_digest=summary,
            components=components,
            top=top,
            steps=[step1],
        )
        h2 = _make_header(
            run_id=run_id,
            branch_id=BRANCH_ID,
            revision_id="rev-0002",
            sequence=2,
            parent_revision_id="rev-0001",
            parent_root=None,  # filled below
            summary_digest=summary,
            components=components,
            top=top,
            steps=[step2],
        )
        store.db.execute("BEGIN IMMEDIATE")
        r1 = store.put_revision(h1)
        h2["parent_root"] = r1
        r2 = store.put_revision(h2)
        store.move_branch(run_id, BRANCH_ID, "rev-0002", r2)
        if with_fork:
            hf = _make_header(
                run_id=run_id,
                branch_id="timeline-2",
                revision_id="rev-f001",
                sequence=1,
                parent_revision_id="rev-0001",
                parent_root=r1,
                summary_digest=summary,
                components=components,
                top=top,
                steps=[],
            )
            rf = store.put_revision(hf)
            store.move_branch(run_id, "timeline-2", "rev-f001", rf)
        store.db.execute("COMMIT")

        compact_stats = None
        if compact_cold:
            compact_stats = store.compact_cold(cold_digests, batch=2)
            assert compact_stats["recompressed"] > 0

        if with_draft:
            _insert_draft_chain(store.db, run_id, BRANCH_ID, r2, count=2)

        return {
            "r1": r1,
            "r2": r2,
            "summary": summary,
            "seg_frozen": seg_frozen,
            "seg_tail": seg_tail,
            "page_digest": seq.pages[0],
            "cold_digests": cold_digests,
            "page_keys": page_keys,
            "tail_keys": tail_keys,
            "win_event": win_event,
            "root_tour": root_tour,
            "step2": step2,
            "compact_stats": compact_stats,
        }
    finally:
        store.close()


def _insert_draft_chain(
    conn: sqlite3.Connection,
    run_id: str,
    branch_id: str,
    base_root: str,
    *,
    count: int = 2,
) -> list[tuple[int, str, str]]:
    parent = GENESIS
    inserted: list[tuple[int, str, str]] = []
    for seq in range(1, count + 1):
        body = u_text({"request": {"action": "next-slot", "seq": seq}, "components": ["calendar_tour_authority"]})
        link = draft_link_of(run_id, branch_id, base_root, parent, seq, sha(body))
        conn.execute(
            "INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)",
            (branch_id, seq, base_root, parent, link, body.encode("utf-8")),
        )
        inserted.append((seq, parent, link))
        parent = link
    conn.commit()
    return inserted


def _recompute_header_blob(conn: sqlite3.Connection, revision_id: str, header: dict) -> str:
    raw = u_text(header)
    root = digest_text(raw)
    conn.execute("UPDATE l5_revisions SET root=?, header=? WHERE revision_id=?", (root, raw.encode("utf-8"), revision_id))
    conn.commit()
    return root


# ---------------------------------------------------------------------------
# 1. Atomic Save & SQLITE_FULL fault injection
# ---------------------------------------------------------------------------

def test_sqlite_full_during_put_blob_transaction_and_compact_cold(tmp_path, monkeypatch):
    db_path = tmp_path / "full.gen2.sqlite"
    info = _build_healthy_store(db_path)

    # Current page count so G2_L5_MAX_PAGES hits real SQLITE_FULL on growth.
    with closing(sqlite3.connect(db_path)) as conn:
        current_pages = conn.execute("PRAGMA page_count").fetchone()[0]

    monkeypatch.setenv("G2_L5_MAX_PAGES", str(current_pages))
    store = L5Store(db_path, run_id=RUN_ID)
    try:
        # (a) SQLITE_FULL during put_blob (incompressible random-like payload exceeds free pages).
        big_text = json.dumps({"noise": hashlib.sha256(b"seed").hexdigest() + os.urandom(65536).hex()})
        with pytest.raises(sqlite3.OperationalError, match="full"):
            store.put_blob(big_text)

        # (b) SQLITE_FULL during BEGIN IMMEDIATE put_revision + move_branch rolls back atomically.
        h3 = _make_header(
            revision_id="rev-0003",
            sequence=3,
            parent_revision_id="rev-0002",
            parent_root=info["r2"],
            summary_digest=info["summary"],
            components={"calendar_tour_authority": info["root_tour"]},
            top={"pad": "x" * 65536},
            steps=[],
        )
        store.db.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="full"):
            r3 = store.put_revision(h3)
            store.move_branch(RUN_ID, BRANCH_ID, "rev-0003", r3, expected=("rev-0002", info["r2"]))
            store.db.execute("COMMIT")
        if store.db.in_transaction:
            store.db.execute("ROLLBACK")
        assert store.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert store.revision_root("rev-0003") is None

        # (c) SQLITE_FULL during compact_cold with a tight page cap leaves DB valid after rollback/reopen.
        with pytest.raises(sqlite3.OperationalError, match="full"):
            store.compact_cold(info["cold_digests"], batch=6)
        if store.db.in_transaction:
            store.db.execute("ROLLBACK")
    finally:
        store.close()

    monkeypatch.delenv("G2_L5_MAX_PAGES", raising=False)
    reopened = L5Store(db_path, run_id=RUN_ID)
    try:
        assert reopened.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert reopened.revision_count() == 2
    finally:
        reopened.close()

    report = inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert report["schema_version"] == SCHEMA_VERSION
    assert report["status"] == "ok", report["reasons"]


# ---------------------------------------------------------------------------
# 2. SQLITE_BUSY contention
# ---------------------------------------------------------------------------

def test_sqlite_busy_contention_and_read_only_health_behavior(tmp_path):
    db_path = tmp_path / "busy.gen2.sqlite"
    info = _build_healthy_store(db_path)

    # Hold BEGIN EXCLUSIVE in a separate subprocess so OS/SQLite lock contention is real.
    holder = subprocess.Popen(
        [
            sys.executable,
            "-c",
            (
                "import sqlite3, sys; "
                "c = sqlite3.connect(sys.argv[1], isolation_level=None); "
                "c.execute('BEGIN EXCLUSIVE'); "
                "c.execute(\"INSERT INTO l5_meta VALUES ('temp_lock', '1')\"); "
                "print('LOCKED', flush=True); "
                "sys.stdin.readline(); "
                "c.execute('ROLLBACK'); "
                "c.close()"
            ),
            str(db_path),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder.stdout is not None and holder.stdout.readline().strip() == "LOCKED"

        # Writer with short busy_timeout fails cleanly with OperationalError (database is locked).
        store = L5Store(db_path, run_id=RUN_ID)
        try:
            store.db.execute("PRAGMA busy_timeout=50")
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                store.put_blob(u_text({"attempt": "during-exclusive-lock"}))
        finally:
            store.close()

        # In WAL mode, a read-only diagnostics reader does NOT block on an active writer;
        # it sees the last committed snapshot cleanly without mutating DB bytes.
        before = _file_snapshot(db_path)
        proc = subprocess.run(
            [sys.executable, "-m", "beta_engine.experiment_gen2.l5_storage_health", str(db_path)],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "PYTHONPATH": os.environ.get("PYTHONPATH", "")},
        )
        assert proc.returncode == 0, proc.stderr
        report = json.loads(proc.stdout)
        assert report["status"] == "ok"
        assert _file_snapshot(db_path) == before
    finally:
        if holder.stdin is not None:
            holder.stdin.write("release\n")
            holder.stdin.flush()
        holder.wait(timeout=10)

    # After lock release, DB is completely intact and healthy (uncommitted temp_lock absent).
    reopened = L5Store(db_path, run_id=RUN_ID)
    try:
        assert reopened.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert reopened.db.execute("SELECT value FROM l5_meta WHERE key='temp_lock'").fetchone() is None
    finally:
        reopened.close()
    ok_report = inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert ok_report["status"] == "ok", ok_report["reasons"]

    # Non-WAL (DELETE journal mode) DB under BEGIN EXCLUSIVE reports database_busy (exit 2).
    non_wal = tmp_path / "busy-delete.gen2.sqlite"
    _build_healthy_store(non_wal)
    with closing(sqlite3.connect(non_wal, isolation_level=None)) as conn:
        conn.execute("PRAGMA journal_mode=DELETE")
    holder2 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            (
                "import sqlite3, sys; "
                "c = sqlite3.connect(sys.argv[1], isolation_level=None); "
                "c.execute('BEGIN EXCLUSIVE'); "
                "print('LOCKED', flush=True); "
                "sys.stdin.readline(); "
                "c.execute('ROLLBACK'); "
                "c.close()"
            ),
            str(non_wal),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder2.stdout is not None and holder2.stdout.readline().strip() == "LOCKED"
        before2 = _file_snapshot(non_wal)
        proc2 = subprocess.run(
            [sys.executable, "-m", "beta_engine.experiment_gen2.l5_storage_health", str(non_wal)],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "PYTHONPATH": os.environ.get("PYTHONPATH", "")},
        )
        assert proc2.returncode == 2, proc2.stderr
        rep2 = json.loads(proc2.stdout)
        assert rep2["status"] == "critical"
        assert "database_busy" in _reason_codes(rep2)
        assert _file_snapshot(non_wal) == before2
    finally:
        if holder2.stdin is not None:
            holder2.stdin.write("release\n")
            holder2.stdin.flush()
        holder2.wait(timeout=10)


# ---------------------------------------------------------------------------
# 3. Abrupt process crash (os._exit & SIGKILL)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("crash_mode", ["os_exit", "sigkill"])
def test_abrupt_process_crash_preserves_last_committed_head(tmp_path, crash_mode):
    db_path = tmp_path / f"crash-{crash_mode}.gen2.sqlite"
    info = _build_healthy_store(db_path)

    child_code = """
import json, os, sys
from beta_engine.experiment_gen2.l5store import HEADER_L5, L5Store, u_text
path, run_id, branch_id, prev_root, mode = sys.argv[1:6]
store = L5Store(path, run_id=run_id)
store.db.execute("BEGIN IMMEDIATE")
blob_d = store.put_blob(u_text({"uncommitted": "should-vanish", "mode": mode}))
header = {
    "format": HEADER_L5, "run_id": run_id, "revision_id": "rev-crash",
    "branch_id": branch_id, "sequence": 3, "parent_revision_id": "rev-0002",
    "parent_root": prev_root, "kind": "calendar_tour_authority",
    "payload_schema_version": "test.v1", "change_summary": {},
    "top": {"x": blob_d}, "components": {}, "summary": blob_d, "steps": [],
    "tour_fingerprint": "0" * 64, "checkpoint_fingerprint": "0" * 64,
}
root = store.put_revision(header)
store.move_branch(run_id, branch_id, "rev-crash", root, expected=("rev-0002", prev_root))
if mode == "os_exit":
    os._exit(137)
print("READY_FOR_SIGKILL", flush=True)
import time
time.sleep(30)
"""
    if crash_mode == "os_exit":
        result = subprocess.run(
            [sys.executable, "-c", child_code, str(db_path), RUN_ID, BRANCH_ID, info["r2"], crash_mode],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 137
    else:
        proc = subprocess.Popen(
            [sys.executable, "-c", child_code, str(db_path), RUN_ID, BRANCH_ID, info["r2"], crash_mode],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert proc.stdout is not None and proc.stdout.readline().strip() == "READY_FOR_SIGKILL"
        os.kill(proc.pid, signal.SIGKILL)
        ret = proc.wait(timeout=10)
        assert ret == -signal.SIGKILL

    # Reopen in a fresh connection and verify recovery leaves HEAD untouched.
    reopened = L5Store(db_path, run_id=RUN_ID)
    try:
        assert reopened.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert reopened.revision_root("rev-crash") is None
        assert reopened.revision_count() == 2
    finally:
        reopened.close()

    report = inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert report["status"] == "ok", report["reasons"]


# ---------------------------------------------------------------------------
# 4. Draft recovery & corrupt draft detection
# ---------------------------------------------------------------------------

def test_draft_valid_and_corruption_variants(tmp_path):
    # Valid draft chain matching runtime_l5.py exact format.
    valid_db = tmp_path / "draft-ok.gen2.sqlite"
    _build_healthy_store(valid_db, with_draft=True)
    report = inspect_l5_storage(valid_db, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert report["status"] == "ok", report["reasons"]
    assert report["drafts"]["total_rows"] == 2
    assert report["drafts"]["ok"] is True

    # Broken parent_link.
    broken_parent = tmp_path / "draft-parent.gen2.sqlite"
    _build_healthy_store(broken_parent, with_draft=True)
    with closing(sqlite3.connect(broken_parent)) as conn:
        conn.execute("UPDATE l5_drafts SET parent_link=? WHERE seq=2", ("f" * 64,))
        conn.commit()
    rep = inspect_l5_storage(broken_parent)
    assert rep["status"] == "critical"
    assert "draft_chain_invalid" in _reason_codes(rep)

    # Non-contiguous seq (1, 3).
    gap_seq = tmp_path / "draft-gap.gen2.sqlite"
    _build_healthy_store(gap_seq, with_draft=True)
    with closing(sqlite3.connect(gap_seq)) as conn:
        conn.execute("UPDATE l5_drafts SET seq=3 WHERE seq=2")
        conn.commit()
    rep = inspect_l5_storage(gap_seq)
    assert rep["status"] == "critical"
    assert "draft_chain_invalid" in _reason_codes(rep)

    # Stale base_root (intact chain referencing older revision r1 != head r2).
    stale_db = tmp_path / "draft-stale.gen2.sqlite"
    info = _build_healthy_store(stale_db)
    with closing(sqlite3.connect(stale_db)) as conn:
        _insert_draft_chain(conn, RUN_ID, BRANCH_ID, info["r1"], count=1)
    rep = inspect_l5_storage(stale_db)
    assert rep["status"] == "warning"
    assert _reason_codes(rep) == {"draft_stale_base_root"}
    assert rep["drafts"]["branches"][0]["stale"] is True
    assert rep["drafts"]["branches"][0]["chain_ok"] is True

    # Orphan branch_id in l5_drafts.
    orphan_db = tmp_path / "draft-orphan.gen2.sqlite"
    info = _build_healthy_store(orphan_db)
    with closing(sqlite3.connect(orphan_db)) as conn:
        _insert_draft_chain(conn, RUN_ID, "ghost-branch", info["r2"], count=1)
    rep = inspect_l5_storage(orphan_db)
    assert rep["status"] == "warning"
    assert _reason_codes(rep) == {"draft_orphan_branch"}

    # Corrupted draft body (invalid JSON + invalid UTF-8).
    bad_json = tmp_path / "draft-bad-json.gen2.sqlite"
    _build_healthy_store(bad_json, with_draft=True)
    with closing(sqlite3.connect(bad_json)) as conn:
        conn.execute("UPDATE l5_drafts SET body=? WHERE seq=1", (b"{not-json",))
        conn.commit()
    rep = inspect_l5_storage(bad_json)
    assert rep["status"] == "critical"
    assert "draft_corrupt_body" in _reason_codes(rep)

    bad_utf8 = tmp_path / "draft-bad-utf8.gen2.sqlite"
    _build_healthy_store(bad_utf8, with_draft=True)
    with closing(sqlite3.connect(bad_utf8)) as conn:
        conn.execute("UPDATE l5_drafts SET body=? WHERE seq=1", (b"\xff\xfe\xfd",))
        conn.commit()
    rep = inspect_l5_storage(bad_utf8)
    assert rep["status"] == "critical"
    assert "draft_corrupt_body" in _reason_codes(rep)


# ---------------------------------------------------------------------------
# 5. Full physical & logical corruption matrix (fail closed)
# ---------------------------------------------------------------------------

def test_blob_corruption_zlib_xz_trailing_bytes_and_missing_ref(tmp_path):
    # Tampered zlib blob bytes.
    zlib_db = tmp_path / "corrupt-zlib.gen2.sqlite"
    info = _build_healthy_store(zlib_db)
    with closing(sqlite3.connect(zlib_db)) as conn:
        raw = bytearray(conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (info["win_event"],)).fetchone()[0])
        raw[-1] ^= 0xFF
        conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (bytes(raw), info["win_event"]))
        conn.commit()
    rep = inspect_l5_storage(zlib_db)
    assert rep["status"] == "critical"
    assert "blob_corrupt" in _reason_codes(rep)
    assert rep["blobs"]["corrupt_count"] == 1
    with closing(L5Store(zlib_db, run_id=RUN_ID)) as store, pytest.raises(G2IntegrityError):
        store.get_blob(info["win_event"])

    # Tampered xz blob bytes (after real compact_cold).
    xz_db = tmp_path / "corrupt-xz.gen2.sqlite"
    info = _build_healthy_store(xz_db, compact_cold=True)
    target = info["cold_digests"][0]
    with closing(sqlite3.connect(xz_db)) as conn:
        body = bytearray(conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (target,)).fetchone()[0])
        assert body[:6] == XZ_MAGIC
        body[len(body) // 2] ^= 0x5A
        conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (bytes(body), target))
        conn.commit()
    rep = inspect_l5_storage(xz_db)
    assert rep["status"] == "critical"
    assert "blob_corrupt" in _reason_codes(rep)
    assert rep["blobs"]["xz_blobs"] > 0
    with closing(L5Store(xz_db, run_id=RUN_ID)) as store, pytest.raises(G2IntegrityError):
        store.get_blob(target)

    # Trailing garbage appended to valid zlib AND valid xz blobs.
    trailing_db = tmp_path / "trailing.gen2.sqlite"
    info = _build_healthy_store(trailing_db, compact_cold=True)
    xz_target = info["cold_digests"][0]
    zlib_target = info["win_event"]
    with closing(sqlite3.connect(trailing_db)) as conn:
        for d in (zlib_target, xz_target):
            body = conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (d,)).fetchone()[0]
            conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body + b"TRAILING", d))
        conn.commit()
    rep = inspect_l5_storage(trailing_db)
    assert rep["status"] == "critical"
    assert "blob_corrupt" in _reason_codes(rep)
    assert rep["blobs"]["corrupt_count"] == 2
    with closing(L5Store(trailing_db, run_id=RUN_ID)) as store:
        for d in (zlib_target, xz_target):
            with pytest.raises(G2IntegrityError, match="trailing"):
                store.get_blob(d)

    # Truncated zlib and xz blobs.
    trunc_db = tmp_path / "truncated.gen2.sqlite"
    info = _build_healthy_store(trunc_db, compact_cold=True)
    with closing(sqlite3.connect(trunc_db)) as conn:
        for d in (info["win_event"], info["cold_digests"][0]):
            body = conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (d,)).fetchone()[0]
            assert len(body) > 10
            conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body[:-5], d))
        conn.commit()
    rep = inspect_l5_storage(trunc_db)
    assert rep["status"] == "critical"
    assert "blob_corrupt" in _reason_codes(rep)
    assert rep["blobs"]["corrupt_count"] == 2

    # Validly compressed blob whose content does not match its SHA-256 digest.
    mismatch_db = tmp_path / "digest-mismatch.gen2.sqlite"
    info = _build_healthy_store(mismatch_db)
    with closing(sqlite3.connect(mismatch_db)) as conn:
        conn.execute(
            "UPDATE l5_blobs SET body=? WHERE digest=?",
            (zlib.compress(b'{"forged":true}', 6), info["win_event"]),
        )
        conn.commit()
    rep = inspect_l5_storage(mismatch_db)
    assert rep["status"] == "critical"
    assert "blob_corrupt" in _reason_codes(rep)

    # Missing referenced blob deleted from l5_blobs (cold segment element digest).
    missing_db = tmp_path / "missing-ref.gen2.sqlite"
    info = _build_healthy_store(missing_db)
    missing_digest = info["cold_digests"][0]
    with closing(sqlite3.connect(missing_db)) as conn:
        conn.execute("DELETE FROM l5_blobs WHERE digest=?", (missing_digest,))
        conn.commit()
    rep = inspect_l5_storage(missing_db)
    assert rep["status"] == "critical"
    assert "blob_missing_ref" in _reason_codes(rep)
    assert missing_digest in rep["blobs"]["missing_refs"]
    with closing(L5Store(missing_db, run_id=RUN_ID)) as store, pytest.raises(G2IntegrityError, match="missing"):
        store.get_blob(missing_digest)

    # Verify real compact_cold produces valid xz (CHECK_NONE) and report counts match.
    healthy_xz = tmp_path / "healthy-xz.gen2.sqlite"
    _build_healthy_store(healthy_xz, compact_cold=True)
    rep = inspect_l5_storage(healthy_xz)
    assert rep["status"] == "ok", rep["reasons"]
    assert rep["blobs"]["xz_blobs"] == 6
    assert rep["blobs"]["zlib_blobs"] > 0
    assert rep["blobs"]["verified_blobs"] == rep["blobs"]["total_blobs"]


def test_revision_branch_and_lineage_corruption_matrix(tmp_path):
    # Tampered revision header bytes.
    hdr_db = tmp_path / "bad-header.gen2.sqlite"
    _build_healthy_store(hdr_db)
    with closing(sqlite3.connect(hdr_db)) as conn:
        raw = conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0002'").fetchone()[0]
        conn.execute("UPDATE l5_revisions SET header=? WHERE revision_id='rev-0002'", (raw + b" ",))
        conn.commit()
    rep = inspect_l5_storage(hdr_db)
    assert rep["status"] == "critical"
    assert "revision_header_corrupt" in _reason_codes(rep)

    # Mismatched root in l5_revisions.
    root_db = tmp_path / "bad-root.gen2.sqlite"
    _build_healthy_store(root_db)
    with closing(sqlite3.connect(root_db)) as conn:
        conn.execute("UPDATE l5_revisions SET root=? WHERE revision_id='rev-0001'", ("a" * 64,))
        conn.commit()
    rep = inspect_l5_storage(root_db)
    assert rep["status"] == "critical"
    assert "revision_header_corrupt" in _reason_codes(rep)

    # Foreign run_id inside header (even with recomputed root + head_root).
    foreign_db = tmp_path / "foreign-run.gen2.sqlite"
    _build_healthy_store(foreign_db)
    with closing(sqlite3.connect(foreign_db)) as conn:
        raw = conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0002'").fetchone()[0]
        h2 = json.loads(raw.decode("utf-8"))
        h2["run_id"] = "other-run"
        new_root = _recompute_header_blob(conn, "rev-0002", h2)
        conn.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", (new_root, BRANCH_ID))
        conn.commit()
    rep = inspect_l5_storage(foreign_db)
    assert rep["status"] == "critical"
    assert "revision_header_corrupt" in _reason_codes(rep)

    # --run-id mismatch on otherwise healthy store.
    ok_db = tmp_path / "run-id-check.gen2.sqlite"
    _build_healthy_store(ok_db)
    rep = inspect_l5_storage(ok_db, run_id="wrong-run")
    assert rep["status"] == "critical"
    assert "l5_run_id_mismatch" in _reason_codes(rep)

    # Dangling branch head_revision_id.
    dangling_head = tmp_path / "dangling-head.gen2.sqlite"
    _build_healthy_store(dangling_head)
    with closing(sqlite3.connect(dangling_head)) as conn:
        conn.execute("UPDATE l5_branches SET head_revision_id='rev-9999' WHERE branch_id=?", (BRANCH_ID,))
        conn.commit()
    rep = inspect_l5_storage(dangling_head)
    assert rep["status"] == "critical"
    assert "branch_head_missing" in _reason_codes(rep)

    # Mismatched branch head_root.
    bad_head_root = tmp_path / "bad-head-root.gen2.sqlite"
    _build_healthy_store(bad_head_root)
    with closing(sqlite3.connect(bad_head_root)) as conn:
        conn.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", ("b" * 64, BRANCH_ID))
        conn.commit()
    rep = inspect_l5_storage(bad_head_root)
    assert rep["status"] == "critical"
    assert "branch_head_mismatch" in _reason_codes(rep)

    # Missing parent revision.
    missing_parent = tmp_path / "missing-parent.gen2.sqlite"
    _build_healthy_store(missing_parent)
    with closing(sqlite3.connect(missing_parent)) as conn:
        conn.execute("DELETE FROM l5_revisions WHERE revision_id='rev-0001'")
        conn.commit()
    rep = inspect_l5_storage(missing_parent)
    assert rep["status"] == "critical"
    assert "revision_parent_missing" in _reason_codes(rep)

    # Cycle in parent chain (rev-0001 points back to rev-0001).
    cycle_db = tmp_path / "cycle.gen2.sqlite"
    _build_healthy_store(cycle_db)
    with closing(sqlite3.connect(cycle_db)) as conn:
        raw1 = conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0001'").fetchone()[0]
        h1 = json.loads(raw1.decode("utf-8"))
        h1["parent_revision_id"] = "rev-0001"
        h1["parent_root"] = "c" * 64
        r1_new = _recompute_header_blob(conn, "rev-0001", h1)
        raw2 = conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0002'").fetchone()[0]
        h2 = json.loads(raw2.decode("utf-8"))
        h2["parent_root"] = r1_new
        r2_new = _recompute_header_blob(conn, "rev-0002", h2)
        conn.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", (r2_new, BRANCH_ID))
        conn.commit()
    rep = inspect_l5_storage(cycle_db)
    assert rep["status"] == "critical"
    assert "revision_cycle_detected" in _reason_codes(rep)


def test_poisoned_l5_index_warns_and_never_fools_closed_seq(tmp_path):
    db_path = tmp_path / "poison-index.gen2.sqlite"
    info = _build_healthy_store(db_path)

    with closing(sqlite3.connect(db_path)) as conn:
        # Delete real entries, corrupt position, and insert bogus segment digest.
        conn.execute("DELETE FROM l5_index WHERE key='c-000'")
        conn.execute("UPDATE l5_index SET position=999 WHERE key='c-001'")
        conn.execute(
            "INSERT INTO l5_index VALUES ('cmd', 'fake-key', ?, 0)",
            ("d" * 64,),
        )
        conn.commit()

    rep = inspect_l5_storage(db_path)
    assert rep["status"] == "warning"
    assert _reason_codes(rep) == {"dangling_locator_index"}
    assert rep["locator_index"]["dangling_rows"] == 1
    assert rep["locator_index"]["authenticated"] is False
    assert "unauthenticated locator cache" in rep["reasons"][0]["message"].lower()

    # ClosedSeq.contains remains 100% truthful and never consults poisoned l5_index.
    store = L5Store(db_path, run_id=RUN_ID)
    try:
        summary = store.get_json(info["summary"])
        data = summary["closed"]["tour.receipts"]
        closed = ClosedSeq("tour.receipts", data["base"], data["pages"], data["tail"])
        closed.load(store, keys=True)
        for key in info["page_keys"] + info["tail_keys"]:
            assert closed.contains(store, key) is True
        assert closed.contains(store, "cmd:fake-key") is False
        assert closed.contains(store, "cmd:never-existed") is False
    finally:
        store.close()


def test_file_replaced_and_truncated_sqlite_header_and_non_l5_db(tmp_path):
    # Unlinked / replaced file underneath open L5Store raises G2ConflictError.
    db_path = tmp_path / "replaced.gen2.sqlite"
    _build_healthy_store(db_path)
    store = L5Store(db_path, run_id=RUN_ID)
    try:
        store.assert_same_file()
        replacement = tmp_path / "replacement.gen2.sqlite"
        shutil.copy2(db_path, replacement)
        os.replace(replacement, db_path)
        with pytest.raises(G2ConflictError, match="replaced"):
            store.assert_same_file()
        os.unlink(db_path)
        with pytest.raises(G2ConflictError, match="removed"):
            store.assert_same_file()
    finally:
        store.close()

    # Truncated / corrupted SQLite header bytes -> critical (exit 2), untouched bytes.
    corrupt_hdr = tmp_path / "bad-sqlite-header.gen2.sqlite"
    corrupt_hdr.write_bytes(b"NOT A VALID SQLITE FILE HEADER!!" * 200)
    before = _file_snapshot(corrupt_hdr)
    exit_code = storage_check.main([str(corrupt_hdr), "--gen2-l5"])
    assert exit_code == 2
    assert _file_snapshot(corrupt_hdr) == before

    # Non-L5 SQLite database -> critical (l5_schema_missing).
    plain_db = tmp_path / "plain.sqlite"
    with closing(sqlite3.connect(plain_db)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE unrelated(id INTEGER PRIMARY KEY)")
        conn.commit()
    rep = inspect_l5_storage(plain_db)
    assert rep["status"] == "critical"
    assert "l5_schema_missing" in _reason_codes(rep)

    # Missing file -> critical (database_missing).
    rep = inspect_l5_storage(tmp_path / "does-not-exist.sqlite")
    assert rep["status"] == "critical"
    assert "database_missing" in _reason_codes(rep)


def test_xz_magic_invalid_and_no_verify_blobs_and_fork_shared_lineage(tmp_path):
    # Healthy fork sharing rev-0001 ancestor verifies cleanly once.
    fork_db = tmp_path / "fork.gen2.sqlite"
    _build_healthy_store(fork_db, with_fork=True, compact_cold=True)
    rep = inspect_l5_storage(fork_db, verify_blobs=True, run_id=RUN_ID)
    assert rep["status"] == "ok", rep["reasons"]
    assert rep["branches"]["count"] == 2
    assert rep["revisions"]["verified_reachable"] == 3

    # --no-verify-blobs skips decompression yet catches missing direct header refs.
    rep_fast = inspect_l5_storage(fork_db, verify_blobs=False, run_id=RUN_ID)
    assert rep_fast["status"] == "ok"
    assert rep_fast["blobs"]["checked"] is False
    assert rep_fast["blobs"]["verified_blobs"] == 0

    # Invalid body starting with XZ_MAGIC.
    bad_xz_magic = tmp_path / "bad-xz-magic.gen2.sqlite"
    info = _build_healthy_store(bad_xz_magic)
    with closing(sqlite3.connect(bad_xz_magic)) as conn:
        conn.execute(
            "UPDATE l5_blobs SET body=? WHERE digest=?",
            (XZ_MAGIC + b"\x00\x01\x02garbage", info["win_event"]),
        )
        conn.commit()
    rep = inspect_l5_storage(bad_xz_magic)
    assert rep["status"] == "critical"
    assert "blob_corrupt" in _reason_codes(rep)

    # Confirm valid CHECK_NONE xz round-trip works identically to compact_cold.
    sample = b"hello world" * 100
    packed = lzma.compress(sample, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE)
    codec, text, err = l5_storage_health._inflate_blob(hashlib.sha256(sample).hexdigest(), packed)
    assert (codec, err) == ("xz", None)
    assert text == sample.decode("utf-8")


# ---------------------------------------------------------------------------
# 6. Read-only non-mutation proof & CLI compatibility
# ---------------------------------------------------------------------------

def test_read_only_non_mutation_healthy_and_corrupt_and_cli_compat(tmp_path, monkeypatch, capsys):
    # Healthy DB (with both zlib + xz blobs, frozen page, tail, valid draft).
    healthy = tmp_path / "healthy.gen2.sqlite"
    _build_healthy_store(healthy, compact_cold=True, with_draft=True, with_fork=True)

    # First mode=ro open on a cleanly checkpointed WAL DB leaves the .sqlite file
    # byte-for-byte identical (SQLite may initialize empty 0-byte -wal and 32 KB -shm).
    main_db_before = _file_snapshot(healthy)[healthy.name]
    rep = inspect_l5_storage(healthy, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert rep["status"] == "ok", rep["reasons"]
    assert _file_snapshot(healthy)[healthy.name] == main_db_before

    # Once -wal and -shm exist, repeated diagnostics and CLI calls leave DB, -wal,
    # AND -shm 100% byte-for-byte identical.
    snap_before = _file_snapshot(healthy)
    rep2 = inspect_l5_storage(healthy, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert rep2["status"] == "ok", rep2["reasons"]
    assert _file_snapshot(healthy) == snap_before

    code = storage_check.main([str(healthy), "--gen2-l5", "--verify-blobs", "--run-id", RUN_ID])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["schema_version"] == SCHEMA_VERSION
    assert _file_snapshot(healthy) == snap_before

    code = storage_check.main([str(healthy), "--gen2-l5", "--no-verify-blobs"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["blobs"]["checked"] is False
    assert _file_snapshot(healthy) == snap_before

    # With an active non-empty WAL writer open, DB and -wal stay byte-for-byte identical
    # (-shm is volatile SQLite shared-memory read marks, matching test_storage_faults.py).
    active = tmp_path / "active-wal.gen2.sqlite"
    _build_healthy_store(active, compact_cold=True)
    writer = L5Store(active, run_id=RUN_ID)
    try:
        writer.put_blob(u_text({"wal_frame": "committed-uncheckpointed"}))
        active_wal = Path(str(active) + "-wal")
        assert active_wal.exists() and active_wal.stat().st_size > 0
        before_data = {
            k: v for k, v in _file_snapshot(active).items() if not k.endswith("-shm")
        }
        rep_active = inspect_l5_storage(active, integrity="full", verify_blobs=True, run_id=RUN_ID)
        assert rep_active["status"] == "ok", rep_active["reasons"]
        assert rep_active["database"]["wal_bytes"] > 0
        after_data = {
            k: v for k, v in _file_snapshot(active).items() if not k.endswith("-shm")
        }
        assert after_data == before_data
    finally:
        writer.close()

    # Corrupt DB (missing ref + tampered blob): DB, -wal, and -shm unchanged.
    corrupt = tmp_path / "corrupt.gen2.sqlite"
    info = _build_healthy_store(corrupt, compact_cold=True)
    with closing(sqlite3.connect(corrupt)) as conn:
        conn.execute("DELETE FROM l5_blobs WHERE digest=?", (info["step2"],))
        conn.execute("UPDATE l5_blobs SET body=X'000102' WHERE digest=?", (info["win_event"],))
        conn.commit()

    # Warm snapshot check so -wal/-shm creation (if any on first WAL open) is separated
    # from proving zero mutation across both Python API and CLI calls.
    corrupt_main_before = _file_snapshot(corrupt)[corrupt.name]
    rep_corrupt = inspect_l5_storage(corrupt, integrity="full", verify_blobs=True)
    assert rep_corrupt["status"] == "critical"
    assert {"blob_missing_ref", "blob_corrupt"} <= _reason_codes(rep_corrupt)
    assert _file_snapshot(corrupt)[corrupt.name] == corrupt_main_before

    corrupt_before = _file_snapshot(corrupt)
    code = storage_check.main([str(corrupt), "--gen2-l5"])
    out = json.loads(capsys.readouterr().out)
    assert code == 2 and out["status"] == "critical"
    assert _file_snapshot(corrupt) == corrupt_before

    # Default Gen I storage_check path remains compatible with inspect_storage monkeypatching.
    sentinel_report = {"schema_version": "engine_storage_health.v1", "status": "ok", "reasons": []}
    captured = {}

    def fake_inspect(database, *, integrity="full"):
        captured["database"] = database
        captured["integrity"] = integrity
        return sentinel_report

    monkeypatch.setattr(storage_check, "inspect_storage", fake_inspect)
    code = storage_check.main([str(healthy), "--integrity", "quick"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out == sentinel_report
    assert captured == {"database": str(healthy), "integrity": "quick"}

    # Invalid invocation returns exit code 3.
    code = l5_storage_health.main([str(healthy), "--budget-seconds", "0"])
    assert code == 3
