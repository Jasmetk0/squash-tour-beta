"""Verified pre-replace safety backups, restore helper, and SQLite receipt/tx database."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, NamedTuple
from uuid import uuid4

from beta_engine.experiment_gen2.portable.fs_utils import (
    dumps_canonical,
    is_disk_full_error,
    loads_strict,
    require_closed_sqlite,
    require_disk_headroom,
    sha256_file,
    storage_io_error_code,
    sync_path,
)
from beta_engine.experiment_gen2.portable.models import (
    HEX64_RE,
    MIN_FREE_DISK_FLOOR,
    PortableArchiveError,
    fail,
)

_RECEIPTS_APP_ID = 0x47524931  # GRI1
_RECEIPTS_SCHEMA_VERSION = 2
_BACKUP_ID = re.compile(r"pre-import-[0-9a-f]{16}")
_RECEIPTS_TABLE = """
CREATE TABLE IF NOT EXISTS managed_import_receipt (
    command_id TEXT PRIMARY KEY NOT NULL,
    archive_digest TEXT NOT NULL,
    preview_fingerprint TEXT NOT NULL,
    mode TEXT NOT NULL,
    target_display_name TEXT NOT NULL,
    receipt_json TEXT NOT NULL
)
""".strip()
_IMPORT_TX_TABLE = """
CREATE TABLE IF NOT EXISTS managed_import_tx (
    tx_id TEXT PRIMARY KEY NOT NULL,
    command_id TEXT UNIQUE NOT NULL,
    mode TEXT NOT NULL,
    state TEXT NOT NULL,
    archive_digest TEXT NOT NULL,
    preview_fingerprint TEXT NOT NULL,
    target_run_id TEXT NOT NULL,
    sporting_run_id TEXT NOT NULL,
    target_branch_id TEXT NOT NULL,
    target_display_name TEXT NOT NULL,
    package_key TEXT,
    staged_dir TEXT,
    staged_sha256 TEXT NOT NULL,
    registry_command_id TEXT,
    target_storage_id TEXT,
    previous_sha256 TEXT,
    previous_display_name TEXT,
    previous_package_key TEXT,
    safety_backup_json TEXT,
    planned_receipt_json TEXT NOT NULL,
    note TEXT,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
)
""".strip()


def _copy_and_verify_sqlite(source_sqlite: Path, dest_sqlite: Path, *, error_code: str) -> None:
    try:
        with closing(sqlite3.connect(source_sqlite.as_uri() + "?mode=ro", uri=True)) as src, closing(
            sqlite3.connect(dest_sqlite)
        ) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                fail(error_code, "SQLite backup failed PRAGMA integrity_check")
    except PortableArchiveError:
        raise
    except Exception as exc:
        if is_disk_full_error(exc):
            raise PortableArchiveError("storage_full", "Insufficient disk space for safety backup copy") from exc
        raise PortableArchiveError(error_code, f"Safety backup operation failed: {exc}") from exc


def create_verified_safety_backup(
    backup_root: Path,
    source_sqlite: Path,
    *,
    run_id: str,
    display_name: str,
    branch_heads: dict[str, list[str]],
    command_id: str,
) -> dict[str, Any]:
    """Create a durable, integrity-checked safety backup of an existing Run before replacement."""
    backup_root.mkdir(mode=0o700, exist_ok=True)
    backup_id = f"pre-import-{uuid4().hex[:16]}"
    target_dir = backup_root / backup_id
    source_size = source_sqlite.stat().st_size
    require_disk_headroom(backup_root, source_size + MIN_FREE_DISK_FLOOR)

    with TemporaryDirectory(prefix=".backup-", dir=backup_root) as temp:
        stage_dir = Path(temp)
        staged_db = stage_dir / "career.sqlite"
        _copy_and_verify_sqlite(source_sqlite, staged_db, error_code="backup_failed")

        size, db_sha = sha256_file(staged_db)
        manifest = {
            "schema_version": "gen2_safety_backup.v1",
            "backup_id": backup_id,
            "run_id": run_id,
            "display_name": display_name,
            "branch_heads": branch_heads,
            "command_id": command_id,
            "database_size_bytes": size,
            "database_sha256": db_sha,
        }
        manifest_path = stage_dir / "backup_manifest.json"
        manifest_path.write_bytes(dumps_canonical(manifest))
        sync_path(staged_db)
        sync_path(manifest_path)
        os.replace(stage_dir, target_dir)
        sync_path(target_dir, directory=True)
        sync_path(backup_root, directory=True)
    return manifest


def restore_verified_safety_backup(
    backup_root: Path,
    backup_manifest: dict[str, Any],
    target_sqlite: Path,
    *,
    before_replace: Callable[[], None] | None = None,
) -> None:
    """Verify a persisted safety backup by SHA-256 and integrity_check, then restore atomically."""
    backup_db, expected_sha = _checked_backup_source(backup_root, backup_manifest)
    target_dir = target_sqlite.parent
    target_dir.mkdir(mode=0o700, exist_ok=True)
    with TemporaryDirectory(prefix=".restore-", dir=target_dir) as temp:
        restored = Path(temp) / "career.sqlite"
        _copy_and_verify_sqlite(backup_db, restored, error_code="backup_restore_failed")
        _, copied_sha = sha256_file(restored)
        if copied_sha != expected_sha:
            fail("backup_restore_failed", "Restored safety backup copy failed SHA-256 verification")
        sync_path(restored)
        require_closed_sqlite(target_sqlite)
        sync_path(target_dir, directory=True)
        if before_replace is not None:
            before_replace()
        os.replace(restored, target_sqlite)
        sync_path(target_dir, directory=True)


def _backup_identity(manifest: dict[str, Any]) -> tuple[str, str]:
    backup_id, expected_sha = manifest.get("backup_id"), manifest.get("database_sha256")
    if not isinstance(backup_id, str) or _BACKUP_ID.fullmatch(backup_id) is None:
        fail("backup_corrupt", "Safety backup has an invalid storage identity")
    if not isinstance(expected_sha, str) or HEX64_RE.fullmatch(expected_sha) is None:
        fail("backup_corrupt", "Safety backup has an invalid database digest")
    return backup_id, expected_sha


def _checked_backup_source(backup_root: Path, manifest: dict[str, Any]) -> tuple[Path, str]:
    backup_id, expected_sha = _backup_identity(manifest)
    backup_db = backup_root.absolute() / backup_id / "career.sqlite"
    try:
        info = backup_db.lstat()
    except FileNotFoundError:
        fail("backup_unavailable", "Verified safety backup is unavailable for restore")
    direct_path = backup_db.resolve(strict=True) == backup_db
    unlinked_file = stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    if not direct_path or not unlinked_file:
        fail("backup_corrupt", "Safety backup must be an unlinked file in managed storage")
    if sha256_file(backup_db)[1] != expected_sha:
        fail("backup_corrupt", "Safety backup failed SHA-256 verification before restore")
    return backup_db, expected_sha


def journal_json(value: dict[str, Any]) -> str:
    """Preserve the journal's original sorted ASCII JSON encoding, including escaped display names."""
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise PortableArchiveError("storage_corrupt", "Import journal contains invalid values") from exc


