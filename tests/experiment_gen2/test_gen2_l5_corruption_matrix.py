"""Gen II-L5 corruption matrix, locator index safety, non-mutation, and CLI tests."""

from __future__ import annotations

import hashlib
import json
import lzma
import os
import shutil
import sqlite3
import zlib
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine import storage_check
from beta_engine.experiment_gen2 import l5_storage_health
from beta_engine.experiment_gen2.l5_storage_health import (
    SCHEMA_VERSION,
    inspect_l5_storage,
)
from beta_engine.experiment_gen2.l5store import XZ_MAGIC, ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from tests.experiment_gen2.test_gen2_l5_resilience import (
    BRANCH_ID,
    RUN_ID,
    _ample_free_space,  # noqa: F401
    build_healthy_store,
    file_snapshot,
    reason_codes,
    recompute_header_blob,
)


def _tamper_blob_byte(db_path: Path, digest: str, index: int, mask: int) -> None:
    with closing(sqlite3.connect(db_path)) as conn:
        raw = bytearray(conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0])
        raw[index] ^= mask
        conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (bytes(raw), digest))
        conn.commit()


def test_blob_corruption_zlib_and_xz(tmp_path):
    zlib_db = tmp_path / "corrupt-zlib.gen2.sqlite"
    info = build_healthy_store(zlib_db)
    _tamper_blob_byte(zlib_db, info["win_event"], -1, 0xFF)
    rep = inspect_l5_storage(zlib_db)
    assert rep["status"] == "critical" and "blob_corrupt" in reason_codes(rep)
    assert rep["blobs"]["corrupt_count"] == 1
    with closing(L5Store(zlib_db, run_id=RUN_ID)) as store, pytest.raises(G2IntegrityError):
        store.get_blob(info["win_event"])

    xz_db = tmp_path / "corrupt-xz.gen2.sqlite"
    info = build_healthy_store(xz_db, compact_cold=True)
    target = info["cold_digests"][0]
    with closing(sqlite3.connect(xz_db)) as conn:
        body = bytearray(conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (target,)).fetchone()[0])
    assert body[:6] == XZ_MAGIC
    _tamper_blob_byte(xz_db, target, len(body) // 2, 0x5A)
    rep = inspect_l5_storage(xz_db)
    assert rep["status"] == "critical" and "blob_corrupt" in reason_codes(rep)
    assert rep["blobs"]["xz_blobs"] > 0
    with closing(L5Store(xz_db, run_id=RUN_ID)) as store, pytest.raises(G2IntegrityError):
        store.get_blob(target)


def test_blob_trailing_bytes_and_truncation(tmp_path):
    trailing_db = tmp_path / "trailing.gen2.sqlite"
    info = build_healthy_store(trailing_db, compact_cold=True)
    targets = (info["win_event"], info["cold_digests"][0])
    with closing(sqlite3.connect(trailing_db)) as conn:
        for digest in targets:
            body = conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]
            conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body + b"TRAILING", digest))
        conn.commit()
    rep = inspect_l5_storage(trailing_db)
    assert rep["status"] == "critical" and "blob_corrupt" in reason_codes(rep)
    assert rep["blobs"]["corrupt_count"] == 2
    with closing(L5Store(trailing_db, run_id=RUN_ID)) as store:
        for digest in targets:
            with pytest.raises(G2IntegrityError, match="trailing"):
                store.get_blob(digest)

    trunc_db = tmp_path / "truncated.gen2.sqlite"
    info = build_healthy_store(trunc_db, compact_cold=True)
    with closing(sqlite3.connect(trunc_db)) as conn:
        for digest in (info["win_event"], info["cold_digests"][0]):
            body = conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]
            assert len(body) > 10
            conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body[:-5], digest))
        conn.commit()
    rep = inspect_l5_storage(trunc_db)
    assert rep["status"] == "critical" and "blob_corrupt" in reason_codes(rep)
    assert rep["blobs"]["corrupt_count"] == 2


