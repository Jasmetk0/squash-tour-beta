"""Gen II-L5 Resilience Phase 1: fault-injection, crash recovery, and draft journal tests."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.experiment_gen2 import l5_storage_health
from beta_engine.experiment_gen2.l2 import CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY
from beta_engine.experiment_gen2.l5_storage_health import (
    SCHEMA_VERSION,
    inspect_l5_storage,
)
from beta_engine.experiment_gen2.l5store import (
    HEADER_L5,
    ClosedSeq,
    L5Store,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import GENESIS, draft_link_of, sha, u_text

RUN_ID = "run-resilience"
BRANCH_ID = "timeline-1"
_LOCK_SCRIPT = (
    "import sqlite3, sys; c = sqlite3.connect(sys.argv[1], isolation_level=None); "
    "c.execute('BEGIN EXCLUSIVE'); {extra}"
    "print('LOCKED', flush=True); sys.stdin.readline(); c.execute('ROLLBACK'); c.close()"
)
_CRASH_SCRIPT = (
    "import os, sys, time; from beta_engine.experiment_gen2.l5store import HEADER_L5, L5Store, u_text; "
    "path, run_id, branch_id, prev_root, mode = sys.argv[1:6]; store = L5Store(path, run_id=run_id); "
    "store.db.execute('BEGIN IMMEDIATE'); "
    "d = store.put_blob(u_text({'uncommitted': 'should-vanish', 'mode': mode})); "
    "h = {'format': HEADER_L5, 'run_id': run_id, 'revision_id': 'rev-crash', 'branch_id': branch_id, "
    "'sequence': 3, 'parent_revision_id': 'rev-0002', 'parent_root': prev_root, "
    "'kind': 'calendar_tour_authority', 'payload_schema_version': 'test.v1', 'change_summary': {}, "
    "'top': {'x': d}, 'components': {}, 'summary': d, 'steps': [], "
    "'tour_fingerprint': '0' * 64, 'checkpoint_fingerprint': '0' * 64}; "
    "r = store.put_revision(h); "
    "store.move_branch(run_id, branch_id, 'rev-crash', r, expected=('rev-0002', prev_root)); "
    "os._exit(137) if mode == 'os_exit' else (print('READY_FOR_SIGKILL', flush=True), time.sleep(30))"
)


@pytest.fixture(autouse=True)
def _ample_free_space(monkeypatch):
    usage = shutil._ntuple_diskusage(total=1_000 * 1024**3, used=0, free=100 * 1024**3)
    monkeypatch.setattr(l5_storage_health.shutil, "disk_usage", lambda _path: usage)


def reason_codes(report: dict) -> set[str]:
    return {reason["code"] for reason in report["reasons"]}


def file_snapshot(db_path: Path) -> dict[str, tuple[int, str]]:
    """Capture exact size + SHA-256 of database, -wal, and -shm files."""
    snap: dict[str, tuple[int, str]] = {}
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(db_path) + suffix)
        if candidate.exists():
            data = candidate.read_bytes()
            snap[candidate.name] = (len(data), hashlib.sha256(data).hexdigest())
    return snap


def make_header(identity: tuple[str, str, int], refs: dict, *, parent: tuple[str | None, str | None] = (None, None)) -> dict:
    """Build a canonical L5 revision header from compact identity/ref tuples."""
    branch_id, revision_id, sequence = identity
    parent_rid, parent_root = parent
    return {
        "format": HEADER_L5, "run_id": RUN_ID, "revision_id": revision_id,
        "branch_id": branch_id, "sequence": sequence,
        "parent_revision_id": parent_rid, "parent_root": parent_root,
        "kind": "calendar_tour_authority", "payload_schema_version": "test.v1",
        "change_summary": {"kind": "calendar_tour_authority", "summary": "fixture"},
        "top": refs["top"], "components": refs["components"],
        "summary": refs["summary"], "steps": refs["steps"],
        "tour_fingerprint": digest_text(f"tour:{revision_id}"),
        "checkpoint_fingerprint": digest_text(f"cp:{revision_id}"),
    }


def _xz_favorable_payload(seed_label: str) -> str:
    block = "".join(hashlib.sha256(f"{seed_label}:{i}".encode()).hexdigest() for i in range(620))
    return u_text({"kind": "receipt", "id": seed_label, "part_a": block, "part_b": block})


def _seed_closed_seq(store: L5Store) -> dict:
    seq = ClosedSeq("tour.receipts")
    page_keys = [f"cmd:c-{i:03d}" for i in range(4)]
    page_elems = [store.put_blob(_xz_favorable_payload(k)) for k in page_keys]
    seg_frozen = seq.append(store, page_elems, page_keys, start=0)
    seq._freeze(store)
    tail_keys = [f"cmd:t-{i:03d}" for i in range(2)]
    tail_elems = [store.put_blob(_xz_favorable_payload(k)) for k in tail_keys]
    seg_tail = seq.append(store, tail_elems, tail_keys, start=len(page_elems))
    rows = [("cmd", k.split(":", 1)[1], seg_frozen, i) for i, k in enumerate(page_keys)]
    rows += [("cmd", k.split(":", 1)[1], seg_tail, i) for i, k in enumerate(tail_keys)]
    store.index_put(rows)
    return {
        "seq": seq, "seg_frozen": seg_frozen, "seg_tail": seg_tail,
        "cold_digests": page_elems + tail_elems, "page_keys": page_keys, "tail_keys": tail_keys,
    }


def _seed_components(store: L5Store, seq: ClosedSeq) -> dict:
    root_tour = store.put_blob(u_text({"root": "tour"}))
    root_cp = store.put_blob(u_text({"root": "cp"}))
    win_event = store.put_blob(u_text({"event": "slot-1"}))
    win_receipt = store.put_blob(u_text({"receipt": "r-open"}))
    components = {
        TOUR_KEY: store.put_blob(u_text({"kind": "g2.l5.fp.tour.v1", "root_tour": root_tour, "seqs": {"tour.receipts": {"window": [win_receipt]}}})),
        CP_KEY: store.put_blob(u_text({"kind": "g2.l5.fp.checkpoint.v1", "root_cp": root_cp, "seqs": {"cp.events": {"window": [win_event]}}})),
        LIFECYCLE_KEY: store.put_blob(u_text({"kind": "g2.l5.list.lifecycle.states.v1", "seqs": {"lifecycle.states": {"window": []}}})),
        HEALTH_KEY: store.put_blob(u_text({"kind": "g2.l5.list.health.states.v1", "seqs": {"health.states": {"window": []}}})),
    }
    summary = store.put_blob(u_text({"kind": "g2.l5.summary.v1", "closing_policy": "g2.l5.closing.v1", "closed": {"tour.receipts": seq.to_json()}}))
    top = {"run": store.put_blob(u_text({"run_id": RUN_ID})), "optional": None}
    return {
        "components": components, "summary": summary, "top": top,
        "win_event": win_event, "root_tour": root_tour,
        "step1": store.put_blob(u_text({"action": "next-slot", "n": 1})),
        "step2": store.put_blob(u_text({"action": "next-slot", "n": 2})),
    }


def _commit_revisions(store: L5Store, base: dict, with_fork: bool) -> tuple[str, str]:
    refs1 = {"top": base["top"], "components": base["components"], "summary": base["summary"], "steps": [base["step1"]]}
    refs2 = {**refs1, "steps": [base["step2"]]}
    store.db.execute("BEGIN IMMEDIATE")
    r1 = store.put_revision(make_header((BRANCH_ID, "rev-0001", 1), refs1))
    r2 = store.put_revision(make_header((BRANCH_ID, "rev-0002", 2), refs2, parent=("rev-0001", r1)))
    store.move_branch(RUN_ID, BRANCH_ID, "rev-0002", r2)
    if with_fork:
        rf = store.put_revision(make_header(("timeline-2", "rev-f001", 1), {**refs1, "steps": []}, parent=("rev-0001", r1)))
        store.move_branch(RUN_ID, "timeline-2", "rev-f001", rf)
    store.db.execute("COMMIT")
    return r1, r2


def insert_draft_chain(conn: sqlite3.Connection, branch_id: str, base_root: str, count: int = 2) -> list[tuple[int, str, str]]:
    """Insert a valid linked Working Draft chain matching runtime_l5.py."""
    parent, inserted = GENESIS, []
    for seq in range(1, count + 1):
        body = u_text({"request": {"action": "next-slot", "seq": seq}, "components": ["calendar_tour_authority"]})
        link = draft_link_of(RUN_ID, branch_id, base_root, parent, seq, sha(body))
        conn.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)", (branch_id, seq, base_root, parent, link, body.encode("utf-8")))
        inserted.append((seq, parent, link))
        parent = link
    conn.commit()
    return inserted


def recompute_header_blob(conn: sqlite3.Connection, revision_id: str, header: dict) -> str:
    raw = u_text(header)
    root = digest_text(raw)
    conn.execute("UPDATE l5_revisions SET root=?, header=? WHERE revision_id=?", (root, raw.encode("utf-8"), revision_id))
    conn.commit()
    return root


def build_healthy_store(path: Path, *, compact_cold: bool = False, with_draft: bool = False, with_fork: bool = False) -> dict:
    """Create a realistic L5 store with frozen Bloom page, tail segment, index, and 2+ revisions."""
    store = L5Store(path, create=True, run_id=RUN_ID)
    try:
        seq_info = _seed_closed_seq(store)
        base = _seed_components(store, seq_info["seq"])
        r1, r2 = _commit_revisions(store, base, with_fork)
        compact_stats = store.compact_cold(seq_info["cold_digests"], batch=2) if compact_cold else None
        if compact_cold:
            assert compact_stats["recompressed"] > 0
        if with_draft:
            insert_draft_chain(store.db, BRANCH_ID, r2, count=2)
        return {
            "r1": r1, "r2": r2, "summary": base["summary"], "seg_frozen": seq_info["seg_frozen"],
            "seg_tail": seq_info["seg_tail"], "page_digest": seq_info["seq"].pages[0],
            "cold_digests": seq_info["cold_digests"], "page_keys": seq_info["page_keys"],
            "tail_keys": seq_info["tail_keys"], "win_event": base["win_event"],
            "root_tour": base["root_tour"], "step2": base["step2"], "compact_stats": compact_stats,
        }
    finally:
        store.close()


def _start_lock_holder(db_path: Path, extra_sql: str = "") -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, "-c", _LOCK_SCRIPT.format(extra=extra_sql), str(db_path)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    assert proc.stdout is not None and proc.stdout.readline().strip() == "LOCKED"
    return proc


def _release_lock_holder(holder: subprocess.Popen) -> None:
    if holder.stdin is not None:
        holder.stdin.write("release\n")
        holder.stdin.flush()
    holder.wait(timeout=10)


def _run_health_cli(db_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "beta_engine.experiment_gen2.l5_storage_health", str(db_path)],
        check=False, capture_output=True, text=True, timeout=30,
        env={**os.environ, "PYTHONPATH": os.environ.get("PYTHONPATH", "")},
    )


def test_sqlite_full_during_put_blob_transaction_and_compact_cold(tmp_path, monkeypatch):
    db_path = tmp_path / "full.gen2.sqlite"
    info = build_healthy_store(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        current_pages = conn.execute("PRAGMA page_count").fetchone()[0]
    monkeypatch.setenv("G2_L5_MAX_PAGES", str(current_pages))
    with closing(L5Store(db_path, run_id=RUN_ID)) as store:
        big_text = json.dumps({"noise": hashlib.sha256(b"seed").hexdigest() + os.urandom(65536).hex()})
        with pytest.raises(sqlite3.OperationalError, match="full"):
            store.put_blob(big_text)
        refs = {"top": {"pad": "x" * 65536}, "components": {"calendar_tour_authority": info["root_tour"]}, "summary": info["summary"], "steps": []}
        h3 = make_header((BRANCH_ID, "rev-0003", 3), refs, parent=("rev-0002", info["r2"]))
        store.db.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="full"):
            r3 = store.put_revision(h3)
            store.move_branch(RUN_ID, BRANCH_ID, "rev-0003", r3, expected=("rev-0002", info["r2"]))
            store.db.execute("COMMIT")
        if store.db.in_transaction:
            store.db.execute("ROLLBACK")
        assert store.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert store.revision_root("rev-0003") is None
        with pytest.raises(sqlite3.OperationalError, match="full"):
            store.compact_cold(info["cold_digests"], batch=6)
        if store.db.in_transaction:
            store.db.execute("ROLLBACK")
    monkeypatch.delenv("G2_L5_MAX_PAGES", raising=False)
    with closing(L5Store(db_path, run_id=RUN_ID)) as reopened:
        assert reopened.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert reopened.revision_count() == 2
    report = inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert report["schema_version"] == SCHEMA_VERSION and report["status"] == "ok", report["reasons"]


def test_sqlite_busy_wal_contention_and_read_only_health(tmp_path):
    db_path = tmp_path / "busy.gen2.sqlite"
    info = build_healthy_store(db_path)
    holder = _start_lock_holder(db_path, "c.execute(\"INSERT INTO l5_meta VALUES ('temp_lock', '1')\"); ")
    try:
        with closing(L5Store(db_path, run_id=RUN_ID)) as store:
            store.db.execute("PRAGMA busy_timeout=50")
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                store.put_blob(u_text({"attempt": "during-exclusive-lock"}))
        before = file_snapshot(db_path)
        proc = _run_health_cli(db_path)
        assert proc.returncode == 0, proc.stderr
        assert json.loads(proc.stdout)["status"] == "ok"
        assert file_snapshot(db_path) == before
    finally:
        _release_lock_holder(holder)
    with closing(L5Store(db_path, run_id=RUN_ID)) as reopened:
        assert reopened.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert reopened.db.execute("SELECT value FROM l5_meta WHERE key='temp_lock'").fetchone() is None
    assert inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=RUN_ID)["status"] == "ok"


def test_sqlite_busy_non_wal_reports_critical(tmp_path):
    non_wal = tmp_path / "busy-delete.gen2.sqlite"
    build_healthy_store(non_wal)
    with closing(sqlite3.connect(non_wal, isolation_level=None)) as conn:
        conn.execute("PRAGMA journal_mode=DELETE")
    holder = _start_lock_holder(non_wal)
    try:
        before = file_snapshot(non_wal)
        proc = _run_health_cli(non_wal)
        assert proc.returncode == 2, proc.stderr
        rep = json.loads(proc.stdout)
        assert rep["status"] == "critical" and "database_busy" in reason_codes(rep)
        assert file_snapshot(non_wal) == before
    finally:
        _release_lock_holder(holder)


@pytest.mark.parametrize("crash_mode", ["os_exit", "sigkill"])
def test_abrupt_process_crash_preserves_last_committed_head(tmp_path, crash_mode):
    db_path = tmp_path / f"crash-{crash_mode}.gen2.sqlite"
    info = build_healthy_store(db_path)
    cmd = [sys.executable, "-c", _CRASH_SCRIPT, str(db_path), RUN_ID, BRANCH_ID, info["r2"], crash_mode]
    if crash_mode == "os_exit":
        assert subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=30).returncode == 137
    else:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        assert proc.stdout is not None and proc.stdout.readline().strip() == "READY_FOR_SIGKILL"
        os.kill(proc.pid, signal.SIGKILL)
        assert proc.wait(timeout=10) == -signal.SIGKILL
    with closing(L5Store(db_path, run_id=RUN_ID)) as reopened:
        assert reopened.branch_head(RUN_ID, BRANCH_ID) == ("rev-0002", info["r2"])
        assert reopened.revision_root("rev-crash") is None and reopened.revision_count() == 2
    report = inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert report["status"] == "ok", report["reasons"]


def test_draft_valid_chain(tmp_path):
    valid_db = tmp_path / "draft-ok.gen2.sqlite"
    build_healthy_store(valid_db, with_draft=True)
    report = inspect_l5_storage(valid_db, integrity="full", verify_blobs=True, run_id=RUN_ID)
    assert report["status"] == "ok", report["reasons"]
    assert report["drafts"]["total_rows"] == 2 and report["drafts"]["ok"] is True


@pytest.mark.parametrize(
    "case",
    [
        ("parent", "UPDATE l5_drafts SET parent_link=? WHERE seq=2", ("f" * 64,), "draft_chain_invalid"),
        ("gap", "UPDATE l5_drafts SET seq=3 WHERE seq=2", (), "draft_chain_invalid"),
        ("bad-json", "UPDATE l5_drafts SET body=? WHERE seq=1", (b"{not-json",), "draft_corrupt_body"),
        ("bad-utf8", "UPDATE l5_drafts SET body=? WHERE seq=1", (b"\xff\xfe\xfd",), "draft_corrupt_body"),
    ],
)
def test_draft_critical_corruption_variants(tmp_path, case):
    name, sql, params, expected_code = case
    db_path = tmp_path / f"draft-{name}.gen2.sqlite"
    build_healthy_store(db_path, with_draft=True)
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(sql, params)
        conn.commit()
    rep = inspect_l5_storage(db_path)
    assert rep["status"] == "critical" and expected_code in reason_codes(rep)


def test_draft_stale_base_and_orphan_branch(tmp_path):
    stale_db = tmp_path / "draft-stale.gen2.sqlite"
    info = build_healthy_store(stale_db)
    with closing(sqlite3.connect(stale_db)) as conn:
        insert_draft_chain(conn, BRANCH_ID, info["r1"], count=1)
    rep = inspect_l5_storage(stale_db)
    assert rep["status"] == "warning" and reason_codes(rep) == {"draft_stale_base_root"}
    assert rep["drafts"]["branches"][0]["stale"] is True and rep["drafts"]["branches"][0]["chain_ok"] is True

    orphan_db = tmp_path / "draft-orphan.gen2.sqlite"
    info = build_healthy_store(orphan_db)
    with closing(sqlite3.connect(orphan_db)) as conn:
        insert_draft_chain(conn, "ghost-branch", info["r2"], count=1)
    rep = inspect_l5_storage(orphan_db)
    assert rep["status"] == "warning" and reason_codes(rep) == {"draft_orphan_branch"}