def decode_receipt(raw: str) -> dict[str, Any]:
    if not isinstance(raw, str):
        fail("storage_corrupt", "Import receipt is not JSON text")
    try:
        receipt = loads_strict(raw)
    except PortableArchiveError as exc:
        raise PortableArchiveError("storage_corrupt", "Import receipt contains invalid JSON") from exc
    if not isinstance(receipt, dict) or not receipt:
        fail("storage_corrupt", "Import receipt must be a non-empty object")
    return receipt


def _read_receipt(row: sqlite3.Row) -> dict[str, Any]:
    receipt = decode_receipt(row["receipt_json"])
    # Receipts migrated from v1 have no transaction row. In v2 the two copies
    # are written from the same serialized payload in one transaction.
    if row["journal_state"] is not None:
        _require_committed_receipt(row, receipt)
    return receipt


def _require_committed_receipt(row: sqlite3.Row, receipt: dict[str, Any]) -> None:
    if row["journal_state"] != "committed" or row["planned_receipt_json"] != row["receipt_json"]:
        fail("storage_corrupt", "Import receipt disagrees with its transaction")
    if not row["same_request"]:
        fail("storage_corrupt", "Import receipt disagrees with its request")
    require_receipt_identity(row, receipt)


def require_receipt_identity(tx: sqlite3.Row | dict[str, Any], receipt: dict[str, Any]) -> None:
    if journal_json(receipt) != tx["planned_receipt_json"]:
        fail("storage_corrupt", "Import receipt encoding differs from the reserved transaction")
    fields = {
        "command_id": "command_id", "mode": "mode", "archive_digest": "archive_digest",
        "preview_fingerprint": "preview_fingerprint", "run_id": "target_run_id",
        "sporting_run_id": "sporting_run_id", "branch_id": "target_branch_id",
        "display_name": "target_display_name", "profile_key": "package_key",
    }
    if any(key not in receipt or receipt[key] != tx[column] for key, column in fields.items()):
        fail("storage_corrupt", "Import journal receipt differs from its reserved identities")
    if tx["mode"] == "replace_existing":
        _require_replacement_backup(tx, receipt.get("safety_backup"))
    elif tx["safety_backup_json"] is not None or receipt.get("safety_backup") is not None:
        fail("storage_corrupt", "A non-replacement import unexpectedly references a safety backup")


