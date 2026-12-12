"""Checked filesystem publication for the server-owned operation namespace."""

from __future__ import annotations

import os
from pathlib import Path
import stat

from beta_engine.domain.run_branch_archive import ArchiveError, decode
from beta_engine.infrastructure.db.run_restore_preparation_manifest import (
    OwnedDirectory, RunRestorePreparationError, read_bytes, write_new,
)
from beta_engine.infrastructure.db.run_restore_operation_records import (
    MAX_RECORD_BYTES, OPERATION_FILENAME, PREPARATION_DIRECTORY, REQUEST_FILENAME,
    OperationStoreError, encode_record,
)
from beta_engine.infrastructure.db.sqlite_safety_backup import _fsync_directory, _publish_file
from beta_engine.infrastructure.db.sqlite_safety_backup_io import (
    PathIdentity, path_identity, require_identity, require_source, safe_path,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_records import SqliteSafetyBackupError

_FINAL_FILES = frozenset({REQUEST_FILENAME, OPERATION_FILENAME})
_STAGE_FILES = frozenset("." + name + ".part" for name in _FINAL_FILES)
_ALLOWED_ENTRIES = _FINAL_FILES | _STAGE_FILES | {PREPARATION_DIRECTORY}


def checked_directory(value: Path) -> PathIdentity:
    identity = path_identity(safe_path(value))
    if identity.kind != stat.S_IFDIR:
        raise OperationStoreError("unsafe_operation_path", "An operation path is not a directory")
    _require_server_owner(identity)
    require_identity(identity)
    return identity


def _require_server_owner(identity: PathIdentity) -> None:
    observed = identity.path.lstat()
    if os.name == "nt":
        return
    if observed.st_uid != os.geteuid() or stat.S_IMODE(observed.st_mode) & 0o022:
        raise OperationStoreError("unsafe_operation_path", "Operation directories must be owned and writable only by the server")


def create_root(value: Path) -> PathIdentity:
    path = safe_path(value)
    try:
        path.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError:
        return checked_directory(path)
    identity = checked_directory(path)
    _fsync_directory(path)
    _fsync_directory(path.parent)
    require_identity(identity)
    return identity


def create_operation(root: PathIdentity, operation_id: str) -> OwnedDirectory:
    require_identity(root)
    path = root.path / operation_id
    path.mkdir(mode=0o700, exist_ok=False)
    identity = checked_directory(path)
    require_identity(root)
    return OwnedDirectory(identity)


def require_operation_entries(directory: PathIdentity) -> set[str]:
    require_identity(directory)
    names = {path.name for path in directory.path.iterdir()}
    if names - _ALLOWED_ENTRIES:
        raise OperationStoreError("operation_store_changed", "The operation directory contains an unexpected entry")
    for name in names:
        identity = path_identity(safe_path(directory.path / name))
        expected = stat.S_IFDIR if name == PREPARATION_DIRECTORY else stat.S_IFREG
        if identity.kind != expected:
            raise OperationStoreError("unsafe_operation_path", "An operation entry has an unexpected file type")
    require_identity(directory)
    return names


def _same_inode(left: PathIdentity, right: PathIdentity) -> bool:
    return (left.device, left.inode, left.kind) == (right.device, right.inode, right.kind)


def _require_private_record(identity: PathIdentity) -> None:
    stage = identity.path.with_name("." + identity.path.name + ".part")
    expected_links = 1
    if os.path.lexists(stage):
        residue = require_source(stage, sealed=False)
        if not _same_inode(identity, residue):
            raise OperationStoreError("operation_record_invalid", "The publication residue is not the final record")
        expected_links = 2
    observed = identity.path.lstat()
    if observed.st_nlink != expected_links:
        raise OperationStoreError("unsafe_operation_path", "An operation record has an external hard link")


def read_record(directory: PathIdentity, name: str, budget):
    require_identity(directory)
    identity = require_source(directory.path / name, sealed=False)
    _require_private_record(identity)
    raw = read_bytes(identity, budget, maximum_bytes=MAX_RECORD_BYTES)
    try:
        value = decode(raw)
        if encode_record(value) != raw:
            raise OperationStoreError("operation_record_invalid", "Operation record is not in its original canonical form")
    except (ArchiveError, ValueError, TypeError, RecursionError) as exc:
        raise OperationStoreError("operation_record_invalid", "Operation record contains invalid JSON") from exc
    require_identity(directory)
    return value, identity


def _published_identity(owner: OwnedDirectory, stage: PathIdentity, name: str) -> bool:
    try:
        final = path_identity(owner.path / name)
    except FileNotFoundError:
        return False
    return _same_inode(stage, final)


def _publish(owner: OwnedDirectory, stage: PathIdentity, name: str) -> None:
    owner.publication_attempted = True
    try:
        _publish_file(stage.path, owner.path / name)
    except SqliteSafetyBackupError as exc:
        if exc.code == "destination_exists":
            owner.publication_attempted = _published_identity(owner, stage, name)
        raise


def _remove_stage(stage: PathIdentity) -> None:
    try:
        current = path_identity(stage.path)
    except FileNotFoundError:
        return
    if current != stage:
        raise OperationStoreError("operation_publication_uncertain", "Publication residue changed", published=True)
    stage.path.unlink()


def _finish(owner: OwnedDirectory, stage: PathIdentity, name: str) -> tuple[PathIdentity, bool]:
    if not _published_identity(owner, stage, name):
        raise OperationStoreError("operation_publication_uncertain", "The published record identity changed", published=True)
    require_identity(owner.identity)
    _remove_stage(stage)
    final = require_source(owner.path / name, sealed=False)
    synced = _fsync_directory(owner.path)
    parent_synced = _fsync_directory(owner.path.parent)
    require_operation_entries(owner.identity)
    require_identity(final)
    return final, synced and parent_synced


def publish_record(owner: OwnedDirectory, name: str, raw: bytes, budget) -> tuple[PathIdentity, bool]:
    if name not in _FINAL_FILES:
        raise OperationStoreError("operation_record_invalid", "Unknown operation publication file")
    if len(raw) > MAX_RECORD_BYTES:
        raise OperationStoreError("operation_record_invalid", "Operation record exceeds its read limit")
    try:
        require_operation_entries(owner.identity)
        stage = write_new(owner, "." + name + ".part", raw, budget)
        _fsync_directory(owner.path)
        budget.check()
        require_operation_entries(owner.identity)
        require_identity(stage)
        if read_bytes(stage, budget, maximum_bytes=MAX_RECORD_BYTES) != raw:
            raise OperationStoreError("operation_store_changed", "Staged operation bytes changed")
        _publish(owner, stage, name)
        return _finish(owner, stage, name)
    except BaseException as exc:
        if owner.publication_attempted:
            raise OperationStoreError(
                "operation_publication_uncertain",
                "The final record may exist; retain the operation and verify it before retrying",
                operation_id=owner.path.name, published=True,
            ) from exc
        raise
    finally:
        owner.cleanup()


def operation_failure(exc: BaseException, operation_id: str) -> BaseException:
    if isinstance(exc, OperationStoreError):
        return OperationStoreError(
            exc.code, exc.message, operation_id=operation_id, published=exc.published,
        )
    if isinstance(exc, (SqliteSafetyBackupError, RunRestorePreparationError)):
        return OperationStoreError(exc.code, exc.message, operation_id=operation_id, published=exc.published)
    if isinstance(exc, ArchiveError):
        return OperationStoreError("operation_record_invalid", "The bound preparation manifest is invalid", operation_id=operation_id)
    if isinstance(exc, OSError):
        code = "operation_conflict" if isinstance(exc, FileExistsError) else "operation_write_failed"
        return OperationStoreError(code, "The operation filesystem access failed", operation_id=operation_id)
    if isinstance(exc, Exception):
        return OperationStoreError("operation_failed", "The operation could not be completed", operation_id=operation_id)
    return exc