def test_blob_digest_mismatch_missing_ref_and_healthy_xz(tmp_path):
    mismatch_db = tmp_path / "digest-mismatch.gen2.sqlite"
    info = build_healthy_store(mismatch_db)
    with closing(sqlite3.connect(mismatch_db)) as conn:
        conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (zlib.compress(b'{"forged":true}', 6), info["win_event"]))
        conn.commit()
    rep = inspect_l5_storage(mismatch_db)
    assert rep["status"] == "critical" and "blob_corrupt" in reason_codes(rep)

    missing_db = tmp_path / "missing-ref.gen2.sqlite"
    info = build_healthy_store(missing_db)
    missing_digest = info["cold_digests"][0]
    with closing(sqlite3.connect(missing_db)) as conn:
        conn.execute("DELETE FROM l5_blobs WHERE digest=?", (missing_digest,))
        conn.commit()
    rep = inspect_l5_storage(missing_db)
    assert rep["status"] == "critical" and "blob_missing_ref" in reason_codes(rep)
    assert missing_digest in rep["blobs"]["missing_refs"]
    with closing(L5Store(missing_db, run_id=RUN_ID)) as store, pytest.raises(G2IntegrityError, match="missing"):
        store.get_blob(missing_digest)

    healthy_xz = tmp_path / "healthy-xz.gen2.sqlite"
    build_healthy_store(healthy_xz, compact_cold=True)
    rep = inspect_l5_storage(healthy_xz)
    assert rep["status"] == "ok", rep["reasons"]
    assert rep["blobs"]["xz_blobs"] == 6 and rep["blobs"]["zlib_blobs"] > 0
    assert rep["blobs"]["verified_blobs"] == rep["blobs"]["total_blobs"]