def _require_replacement_backup(tx: sqlite3.Row | dict[str, Any], backup: Any) -> None:
    if not isinstance(backup, dict):
        fail("backup_corrupt", "Replacement receipt has no safety backup")
    _backup_identity(backup)
    if backup.get("run_id") != tx["target_run_id"] or backup.get("command_id") != tx["command_id"]:
        fail("backup_corrupt", "Safety backup belongs to a different replacement")
    if journal_json(backup) != tx["safety_backup_json"]:
        fail("backup_corrupt", "Safety backup differs from the planned receipt")


class ReceiptValues(NamedTuple):
    command_id: str
    archive_digest: str
    preview_fingerprint: str
    mode: str
    target_display_name: str
    receipt_json: str


def insert_receipt(db: sqlite3.Connection, values: ReceiptValues) -> None:
    """Insert once under the caller's write lock. Never silently accept a different result."""
    existing = db.execute(
        "SELECT command_id, archive_digest, preview_fingerprint, mode, target_display_name, receipt_json "
        "FROM managed_import_receipt WHERE command_id = ?", (values.command_id,),
    ).fetchone()
    if existing is None:
        db.execute(
            "INSERT INTO managed_import_receipt("
            "command_id, archive_digest, preview_fingerprint, mode, target_display_name, receipt_json"
            ") VALUES (?, ?, ?, ?, ?, ?)", values,
        )
    elif tuple(existing) != values:
        fail("storage_corrupt", "An import receipt already exists with different contents")


