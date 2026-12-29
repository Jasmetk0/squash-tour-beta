"""Portable journal schema migration and staging cleanup."""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.experiment_gen2.portable import (
    PortableArchiveError,
)
from beta_engine.experiment_gen2.portable.backups import ImportReceiptStore
from beta_engine.experiment_gen2.portable.tx_journal import _cleanup_ephemeral_path, _cleanup_stale_ephemeral_dirs


def test_journal_cleanup_only_removes_direct_confirmation_staging(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    live = root / ".archive-jobs" / "active"
    live.mkdir(parents=True)
    (live / "upload").write_bytes(b"unfinished")
    stage = root / ".gen2-imp-confirm-staging"
    nested = stage / "nested"
    nested.mkdir(parents=True)
    other = root / ".archive-jobs-other"
    other.mkdir()
    for path in (live.parent, live, other, nested, root / ".gen2-imp-confirm-invalid\x00"):
        assert not _cleanup_ephemeral_path(str(path), root=root)
    assert (live / "upload").read_bytes() == b"unfinished"
    assert other.is_dir() and nested.is_dir()
    with monkeypatch.context() as patch:
        patch.setattr(shutil, "rmtree", lambda path, ignore_errors: None)
        assert not _cleanup_ephemeral_path(str(stage), root=root)
    assert _cleanup_ephemeral_path(str(stage), root=root)
    assert not stage.exists()


def test_startup_cleanup_preserves_active_jobs_and_reports_only_matching_directories(tmp_path: Path):
    root = tmp_path.resolve()
    active = root / ".archive-jobs" / "active"
    active.mkdir(parents=True)
    (active / "upload.sqg2").write_bytes(b"pending")
    (root / "runs").mkdir()
    (root / ".gen2-http-imp-file").write_bytes(b"keep")
    expected = [".gen2-http-exp-a", ".gen2-job-up-z", "backups/.backup-partial", ".archive-jobs/idle"]
    for name in reversed(expected):
        (root / name).mkdir(parents=True)

    jobs = frozenset({active})
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=jobs) == expected
    assert all(not (root / name).exists() for name in expected)
    assert (active / "upload.sqg2").read_bytes() == b"pending"
    assert (root / "runs").is_dir()
    assert (root / ".gen2-http-imp-file").read_bytes() == b"keep"
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=jobs) == []


def test_cleanup_retries_failed_removal_without_claiming_success(tmp_path: Path, monkeypatch):
    root = tmp_path.resolve()
    locked = root / ".gen2-http-imp-a"
    idle = root / ".gen2-http-imp-b"
    locked.mkdir()
    idle.mkdir()
    remove = shutil.rmtree

    def simulate_busy_directory(path, *, ignore_errors):
        assert ignore_errors
        if path != locked:
            remove(path, ignore_errors=ignore_errors)

    with monkeypatch.context() as patch:
        patch.setattr(shutil, "rmtree", simulate_busy_directory)
        assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=frozenset()) == [idle.name]
    assert locked.is_dir() and not idle.exists()
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=frozenset()) == [locked.name]
    assert not locked.exists()


def test_cleanup_skips_linked_job_parent(tmp_path: Path):
    root = tmp_path.resolve()
    retained = root / "retained"
    (retained / "job").mkdir(parents=True)
    try:
        (root / ".archive-jobs").symlink_to(retained, target_is_directory=True)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        pytest.skip("This Windows account lacks the privilege to create symbolic links")
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=frozenset()) == []
    assert (retained / "job").is_dir()


def test_receipt_migration_rolls_back_before_retry_and_preserves_receipt(tmp_path: Path):
    store = ImportReceiptStore(tmp_path)
    inputs = dict(command_id="prior", archive_digest="a" * 64, preview_fingerprint="b" * 64,
                  mode="independent_copy", target_display_name="Prior")
    receipt = {"run_id": "existing"}
    store.record(**inputs, receipt=receipt)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as db:
        db.execute("DROP TABLE managed_import_tx")
        db.execute("PRAGMA user_version = 1")

        def deny_version_write(action, name, value, _database, _source):
            if (action, name) == (sqlite3.SQLITE_PRAGMA, "user_version") and value is not None:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        db.set_authorizer(deny_version_write)
        with pytest.raises(sqlite3.DatabaseError):
            store._install_schema_v2(db)
        assert not db.in_transaction

    with closing(sqlite3.connect(store.path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
        assert db.execute("SELECT 1 FROM sqlite_master WHERE name='managed_import_tx'").fetchone() is None
    assert store.lookup(**inputs) == receipt
    with closing(store.connect()) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert db.execute("SELECT count(*) FROM managed_import_tx").fetchone()[0] == 0


def test_journal_never_initializes_an_unmarked_database_with_existing_tables(tmp_path):
    store = ImportReceiptStore(tmp_path)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as reader:
        assert store._schema_version(reader) == 0
        with closing(sqlite3.connect(store.path, isolation_level=None)) as writer:
            writer.execute("CREATE TABLE l5_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            writer.execute("INSERT INTO l5_meta VALUES ('run_id', 'preserve')")
        before = store.path.read_bytes()
        with pytest.raises(PortableArchiveError) as error:
            store._install_schema_v2(reader)
        assert error.value.code == "storage_corrupt"
        assert not reader.in_transaction
        with pytest.raises(PortableArchiveError) as error, closing(store.connect()):
            pytest.fail("A foreign database cannot be opened as an import journal")
        assert error.value.code == "storage_corrupt"
        assert store.path.read_bytes() == before


def test_schema_installation_rechecks_identity_under_the_write_lock(tmp_path):
    store = ImportReceiptStore(tmp_path)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as reader:
        assert store._schema_version(reader) == 0
        with closing(sqlite3.connect(store.path, isolation_level=None)) as writer:
            writer.execute("PRAGMA application_id = 123")
            writer.execute("PRAGMA user_version = 1")
        with pytest.raises(PortableArchiveError) as error:
            store._install_schema_v2(reader)
        assert error.value.code == "storage_corrupt"
        assert not reader.in_transaction
        assert reader.execute("PRAGMA application_id").fetchone() == (123,)
        assert reader.execute("PRAGMA user_version").fetchone() == (1,)
        assert reader.execute("SELECT count(*) FROM sqlite_master").fetchone() == (0,)


def test_second_journal_opener_accepts_a_completed_migration_without_schema_writes(tmp_path):
    store = ImportReceiptStore(tmp_path)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as reader:
        assert store._schema_version(reader) == 0
        with closing(store.connect()) as writer:
            assert not writer.in_transaction

        def reject_reinitialization(action, name, value, _database, _source):
            writes_pragma = action == sqlite3.SQLITE_PRAGMA and value is not None
            if action == sqlite3.SQLITE_CREATE_TABLE or writes_pragma:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        reader.set_authorizer(reject_reinitialization)
        store._install_schema_v2(reader)
        assert store._schema_version(reader) == 2
        assert not reader.in_transaction
