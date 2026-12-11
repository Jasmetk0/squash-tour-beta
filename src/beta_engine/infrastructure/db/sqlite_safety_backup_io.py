"""Physical SQLite/file operations for the internal safety snapshot boundary."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sqlite3
import stat
import time
from dataclasses import dataclass
from pathlib import Path

from beta_engine.infrastructure.db.sqlite_safety_backup_records import (
    BackupBudget,
    SqliteFacts,
    SqliteSafetyBackupError,
    SqliteSnapshotDescriptor,
)

SQLITE_SIDECARS = ("-wal", "-shm", "-journal")
_CHUNK_BYTES = 1024 * 1024
_RETRY_SLEEP = 0.01


@dataclass(frozen=True)
class PathIdentity:
    path: Path
    device: int
    inode: int
    kind: int

    def unchanged(self) -> bool:
        try:
            current = self.path.lstat()
        except FileNotFoundError:
            return False
        return (current.st_dev, current.st_ino, stat.S_IFMT(current.st_mode)) == (
            self.device, self.inode, self.kind,
        )


def path_identity(path: Path) -> PathIdentity:
    observed = path.lstat()
    return PathIdentity(path, observed.st_dev, observed.st_ino, stat.S_IFMT(observed.st_mode))


def safe_path(value: Path) -> Path:
    path = Path(os.path.abspath(os.fspath(value)))
    for candidate in (path, *path.parents):
        if candidate.is_symlink():
            raise SqliteSafetyBackupError("unsafe_path", "Symlink paths are not supported for safety snapshots.")
    return path


def require_source(value: Path, *, sealed: bool) -> PathIdentity:
    path = safe_path(value)
    try:
        identity = path_identity(path)
    except FileNotFoundError as exc:
        raise SqliteSafetyBackupError("source_missing", "The source SQLite file does not exist.") from exc
    if identity.kind != stat.S_IFREG:
        raise SqliteSafetyBackupError("unsafe_path", "The source must be a regular SQLite file.")
    if sealed:
        require_no_sidecars(path)
    return identity


def require_no_sidecars(path: Path) -> None:
    for suffix in SQLITE_SIDECARS:
        if os.path.lexists(str(path) + suffix):
            raise SqliteSafetyBackupError(
                "source_sidecars", "A standalone snapshot must not have a WAL, SHM, or rollback journal.",
            )


def require_identity(identity: PathIdentity) -> None:
    if not identity.unchanged():
        raise SqliteSafetyBackupError("source_changed", "A file or directory was replaced during the operation.")


def _connect_readonly(source: PathIdentity, budget: BackupBudget, *, sealed: bool):
    suffix = "?mode=ro&immutable=1" if sealed else "?mode=ro"
    connection = sqlite3.connect(
        source.path.as_uri() + suffix, uri=True, timeout=0.0, isolation_level=None,
    )
    try:
        connection.set_progress_handler(budget.sqlite_progress, 1000)
        _query(connection, "PRAGMA query_only=ON", budget)
        require_identity(source)
    except BaseException:
        connection.close()
        raise
    return connection


def _busy(exc: sqlite3.Error) -> bool:
    code = getattr(exc, "sqlite_errorcode", None)
    if type(code) is not int:
        return False
    return (code & 0xFF) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


def _query(connection, sql: str, budget: BackupBudget) -> list:
    while True:
        budget.check()
        try:
            rows = connection.execute(sql).fetchall()
        except sqlite3.Error as exc:
            budget.check()
            if not _busy(exc):
                raise
            time.sleep(_RETRY_SLEEP)
            continue
        budget.check()
        return rows


def snapshot_database(source: PathIdentity, target: PathIdentity, budget: BackupBudget) -> None:
    """Pin one read transaction before bounded backup steps, including live WAL."""
    require_identity(target)
    with contextlib.closing(_connect_readonly(source, budget, sealed=False)) as origin:
        _query(origin, "BEGIN", budget)
        _query(origin, "SELECT rootpage FROM sqlite_master LIMIT 1", budget)
        require_identity(source)
        with contextlib.closing(sqlite3.connect(
            target.path.as_uri() + "?mode=rw", uri=True, timeout=0.0, isolation_level=None,
        )) as destination:
            require_identity(target)
            destination.set_progress_handler(budget.sqlite_progress, 1000)
            _query(destination, "PRAGMA synchronous=FULL", budget)
            origin.backup(
                destination, pages=256, progress=budget.backup_progress, sleep=_RETRY_SLEEP,
            )
            budget.check()
            if _query(destination, "PRAGMA journal_mode=DELETE", budget) != [("delete",)]:
                raise SqliteSafetyBackupError("integrity_failed", "The snapshot could not become a standalone file.")
    require_identity(source)
    require_identity(target)
    require_no_sidecars(target.path)


def _open_file(identity: PathIdentity, *, writable: bool = False):
    flags = os.O_RDWR if writable else os.O_RDONLY
    descriptor = os.open(identity.path, flags | getattr(os, "O_NOFOLLOW", 0))
    try:
        observed = os.fstat(descriptor)
        if (observed.st_dev, observed.st_ino) != (identity.device, identity.inode):
            raise SqliteSafetyBackupError("source_changed", "The opened file differs from the checked file.")
        handle = os.fdopen(descriptor, "r+b" if writable else "rb")
    except BaseException:
        os.close(descriptor)
        raise
    return handle


def copy_snapshot_bytes(source: PathIdentity, target: PathIdentity, budget: BackupBudget) -> None:
    """Copy the exact sealed bytes; never run SQLite backup over a sealed input."""
    require_no_sidecars(source.path)
    with _open_file(source) as origin, _open_file(target, writable=True) as destination:
        while True:
            budget.check()
            chunk = origin.read(_CHUNK_BYTES)
            if not chunk:
                break
            destination.write(chunk)
        destination.truncate()
        destination.flush()
    require_identity(source)
    require_identity(target)
    require_no_sidecars(source.path)


def digest_file(identity: PathIdentity, budget: BackupBudget) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with _open_file(identity) as handle:
        before = os.fstat(handle.fileno())
        while True:
            budget.check()
            chunk = handle.read(_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
        after = os.fstat(handle.fileno())
    require_identity(identity)
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise SqliteSafetyBackupError("source_changed", "The checked file changed while being hashed.")
    return size, digest.hexdigest()


def _check_integrity(connection, budget: BackupBudget) -> None:
    if _query(connection, "PRAGMA integrity_check", budget) != [("ok",)]:
        raise SqliteSafetyBackupError("integrity_failed", "SQLite integrity_check rejected the snapshot.")
    # Stop at the first violation instead of materializing an arbitrarily large
    # corrupt foreign-key inventory.
    if _query(connection, "SELECT * FROM pragma_foreign_key_check LIMIT 1", budget):
        raise SqliteSafetyBackupError("integrity_failed", "SQLite foreign_key_check rejected the snapshot.")


def _table_counts(connection, budget: BackupBudget) -> tuple[tuple[str, int], ...]:
    tables = _query(
        connection, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name", budget,
    )
    counts = []
    for (name,) in tables:
        escaped = name.replace('"', '""')
        row = _query(connection, f'SELECT count(*) FROM "{escaped}"', budget)[0]
        counts.append((name, row[0]))
    return tuple(counts)


def _facts(connection, budget: BackupBudget) -> SqliteFacts:
    schema = _query(
        connection,
        "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name",
        budget,
    )
    encoded = json.dumps(schema, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return SqliteFacts(
        schema_sha256=hashlib.sha256(encoded).hexdigest(),
        page_size=_query(connection, "PRAGMA page_size", budget)[0][0],
        page_count=_query(connection, "PRAGMA page_count", budget)[0][0],
        user_version=_query(connection, "PRAGMA user_version", budget)[0][0],
        application_id=_query(connection, "PRAGMA application_id", budget)[0][0],
        table_row_counts=_table_counts(connection, budget),
    )


def inspect_snapshot(
    identity: PathIdentity, budget: BackupBudget, *, expected: SqliteSnapshotDescriptor | None,
) -> tuple[int, str, SqliteFacts]:
    """Raw SQLite verification only: no engine, migrations, bootstrap, or clock."""
    require_no_sidecars(identity.path)
    size, digest = digest_file(identity, budget)
    if expected is not None:
        if (size, digest) != (expected.size_bytes, expected.sha256):
            raise SqliteSafetyBackupError("snapshot_mismatch", "The snapshot bytes differ from the descriptor.")
    before = identity.path.stat()
    with contextlib.closing(_connect_readonly(identity, budget, sealed=True)) as connection:
        _check_integrity(connection, budget)
        facts = _facts(connection, budget)
    after = identity.path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_size, after.st_mtime_ns, after.st_ctime_ns,
    ):
        raise SqliteSafetyBackupError("source_changed", "The snapshot changed during physical verification.")
    require_identity(identity)
    require_no_sidecars(identity.path)
    if expected is not None and facts != expected.facts:
        raise SqliteSafetyBackupError("snapshot_mismatch", "The SQLite facts differ from the descriptor.")
    return size, digest, facts