class ImportReceiptStore:
    """Private sibling SQLite receipt & transaction journal preserving catalogue.sqlite schema v2."""

    def __init__(self, root: Path):
        self._path = Path(root).absolute() / "import_receipts.sqlite"

    @property
    def path(self) -> Path:
        return self._path

    def _open_connection(self) -> sqlite3.Connection:
        try:
            return sqlite3.connect(self._path, timeout=15, isolation_level=None)
        except sqlite3.Error as exc:
            raise PortableArchiveError(
                storage_io_error_code(exc) or "storage_corrupt",
                "Managed import transaction journal is unavailable or corrupt",
            ) from exc

    def connect(self) -> sqlite3.Connection:
        db = self._open_connection()
        db.row_factory = sqlite3.Row
        try:
            version = self._verified_schema_version(db)
            if version != _RECEIPTS_SCHEMA_VERSION:
                self._install_schema_v2(db)
            return db
        except sqlite3.Error as exc:
            db.close()
            raise PortableArchiveError(
                storage_io_error_code(exc) or "storage_corrupt",
                "Managed import transaction journal failed integrity verification",
            ) from exc
        except BaseException:
            db.close()
            raise

    def _verified_schema_version(self, db: sqlite3.Connection) -> int:
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA synchronous = FULL")
        # Keep integrity, application ID and version on the same SQLite snapshot.
        db.execute("BEGIN")
        if [tuple(r) for r in db.execute("PRAGMA quick_check").fetchall()] != [("ok",)]:
            fail("storage_corrupt", "Managed import transaction journal failed integrity verification")
        version = self._schema_version(db)
        db.execute("COMMIT")
        return version

    @contextmanager
    def read_connection(self) -> Iterator[sqlite3.Connection]:
        try:
            with closing(self.connect()) as db:
                yield db
        except sqlite3.Error as exc:
            raise PortableArchiveError(
                storage_io_error_code(exc) or "storage_corrupt", "Cannot read the managed import transaction journal"
            ) from exc

    @staticmethod
    def _schema_version(db: sqlite3.Connection) -> int:
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if (app_id, version) == (0, 0):
            if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is not None:
                fail("storage_corrupt", "Unidentified non-empty database is not an import journal")
            return 0
        if app_id != _RECEIPTS_APP_ID or version not in (1, _RECEIPTS_SCHEMA_VERSION):
            fail("storage_corrupt", "Managed import receipt journal has an unknown format")
        return version

    @classmethod
    def _install_schema_v2(cls, db: sqlite3.Connection) -> None:
        """Recheck the header after taking the write lock. Another opener may have migrated it."""
        db.execute("BEGIN IMMEDIATE")
        try:
            version = cls._schema_version(db)
            if version == _RECEIPTS_SCHEMA_VERSION:
                db.execute("COMMIT")
                return
            initialize = version == 0
            if initialize:
                db.execute(_RECEIPTS_TABLE)
            db.execute(_IMPORT_TX_TABLE)
            if initialize:
                db.execute(f"PRAGMA application_id = {_RECEIPTS_APP_ID}")
            db.execute(f"PRAGMA user_version = {_RECEIPTS_SCHEMA_VERSION}")
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise

    def lookup(
        self,
        *,
        command_id: str,
        archive_digest: str | Callable[[], str],
        preview_fingerprint: str,
        mode: str,
        target_display_name: str | None,
    ) -> dict[str, Any] | None:
        if not self._path.exists():
            return None
        with self.read_connection() as db:
            row = db.execute(
                "SELECT r.*, t.state AS journal_state, t.planned_receipt_json, "
                "t.target_run_id, t.sporting_run_id, t.target_branch_id, t.package_key, t.safety_backup_json, "
                "(t.archive_digest = r.archive_digest AND t.preview_fingerprint = r.preview_fingerprint "
                "AND t.mode = r.mode AND t.target_display_name = r.target_display_name) AS same_request "
                "FROM managed_import_receipt AS r LEFT JOIN managed_import_tx AS t USING (command_id) "
                "WHERE r.command_id = ?",
                (command_id,),
            ).fetchone()
        if row is None:
            return None
        actual_digest = archive_digest() if callable(archive_digest) else archive_digest
        name_matches = target_display_name is None or row["target_display_name"] == target_display_name
        if (row["archive_digest"], row["preview_fingerprint"], row["mode"]) != (
            actual_digest,
            preview_fingerprint,
            mode,
        ) or not name_matches:
            fail("command_id_conflict", "Import command_id was already used with different inputs")
        return _read_receipt(row)

    def record(
        self,
        *,
        command_id: str,
        archive_digest: str,
        preview_fingerprint: str,
        mode: str,
        target_display_name: str,
        receipt: dict[str, Any],
    ) -> None:
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                receipt_json = journal_json(receipt)
                values = ReceiptValues(
                    command_id, archive_digest, preview_fingerprint, mode, target_display_name, receipt_json,
                )
                insert_receipt(db, values)
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
