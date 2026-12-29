"""Integrity checks for the offline Full Archive benchmark, using tiny SQLite rows."""
import hashlib
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.l5store import SCHEMA_L5
from beta_engine.experiment_gen2.portable import FULL_ARCHIVE_FORMAT, FULL_ARCHIVE_SCOPE
from tools import bench_gen2_portable_saved as probe


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_probe_refuses_partial_copy(tmp_path, suffix):
    source = tmp_path / "source.sqlite"
    source.write_bytes(b"fixture")
    (tmp_path / f"source.sqlite{suffix}").touch()
    with pytest.raises(ValueError, match="checkpoint"):
        probe._closed_digest(source)


def test_probe_refuses_new_wal_during_digest(tmp_path, monkeypatch):
    from tools import audit_gen2_fax_saved_pilot

    source = tmp_path / "source.sqlite"
    source.write_bytes(b"fixture")

    def concurrent_write(stream, algorithm):
        digest = hashlib.file_digest(stream, algorithm)
        (tmp_path / "source.sqlite-wal").touch()
        return digest

    monkeypatch.setattr(audit_gen2_fax_saved_pilot, "hashlib", SimpleNamespace(file_digest=concurrent_write))
    with pytest.raises(ValueError, match="sidecar"):
        probe._closed_digest(source)


def test_probe_refuses_link_to_source(tmp_path):
    source, link = tmp_path / "source.sqlite", tmp_path / "alias.sqlite"
    source.write_bytes(b"fixture")
    try:
        link.symlink_to(source)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        pytest.skip("This Windows account cannot create a symbolic link")
    with pytest.raises(ValueError, match="regular"):
        probe._closed_digest(link)


def test_probe_refuses_replaced_source_with_identical_bytes(tmp_path):
    source, replacement = tmp_path / "source.sqlite", tmp_path / "new.sqlite"
    source.write_bytes(b"fixture")
    replacement.write_bytes(source.read_bytes())
    identity, digest = source.lstat(), probe._closed_digest(source)
    replacement.replace(source)
    with pytest.raises(RuntimeError, match="Source changed"):
        probe._check_files(source, identity, digest, tmp_path, {})


def _rows(path, branches, *, source):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(SCHEMA_L5)
        db.executemany("INSERT INTO l5_branches VALUES (?, ?, ?)", branches)
        db.execute("INSERT INTO l5_revisions VALUES ('one', 'a', 1, 'root', x'01')")
        db.execute("INSERT INTO l5_blobs VALUES ('live', x'02')")
        if source:
            db.execute("INSERT INTO l5_blobs VALUES ('unreachable', x'03')")


@pytest.mark.parametrize("sql,reason", [
    ("UPDATE l5_branches SET head_root='different' WHERE branch_id='b'", "branch"),
    ("UPDATE l5_revisions SET header=x'03'", "revisions"),
    ("UPDATE l5_blobs SET body=x'03'", "blobs"),
    ("UPDATE l5_blobs SET digest='other'", "blobs"),
    ("DELETE FROM l5_blobs", "blobs"),
])
def test_probe_checks_all_restored_rows_even_when_receipt_matches(tmp_path, sql, reason):
    branches = [("a", "one", "root"), ("b", "one", "root")]
    _rows(tmp_path / "source.sqlite", branches, source=True)
    target = tmp_path / "restored.sqlite"
    _rows(target, reversed(branches), source=False)
    common = {
        "archive_size_bytes": 100, "archive_digest": "a" * 64, "revision_count": 1, "blob_count": 1,
        "run_id": "run", "primary_branch_id": "a", "viewer_branch_id": "b",
    }
    preview = dict(
        common, format=FULL_ARCHIVE_FORMAT, scope=FULL_ARCHIVE_SCOPE,
        expected_branch_heads={b: [rid, head] for b, rid, head in branches},
    )
    receipt = dict(common, mode="new", sporting_run_id="run", restored_branch_ids=["a", "b"])
    cold = {"head": "one", "head_root": "root"}
    probe._check_transfer(tmp_path, preview, receipt, cold)
    with closing(sqlite3.connect(target)) as db, db:
        db.execute(sql)
    with pytest.raises(RuntimeError, match=reason):
        probe._check_transfer(tmp_path, preview, receipt, cold)


def test_probe_never_replaces_existing_private_copy(tmp_path):
    source = tmp_path / "input.sqlite"
    source.write_bytes(b"fixture")
    previous = tmp_path / "source.sqlite"
    previous.write_bytes(b"already here")
    with pytest.raises(FileExistsError):
        probe.run(source, tmp_path)
    assert source.read_bytes() == b"fixture"
    assert previous.read_bytes() == b"already here"


def test_retention_rejects_an_existing_directory_before_any_work(tmp_path):
    source = tmp_path / "input.sqlite"
    source.write_bytes(b"fixture")
    keep = tmp_path / "private"
    keep.mkdir()
    existing = keep / "fax.sqlite"
    existing.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        probe.run(source, tmp_path, keep_import=keep)
    assert existing.read_bytes() == b"original"
    assert not (tmp_path / "source.sqlite").exists()


@pytest.mark.parametrize("damage", ["none", "copy", "source-wal", "retained", "retained-wal"])
def test_pre_open_copy_is_distinct_from_the_opened_store(tmp_path, monkeypatch, damage):
    source = tmp_path / "input.sqlite"
    source.write_bytes(b"fixture")
    target = tmp_path / "restored.sqlite"
    keep = tmp_path / "retained"
    closed = keep / "fax.sqlite"
    original = probe._copy_closed
    order = []

    def copy(src, dst, digest):
        if src == target and damage == "copy":
            src.write_bytes(b"changed")
        original(src, dst, digest)
        if src == target and damage == "source-wal":
            (tmp_path / "restored.sqlite-wal").touch()

    def phase(root, key, timings, *args, **kwargs):
        order.append(key)
        timings[key] = {"wall_ns": 10}
        if key == "export":
            (root / "full.sqg2").write_bytes(b"zip")
        if key == "import":
            target.write_bytes(b"before")
        if key == "cold":
            assert closed.read_bytes() == target.read_bytes() == b"before"
            target.write_bytes(b"opened")
            if damage == "retained":
                closed.write_bytes(b"tampered")
            elif damage == "retained-wal":
                (keep / "fax.sqlite-wal").touch()
        return {
            "archive_digest": hashlib.sha256(b"zip").hexdigest(), "archive_size_bytes": 3,
            "revision_count": 1, "blob_count": 1, "expected_branch_heads": {},
            "rng_contract": {}, "cold_open_phases": {},
        }

    monkeypatch.setattr(probe, "_phase", phase)
    monkeypatch.setattr(probe, "_copy_closed", copy)
    monkeypatch.setattr(probe, "_check_transfer", lambda *args: None)
    if damage == "none":
        report = probe.run(source, tmp_path, keep_import=keep)
        assert report["restored_sha256_before_open"] == probe._closed_digest(closed)
        assert target.read_bytes() == b"opened" and closed.read_bytes() == b"before"
        assert order == ["preview", "export", "validate", "import", "cold"]
    else:
        with pytest.raises((ValueError, RuntimeError), match="changed|checkpoint"):
            probe.run(source, tmp_path, keep_import=keep)
        assert ("cold" in order) == damage.startswith("retained")