def test_revision_header_and_run_id_corruption(tmp_path):
    hdr_db = tmp_path / "bad-header.gen2.sqlite"
    build_healthy_store(hdr_db)
    with closing(sqlite3.connect(hdr_db)) as conn:
        raw = conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0002'").fetchone()[0]
        conn.execute("UPDATE l5_revisions SET header=? WHERE revision_id='rev-0002'", (raw + b" ",))
        conn.commit()
    rep = inspect_l5_storage(hdr_db)
    assert rep["status"] == "critical" and "revision_header_corrupt" in reason_codes(rep)

    root_db = tmp_path / "bad-root.gen2.sqlite"
    build_healthy_store(root_db)
    with closing(sqlite3.connect(root_db)) as conn:
        conn.execute("UPDATE l5_revisions SET root=? WHERE revision_id='rev-0001'", ("a" * 64,))
        conn.commit()
    rep = inspect_l5_storage(root_db)
    assert rep["status"] == "critical" and "revision_header_corrupt" in reason_codes(rep)

    foreign_db = tmp_path / "foreign-run.gen2.sqlite"
    build_healthy_store(foreign_db)
    with closing(sqlite3.connect(foreign_db)) as conn:
        h2 = json.loads(conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0002'").fetchone()[0].decode("utf-8"))
        h2["run_id"] = "other-run"
        new_root = recompute_header_blob(conn, "rev-0002", h2)
        conn.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", (new_root, BRANCH_ID))
        conn.commit()
    rep = inspect_l5_storage(foreign_db)
    assert rep["status"] == "critical" and "revision_header_corrupt" in reason_codes(rep)

    ok_db = tmp_path / "run-id-check.gen2.sqlite"
    build_healthy_store(ok_db)
    rep = inspect_l5_storage(ok_db, run_id="wrong-run")
    assert rep["status"] == "critical" and "l5_run_id_mismatch" in reason_codes(rep)


def test_branch_head_missing_parent_and_cycle(tmp_path):
    dangling = tmp_path / "dangling-head.gen2.sqlite"
    build_healthy_store(dangling)
    with closing(sqlite3.connect(dangling)) as conn:
        conn.execute("UPDATE l5_branches SET head_revision_id='rev-9999' WHERE branch_id=?", (BRANCH_ID,))
        conn.commit()
    assert "branch_head_missing" in reason_codes(inspect_l5_storage(dangling))

    bad_head = tmp_path / "bad-head-root.gen2.sqlite"
    build_healthy_store(bad_head)
    with closing(sqlite3.connect(bad_head)) as conn:
        conn.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", ("b" * 64, BRANCH_ID))
        conn.commit()
    assert "branch_head_mismatch" in reason_codes(inspect_l5_storage(bad_head))

    missing_parent = tmp_path / "missing-parent.gen2.sqlite"
    build_healthy_store(missing_parent)
    with closing(sqlite3.connect(missing_parent)) as conn:
        conn.execute("DELETE FROM l5_revisions WHERE revision_id='rev-0001'")
        conn.commit()
    assert "revision_parent_missing" in reason_codes(inspect_l5_storage(missing_parent))

    cycle_db = tmp_path / "cycle.gen2.sqlite"
    build_healthy_store(cycle_db)
    with closing(sqlite3.connect(cycle_db)) as conn:
        h1 = json.loads(conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0001'").fetchone()[0].decode("utf-8"))
        h1.update(parent_revision_id="rev-0001", parent_root="c" * 64)
        r1_new = recompute_header_blob(conn, "rev-0001", h1)
        h2 = json.loads(conn.execute("SELECT header FROM l5_revisions WHERE revision_id='rev-0002'").fetchone()[0].decode("utf-8"))
        h2["parent_root"] = r1_new
        r2_new = recompute_header_blob(conn, "rev-0002", h2)
        conn.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", (r2_new, BRANCH_ID))
        conn.commit()
    rep = inspect_l5_storage(cycle_db)
    assert rep["status"] == "critical" and "revision_cycle_detected" in reason_codes(rep)


def test_poisoned_l5_index_warns_and_never_fools_closed_seq(tmp_path):
    db_path = tmp_path / "poison-index.gen2.sqlite"
    info = build_healthy_store(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("DELETE FROM l5_index WHERE key='c-000'")
        conn.execute("UPDATE l5_index SET position=999 WHERE key='c-001'")
        conn.execute("INSERT INTO l5_index VALUES ('cmd', 'fake-key', ?, 0)", ("d" * 64,))
        conn.commit()
    rep = inspect_l5_storage(db_path)
    assert rep["status"] == "warning" and reason_codes(rep) == {"dangling_locator_index"}
    assert rep["locator_index"]["dangling_rows"] == 1 and rep["locator_index"]["authenticated"] is False
    assert "unauthenticated locator cache" in rep["reasons"][0]["message"].lower()

    with closing(L5Store(db_path, run_id=RUN_ID)) as store:
        data = store.get_json(info["summary"])["closed"]["tour.receipts"]
        closed = ClosedSeq("tour.receipts", data["base"], data["pages"], data["tail"])
        closed.load(store, keys=True)
        for key in info["page_keys"] + info["tail_keys"]:
            assert closed.contains(store, key) is True
        assert closed.contains(store, "cmd:fake-key") is False
        assert closed.contains(store, "cmd:never-existed") is False


def test_file_replaced_and_truncated_sqlite_header_and_non_l5_db(tmp_path):
    db_path = tmp_path / "replaced.gen2.sqlite"
    build_healthy_store(db_path)
    with closing(L5Store(db_path, run_id=RUN_ID)) as store:
        store.assert_same_file()
        replacement = tmp_path / "replacement.gen2.sqlite"
        shutil.copy2(db_path, replacement)
        os.replace(replacement, db_path)
        with pytest.raises(G2ConflictError, match="replaced"):
            store.assert_same_file()
        os.unlink(db_path)
        with pytest.raises(G2ConflictError, match="removed"):
            store.assert_same_file()

    corrupt_hdr = tmp_path / "bad-sqlite-header.gen2.sqlite"
    corrupt_hdr.write_bytes(b"NOT A VALID SQLITE FILE HEADER!!" * 200)
    before = file_snapshot(corrupt_hdr)
    assert storage_check.main([str(corrupt_hdr), "--gen2-l5"]) == 2
    assert file_snapshot(corrupt_hdr) == before

    plain_db = tmp_path / "plain.sqlite"
    with closing(sqlite3.connect(plain_db)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE unrelated(id INTEGER PRIMARY KEY)")
        conn.commit()
    assert "l5_schema_missing" in reason_codes(inspect_l5_storage(plain_db))
    assert "database_missing" in reason_codes(inspect_l5_storage(tmp_path / "does-not-exist.sqlite"))


def test_xz_magic_invalid_and_no_verify_blobs_and_fork_shared_lineage(tmp_path):
    fork_db = tmp_path / "fork.gen2.sqlite"
    build_healthy_store(fork_db, with_fork=True, compact_cold=True)
    rep = inspect_l5_storage(fork_db, verify_blobs=True, run_id=RUN_ID)
    assert rep["status"] == "ok" and rep["branches"]["count"] == 2
    assert rep["revisions"]["verified_reachable"] == 3

    rep_fast = inspect_l5_storage(fork_db, verify_blobs=False, run_id=RUN_ID)
    assert rep_fast["status"] == "ok" and rep_fast["blobs"]["checked"] is False
    assert rep_fast["blobs"]["verified_blobs"] == 0

    bad_xz = tmp_path / "bad-xz-magic.gen2.sqlite"
    info = build_healthy_store(bad_xz)
    with closing(sqlite3.connect(bad_xz)) as conn:
        conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (XZ_MAGIC + b"\x00\x01\x02garbage", info["win_event"]))
        conn.commit()
    rep = inspect_l5_storage(bad_xz)
    assert rep["status"] == "critical" and "blob_corrupt" in reason_codes(rep)

    sample = b"hello world" * 100
    packed = lzma.compress(sample, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE)
    codec, text, err = l5_storage_health._inflate_blob(hashlib.sha256(sample).hexdigest(), packed)
    assert (codec, err) == ("xz", None) and text == sample.decode("utf-8")


def test_read_only_non_mutation_healthy_and_active_wal(tmp_path, capsys):
    healthy = tmp_path / "healthy.gen2.sqlite"
    build_healthy_store(healthy, compact_cold=True, with_draft=True, with_fork=True)
    main_db_before = file_snapshot(healthy)[healthy.name]
    assert inspect_l5_storage(healthy, integrity="full", verify_blobs=True, run_id=RUN_ID)["status"] == "ok"
    assert file_snapshot(healthy)[healthy.name] == main_db_before

    snap_before = file_snapshot(healthy)
    assert inspect_l5_storage(healthy, integrity="full", verify_blobs=True, run_id=RUN_ID)["status"] == "ok"
    assert file_snapshot(healthy) == snap_before
    assert storage_check.main([str(healthy), "--gen2-l5", "--verify-blobs", "--run-id", RUN_ID]) == 0
    assert json.loads(capsys.readouterr().out)["schema_version"] == SCHEMA_VERSION
    assert file_snapshot(healthy) == snap_before
    assert storage_check.main([str(healthy), "--gen2-l5", "--no-verify-blobs"]) == 0
    assert json.loads(capsys.readouterr().out)["blobs"]["checked"] is False
    assert file_snapshot(healthy) == snap_before

    active = tmp_path / "active-wal.gen2.sqlite"
    build_healthy_store(active, compact_cold=True)
    with closing(L5Store(active, run_id=RUN_ID)) as writer:
        writer.put_blob(u_text({"wal_frame": "committed-uncheckpointed"}))
        assert Path(str(active) + "-wal").stat().st_size > 0
        before_data = {k: v for k, v in file_snapshot(active).items() if not k.endswith("-shm")}
        rep_active = inspect_l5_storage(active, integrity="full", verify_blobs=True, run_id=RUN_ID)
        assert rep_active["status"] == "ok" and rep_active["database"]["wal_bytes"] > 0
        assert {k: v for k, v in file_snapshot(active).items() if not k.endswith("-shm")} == before_data


def test_read_only_corrupt_and_cli_compat(tmp_path, monkeypatch, capsys):
    corrupt = tmp_path / "corrupt.gen2.sqlite"
    info = build_healthy_store(corrupt, compact_cold=True)
    with closing(sqlite3.connect(corrupt)) as conn:
        conn.execute("DELETE FROM l5_blobs WHERE digest=?", (info["step2"],))
        conn.execute("UPDATE l5_blobs SET body=X'000102' WHERE digest=?", (info["win_event"],))
        conn.commit()
    main_before = file_snapshot(corrupt)[corrupt.name]
    rep = inspect_l5_storage(corrupt, integrity="full", verify_blobs=True)
    assert rep["status"] == "critical" and {"blob_missing_ref", "blob_corrupt"} <= reason_codes(rep)
    assert file_snapshot(corrupt)[corrupt.name] == main_before

    corrupt_before = file_snapshot(corrupt)
    assert storage_check.main([str(corrupt), "--gen2-l5"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "critical"
    assert file_snapshot(corrupt) == corrupt_before

    sentinel = {"schema_version": "engine_storage_health.v1", "status": "ok", "reasons": []}
    captured = {}
    monkeypatch.setattr(storage_check, "inspect_storage", lambda db, *, integrity="full": captured.update(database=db, integrity=integrity) or sentinel)
    assert storage_check.main([str(corrupt), "--integrity", "quick"]) == 0
    assert json.loads(capsys.readouterr().out) == sentinel
    assert captured == {"database": str(corrupt), "integrity": "quick"}
    assert l5_storage_health.main([str(corrupt), "--budget-seconds", "0"]) == 3
