"""Physical SQLite backup failure boundaries; no engine bootstrap or simulation."""

from __future__ import annotations

import errno
import json
import operator
import sqlite3
import time
from contextlib import closing
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from beta_engine.infrastructure.db import sqlite_safety_backup as backup


pytestmark = pytest.mark.pr_critical


def _database(path: Path):
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA wal_autocheckpoint=0")
    connection.execute('CREATE TABLE "odd""table" (id INTEGER PRIMARY KEY, payload BLOB)')
    connection.execute('INSERT INTO "odd""table" VALUES (1, ?)', (b"committed\x00bytes",))
    connection.commit()
    return connection


def _rows(path: Path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        return connection.execute('SELECT * FROM "odd""table" ORDER BY id').fetchall()


def _closed_database(path: Path):
    with closing(_database(path)):
        pass
    return path


def _assert_unpublished(directory: Path):
    assert not directory.exists()


def _install_source_connection(monkeypatch, source: Path, connection_type):
    original_connect = sqlite3.connect
    source_uri = source.resolve().as_uri()

    def connect(database, *args, **options):
        if options.get("uri") and str(database).startswith(source_uri):
            options["factory"] = connection_type
        return original_connect(database, *args, **options)

    monkeypatch.setattr(backup.sqlite3, "connect", connect)


def test_snapshot_copies_committed_wal_without_touching_source(tmp_path):
    source = tmp_path / "source data.db"
    with closing(_database(source)) as writer:
        writer.execute('INSERT INTO "odd""table" VALUES (2, ?)', (b"uncommitted",))
        wal = Path(str(source) + "-wal")
        before = (source.read_bytes(), wal.read_bytes())
        descriptor = backup.create_sqlite_safety_backup(source, tmp_path / "snapshot")
        assert (source.read_bytes(), wal.read_bytes()) == before
        writer.rollback()
    snapshot = tmp_path / "snapshot" / backup.DATABASE_FILENAME
    assert _rows(snapshot) == [(1, b"committed\x00bytes")]
    assert descriptor.to_dict()["scope"] == "whole_sqlite_database"
    assert descriptor.to_dict()["physical_verified"] is True
    assert {path.name for path in snapshot.parent.iterdir()} == {backup.DATABASE_FILENAME}
    with closing(sqlite3.connect(snapshot)) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone() == ("delete",)
    source.unlink()
    assert _rows(snapshot) == [(1, b"committed\x00bytes")]


def test_snapshot_remains_at_read_boundary_after_another_wal_commit(tmp_path, monkeypatch):
    source = tmp_path / "source.db"
    with closing(_database(source)) as writer:
        class ConcurrentCommit(sqlite3.Connection):
            def backup(self, target, **options):
                writer.execute('INSERT INTO "odd""table" VALUES (2, ?)', (b"later commit",))
                writer.commit()
                return super().backup(target, **options)

        _install_source_connection(monkeypatch, source, ConcurrentCommit)
        backup.create_sqlite_safety_backup(source, tmp_path / "snapshot")
        assert writer.execute('SELECT count(*) FROM "odd""table"').fetchone() == (2,)
    assert _rows(tmp_path / "snapshot" / backup.DATABASE_FILENAME) == [
        (1, b"committed\x00bytes")
    ]


def _skip_unsupported_link(exc: OSError):
    if exc.errno not in {errno.EPERM, errno.EACCES, errno.ENOTSUP, errno.ENOSYS}:
        raise exc
    pytest.skip(f"Links unavailable on this filesystem: {exc}")


def _hardlink(source: Path, target: Path):
    try:
        target.hardlink_to(source)
    except OSError as exc:
        _skip_unsupported_link(exc)
    return target


def _broken_symlink(source: Path, target: Path):
    try:
        target.symlink_to(source.parent / "missing-target")
    except OSError as exc:
        _skip_unsupported_link(exc)
    return target


def _empty_directory(_source: Path, target: Path):
    target.mkdir()
    return target


@pytest.mark.parametrize("destination_kind", ["source", "hardlink", "broken_symlink", "directory"])
def test_snapshot_never_replaces_an_existing_destination(tmp_path, destination_kind):
    source = _closed_database(tmp_path / "source.db")
    creators = {
        "source": lambda current, _target: current,
        "hardlink": _hardlink,
        "broken_symlink": _broken_symlink,
        "directory": _empty_directory,
    }
    destination = creators[destination_kind](source, tmp_path / "occupied")
    original = source.read_bytes()
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.create_sqlite_safety_backup(source, destination)
    assert refused.value.code in {"destination_exists", "unsafe_path"}
    assert refused.value.published is False
    assert source.read_bytes() == original
    assert destination.exists() or destination.is_symlink()


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
@pytest.mark.parametrize("sidecar_kind", ["file", "dangling_symlink"])
def test_restore_refuses_a_snapshot_with_sidecar_dependencies(tmp_path, suffix, sidecar_kind):
    source = _closed_database(tmp_path / "source.db")
    descriptor = backup.create_sqlite_safety_backup(source, tmp_path / "snapshot")
    snapshot = tmp_path / "snapshot" / backup.DATABASE_FILENAME
    sidecar = Path(str(snapshot) + suffix)
    if sidecar_kind == "file":
        sidecar.write_bytes(b"belongs to another SQLite state")
    else:
        _broken_symlink(snapshot, sidecar)
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.restore_sqlite_safety_backup(
            snapshot, tmp_path / "restore", expected_descriptor=descriptor,
        )
    assert refused.value.code == "source_sidecars"
    assert refused.value.published is False
    if sidecar_kind == "file":
        assert sidecar.read_bytes() == b"belongs to another SQLite state"
    else:
        assert sidecar.is_symlink()
    _assert_unpublished(tmp_path / "restore")


def test_restore_is_bound_to_the_expected_snapshot_hash(tmp_path):
    source = _closed_database(tmp_path / "source.db")
    descriptor = backup.create_sqlite_safety_backup(source, tmp_path / "snapshot")
    changed = descriptor.to_dict()
    changed["sha256"] = "0" * 64
    expected = backup.SqliteSnapshotDescriptor.from_dict(changed)
    snapshot = tmp_path / "snapshot" / backup.DATABASE_FILENAME
    original = snapshot.read_bytes()
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.restore_sqlite_safety_backup(
            snapshot, tmp_path / "restore", expected_descriptor=expected,
        )
    assert refused.value.code == "snapshot_mismatch"
    assert refused.value.published is False
    assert snapshot.read_bytes() == original
    _assert_unpublished(tmp_path / "restore")


def test_cancelled_snapshot_publishes_nothing(tmp_path):
    source = _closed_database(tmp_path / "source.db")
    original = source.read_bytes()
    control = backup.BackupControl(cancelled=lambda: True)
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.create_sqlite_safety_backup(source, tmp_path / "snapshot", control=control)
    assert refused.value.code == "backup_cancelled"
    assert refused.value.published is False
    assert source.read_bytes() == original
    _assert_unpublished(tmp_path / "snapshot")


def test_snapshot_deadline_aborts_before_publication(tmp_path, monkeypatch):
    source = _closed_database(tmp_path / "source.db")
    original = source.read_bytes()

    class SlowBackup(sqlite3.Connection):
        def backup(self, target, **options):
            time.sleep(0.03)
            return super().backup(target, **options)

    _install_source_connection(monkeypatch, source, SlowBackup)
    control = backup.BackupControl(timeout_seconds=0.01)
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.create_sqlite_safety_backup(source, tmp_path / "snapshot", control=control)
    assert refused.value.code == "backup_timeout"
    assert refused.value.published is False
    assert source.read_bytes() == original
    _assert_unpublished(tmp_path / "snapshot")


def test_foreign_key_verification_failure_keeps_source_and_no_snapshot(tmp_path):
    source = tmp_path / "source.db"
    with closing(sqlite3.connect(source)) as connection:
        connection.executescript(
            "CREATE TABLE parents (id INTEGER PRIMARY KEY);"
            "CREATE TABLE children (parent_id INTEGER REFERENCES parents(id));"
            "INSERT INTO children VALUES (42);"
        )
        connection.commit()
    original = source.read_bytes()
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.create_sqlite_safety_backup(source, tmp_path / "snapshot")
    assert refused.value.code == "integrity_failed"
    assert refused.value.published is False
    assert source.read_bytes() == original
    _assert_unpublished(tmp_path / "snapshot")


def test_file_fsync_failure_before_publish_cleans_up_and_retry_succeeds(tmp_path, monkeypatch):
    source = _closed_database(tmp_path / "source.db")
    original = source.read_bytes()
    directory = tmp_path / "snapshot"
    fsync_file = backup._fsync_file

    def full_disk(_path):
        raise OSError(errno.ENOSPC, "injected file fsync failure")

    monkeypatch.setattr(backup, "_fsync_file", full_disk)
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.create_sqlite_safety_backup(source, directory)
    assert refused.value.code == "insufficient_space"
    assert refused.value.published is False
    assert source.read_bytes() == original
    _assert_unpublished(directory)
    monkeypatch.setattr(backup, "_fsync_file", fsync_file)
    descriptor = backup.create_sqlite_safety_backup(source, directory)
    assert descriptor.to_dict()["physical_verified"] is True


def test_publish_collision_preserves_the_other_file(tmp_path, monkeypatch):
    source = _closed_database(tmp_path / "source.db")
    directory = tmp_path / "snapshot"
    publish_file = backup._publish_file

    def competing_publish(stage, target):
        target.write_bytes(b"another operation owns this file")
        return publish_file(stage, target)

    monkeypatch.setattr(backup, "_publish_file", competing_publish)
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.create_sqlite_safety_backup(source, directory)
    assert refused.value.code == "destination_exists"
    assert refused.value.published is False
    assert (directory / backup.DATABASE_FILENAME).read_bytes() == b"another operation owns this file"
    assert {path.name for path in directory.iterdir()} == {backup.DATABASE_FILENAME}


def test_directory_fsync_failure_after_publish_keeps_valid_final_file(tmp_path, monkeypatch):
    source = _closed_database(tmp_path / "source.db")
    original = source.read_bytes()
    directory = tmp_path / "snapshot"
    snapshot = directory / backup.DATABASE_FILENAME
    fsync_directory = backup._fsync_directory

    def fail_after_publish(path):
        if snapshot.exists():
            raise OSError(errno.EIO, "injected directory fsync failure")
        return fsync_directory(path)

    monkeypatch.setattr(backup, "_fsync_directory", fail_after_publish)
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.create_sqlite_safety_backup(source, directory)
    assert refused.value.code == "publication_uncertain"
    assert refused.value.published is True
    assert _rows(snapshot) == [(1, b"committed\x00bytes")]
    assert {path.name for path in directory.iterdir()} == {backup.DATABASE_FILENAME}
    assert source.read_bytes() == original


@pytest.fixture(scope="module")
def portable_descriptor(tmp_path_factory):
    directory = tmp_path_factory.mktemp("sqlite-descriptor")
    source = _closed_database(directory / "source.db")
    return backup.create_sqlite_safety_backup(source, directory / "snapshot")


def test_descriptor_does_not_share_mutable_nested_input_or_output(portable_descriptor):
    original = json.dumps(portable_descriptor.to_dict(), sort_keys=True)
    incoming = json.loads(original)
    decoded = backup.SqliteSnapshotDescriptor.from_dict(incoming)
    incoming["sqlite"]["table_row_counts"].clear()
    incoming["durability"]["file_fsynced"] = False
    outgoing = decoded.to_dict()
    outgoing["sqlite"]["table_row_counts"].clear()
    outgoing["durability"]["directory_fsynced"] = not decoded.directory_fsynced
    assert json.dumps(decoded.to_dict(), sort_keys=True) == original
    assert json.dumps(portable_descriptor.to_dict(), sort_keys=True) == original
    with pytest.raises(FrozenInstanceError):
        setattr(decoded, "sha256", "0" * 64)
    with pytest.raises(FrozenInstanceError):
        setattr(decoded.facts, "page_count", 1)
    with pytest.raises(TypeError):
        operator.setitem(decoded.facts.table_row_counts[0], 1, 999)


def _change_field(wire, path, value):
    current = wire
    for key in path[:-1]:
        current = current[key]
    current[path[-1]] = value


@pytest.mark.parametrize(("path", "value"), [
    (("format",), "squash_engine_sqlite_safety_snapshot.v99"),
    (("scope",), "single_run"),
    (("physical_verified",), 1),
    (("size_bytes",), 1),
    (("sqlite", "page_count"), True),
    (("sqlite", "table_row_counts", 'odd"table'), True),
    (("durability", "file_fsynced"), 1),
])
def test_descriptor_rejects_unsupported_or_coerced_evidence(portable_descriptor, path, value):
    wire = portable_descriptor.to_dict()
    _change_field(wire, path, value)
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.SqliteSnapshotDescriptor.from_dict(wire)
    assert refused.value.code == "descriptor_invalid"


@pytest.mark.parametrize("seconds", [True, float("nan"), float("inf"), float("-inf"), 0, -1])
def test_deadline_requires_a_finite_positive_number(seconds):
    with pytest.raises(backup.SqliteSafetyBackupError) as refused:
        backup.BackupControl(timeout_seconds=seconds)
    assert refused.value.code == "invalid_control"


def test_cancellation_interrupts_a_real_partially_copied_database(tmp_path, monkeypatch):
    source = tmp_path / "source.db"
    entered_backup = [False]

    class CancellingBackup(sqlite3.Connection):
        def backup(self, target, **options):
            entered_backup[0] = True
            return super().backup(target, **options)

    with closing(_database(source)) as writer:
        writer.execute('INSERT INTO "odd""table" VALUES (2, zeroblob(2097152))')
        writer.commit()
        assert writer.execute("PRAGMA page_count").fetchone()[0] > 256
        wal = Path(str(source) + "-wal")
        before = (source.read_bytes(), wal.read_bytes())
        _install_source_connection(monkeypatch, source, CancellingBackup)
        control = backup.BackupControl(cancelled=lambda: entered_backup[0])
        with pytest.raises(backup.SqliteSafetyBackupError) as refused:
            backup.create_sqlite_safety_backup(source, tmp_path / "snapshot", control=control)
        assert refused.value.code == "backup_cancelled"
        assert refused.value.published is False
        assert entered_backup[0] is True
        assert (source.read_bytes(), wal.read_bytes()) == before
    _assert_unpublished(tmp_path / "snapshot")


def test_locked_source_retries_only_until_the_finite_deadline(tmp_path):
    source = _closed_database(tmp_path / "source.db")
    with closing(sqlite3.connect(source, isolation_level=None)) as locker:
        assert locker.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",)
        original = source.read_bytes()
        locker.execute("BEGIN EXCLUSIVE")
        control = backup.BackupControl(timeout_seconds=0.03)
        with pytest.raises(backup.SqliteSafetyBackupError) as refused:
            backup.create_sqlite_safety_backup(source, tmp_path / "snapshot", control=control)
        assert refused.value.code == "backup_timeout"
        assert refused.value.published is False
        assert source.read_bytes() == original
        locker.rollback()
    _assert_unpublished(tmp_path / "snapshot")
