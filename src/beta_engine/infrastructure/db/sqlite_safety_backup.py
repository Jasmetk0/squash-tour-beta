"""Internal whole-SQLite safety snapshots, independent of Run archive export.

This is a physical database boundary. It preserves every SQLite table, including
dirty Drafts and opaque/legacy rows, without bootstrapping or claiming that every
Run is semantically ready. The portable descriptor binds the exact standalone
file. Restore requires that descriptor and a new private destination directory.

The SQLite online-backup mechanism follows the existing experimental
tools/resilience/verified_backup.py; that tool and desktop ZIP behavior are
unchanged. This primitive adds cooperative cancellation, bounded busy retries,
and an exclusive destination namespace. It has no application/API wiring.
"""

from __future__ import annotations

import errno
import os
import sqlite3
import stat
from dataclasses import dataclass
from pathlib import Path

from beta_engine.infrastructure.db.sqlite_safety_backup_io import (
    PathIdentity,
    copy_snapshot_bytes as _copy_snapshot_bytes,
    digest_file as _digest_file,
    inspect_snapshot as _inspect_snapshot,
    path_identity as _path_identity,
    require_identity as _require_identity,
    require_source as _require_source,
    safe_path as _safe_path,
    snapshot_database as _snapshot_database,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_records import (
    DATABASE_FILENAME,
    SNAPSHOT_FORMAT,
    SNAPSHOT_SCOPE,
    BackupBudget,
    BackupControl,
    SqliteSafetyBackupError,
    SqliteSnapshotDescriptor,
)

__all__ = [
    "DATABASE_FILENAME", "SNAPSHOT_FORMAT", "SNAPSHOT_SCOPE", "BackupControl",
    "SqliteSafetyBackupError", "SqliteSnapshotDescriptor",
    "create_sqlite_safety_backup", "restore_sqlite_safety_backup",
]

_STAGE_FILENAME = ".engine.db.part"
_SPACE_ERRNOS = frozenset({errno.ENOSPC, errno.EFBIG, getattr(errno, "EDQUOT", errno.ENOSPC)})


@dataclass
class _Destination:
    directory: PathIdentity
    stage: PathIdentity
    published: bool = False

    @property
    def target(self) -> Path:
        return self.directory.path / DATABASE_FILENAME


def _create_stage(directory: PathIdentity) -> PathIdentity:
    _require_identity(directory)
    path = directory.path / _STAGE_FILENAME
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    try:
        observed = os.fstat(descriptor)
        return PathIdentity(path, observed.st_dev, observed.st_ino, stat.S_IFMT(observed.st_mode))
    finally:
        os.close(descriptor)


def _reserve_destination(value: Path) -> _Destination:
    directory = _safe_path(value)
    try:
        directory.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError as exc:
        raise SqliteSafetyBackupError(
            "destination_exists", "Choose a new directory; even an existing empty directory is refused.",
        ) from exc
    identity = _path_identity(directory)
    if identity.kind != stat.S_IFDIR:
        raise SqliteSafetyBackupError("unsafe_path", "The reserved destination directory was replaced.")
    try:
        return _Destination(identity, _create_stage(identity))
    except BaseException:
        _remove_empty_directory(identity)
        raise


def _remove_empty_directory(identity: PathIdentity) -> None:
    try:
        if identity.unchanged():
            identity.path.rmdir()
    except OSError:
        # Never recursively remove a directory or delete someone else's entry.
        pass


def _remove_stage(destination: _Destination) -> None:
    if destination.stage.unchanged():
        destination.stage.path.unlink()


def _cleanup(destination: _Destination | None) -> None:
    if destination is None:
        return
    try:
        if destination.directory.unchanged():
            _remove_stage(destination)
            _remove_empty_directory(destination.directory)
    except OSError:
        # Cleanup cannot turn a verified publication into a false rollback.
        pass


def _require_entries(destination: _Destination, expected: set[str]) -> None:
    _require_identity(destination.directory)
    names = {path.name for path in destination.directory.path.iterdir()}
    if names != expected:
        raise SqliteSafetyBackupError(
            "destination_exists", "An unexpected file or SQLite sidecar appeared in the reserved directory.",
        )


def _before_publish(destination: _Destination) -> None:
    _require_entries(destination, {_STAGE_FILENAME})
    _require_identity(destination.stage)


def _same_published_file(destination: _Destination) -> bool:
    try:
        observed = destination.target.lstat()
    except FileNotFoundError:
        return False
    return (observed.st_dev, observed.st_ino, stat.S_IFMT(observed.st_mode)) == (
        destination.stage.device, destination.stage.inode, destination.stage.kind,
    )


def _publish_file(stage: Path, target: Path) -> None:
    """Atomic no-overwrite publication; the directory is already exclusively owned."""
    try:
        if os.name == "nt":
            os.rename(stage, target)  # Windows refuses an existing target.
        else:
            os.link(stage, target, follow_symlinks=False)
    except FileExistsError as exc:
        raise SqliteSafetyBackupError(
            "destination_exists", "A file appeared at the publication target; it was not overwritten.",
        ) from exc


def _fsync_file(path: Path) -> None:
    descriptor = os.open(path, os.O_RDWR | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _fsync_directory(path: Path) -> bool:
    if os.name == "nt":
        # No directory fsync claim on Windows. The descriptor reports this
        # explicitly rather than treating filesystem journaling as a test.
        return False
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return True


def _finish_publication(destination: _Destination) -> bool:
    destination.published = True
    if not _same_published_file(destination):
        raise SqliteSafetyBackupError("publication_uncertain", "The published file identity changed.", published=True)
    _remove_stage(destination)
    _require_entries(destination, {DATABASE_FILENAME})
    directory_synced = _fsync_directory(destination.directory.path)
    parent_synced = _fsync_directory(destination.directory.path.parent)
    return directory_synced and parent_synced


def _publish_verified(destination: _Destination, content: tuple, budget: BackupBudget) -> SqliteSnapshotDescriptor:
    _before_publish(destination)
    _fsync_file(destination.stage.path)
    _fsync_directory(destination.directory.path)
    budget.check()
    _before_publish(destination)
    if _digest_file(destination.stage, budget) != content[:2]:
        raise SqliteSafetyBackupError("snapshot_mismatch", "The verified staged bytes changed before publication.")
    budget.check()
    _before_publish(destination)
    _publish_file(destination.stage.path, destination.target)
    synced = _finish_publication(destination)
    return SqliteSnapshotDescriptor(*content, directory_fsynced=synced)


def _write_stage(source: PathIdentity, target: PathIdentity, expected, budget: BackupBudget) -> None:
    if expected is None:
        _snapshot_database(source, target, budget)
    else:
        _copy_snapshot_bytes(source, target, budget)


def _space_error(exc: BaseException) -> bool:
    if isinstance(exc, OSError):
        return exc.errno in _SPACE_ERRNOS
    return getattr(exc, "sqlite_errorname", "") == "SQLITE_FULL"


def _known_failure(exc: BaseException) -> BaseException:
    if isinstance(exc, SqliteSafetyBackupError):
        return exc
    if _space_error(exc):
        return SqliteSafetyBackupError("insufficient_space", "The snapshot could not be completed because storage is full.")
    if isinstance(exc, OSError):
        return SqliteSafetyBackupError("write_failed", f"The filesystem operation failed: {exc}")
    if isinstance(exc, sqlite3.Error):
        return _sqlite_failure(exc)
    return exc


def _sqlite_failure(exc: sqlite3.Error) -> SqliteSafetyBackupError:
    name = getattr(exc, "sqlite_errorname", "")
    if name.startswith("SQLITE_IOERR") or name == "SQLITE_CANTOPEN":
        return SqliteSafetyBackupError("write_failed", f"The SQLite storage operation failed: {exc}")
    return SqliteSafetyBackupError("integrity_failed", f"The SQLite snapshot was refused: {exc}")


def _publication_started(destination: _Destination) -> bool:
    if destination.published:
        return True
    try:
        return _same_published_file(destination)
    except OSError:
        # An inaccessible publication target cannot support a rollback claim.
        return True


def _failure(exc: BaseException, destination: _Destination | None) -> BaseException:
    if destination is not None and _publication_started(destination):
        return SqliteSafetyBackupError(
            "publication_uncertain",
            "The final file may exist, but publication durability could not be confirmed; verify it before retrying.",
            published=True,
        )
    return _known_failure(exc)


def _budget(control: BackupControl | None) -> BackupBudget:
    if control is None:
        control = BackupControl()
    if type(control) is not BackupControl:
        raise SqliteSafetyBackupError("invalid_control", "Use the supported BackupControl representation.")
    return BackupBudget(control)


def _perform(source: Path, new_directory: Path, expected, control) -> SqliteSnapshotDescriptor:
    budget = _budget(control)
    destination = None
    try:
        original = _require_source(source, sealed=expected is not None)
        destination = _reserve_destination(new_directory)
        _write_stage(original, destination.stage, expected, budget)
        content = _inspect_snapshot(destination.stage, budget, expected=expected)
        return _publish_verified(destination, content, budget)
    except BaseException as exc:
        failure = _failure(exc, destination)
        if failure is exc:
            raise
        raise failure from exc
    finally:
        _cleanup(destination)


def create_sqlite_safety_backup(
    source: Path, new_directory: Path, *, control: BackupControl | None = None,
) -> SqliteSnapshotDescriptor:
    """Capture one committed SQLite snapshot into a new private directory.

    The destination's parent must already exist. The live source is opened
    read-only, with committed WAL frames included. The source's shared-memory
    lock bookkeeping may be used by SQLite; no source logical data is written.
    """
    return _perform(source, new_directory, None, control)


def restore_sqlite_safety_backup(
    source_snapshot: Path, new_directory: Path, *,
    expected_descriptor: SqliteSnapshotDescriptor, control: BackupControl | None = None,
) -> SqliteSnapshotDescriptor:
    """Restore exact standalone bytes into a new directory, without bootstrap.

    Source filename/location is irrelevant. WAL/SHM/rollback-journal sidecars
    are refused, including dangling links. Descriptor byte and physical facts
    must match before the independent restored database is published.
    """
    if type(expected_descriptor) is not SqliteSnapshotDescriptor:
        raise SqliteSafetyBackupError("descriptor_invalid", "Restore requires the supported immutable descriptor.")
    return _perform(source_snapshot, new_directory, expected_descriptor, control)
