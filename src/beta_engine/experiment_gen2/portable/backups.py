"""Verified pre-replace safety backups and idempotency receipt journal."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

from beta_engine.experiment_gen2.portable.fs_utils import (
    dumps_canonical,
    is_disk_full_error,
    require_disk_headroom,
    sha256_file,
    sync_path,
)
from beta_engine.experiment_gen2.portable.models import (
    MIN_FREE_DISK_FLOOR,
    PortableArchiveError,
    fail,
)

_RECEIPTS_APP_ID = 0x47524931  # GRI1
_RECEIPTS_SCHEMA_VERSION = 1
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
        try:
            with closing(sqlite3.connect(source_sqlite.as_uri() + "?mode=ro", uri=True)) as src, closing(
                sqlite3.connect(staged_db)
            ) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    fail("backup_failed", "Safety backup failed SQLite integrity_check")
        except PortableArchiveError:
            raise
        except BaseException as exc:
            if is_disk_full_error(exc):
                raise PortableArchiveError("storage_full", "Insufficient disk space for pre-replace safety backup") from exc
            raise PortableArchiveError("backup_failed", f"Pre-replace safety backup failed: {exc}") from exc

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


class ImportReceiptStore:
    """Private sibling SQLite receipt journal preserving catalogue.sqlite schema v2."""

    def __init__(self, root: Path):
        self._path = Path(root).absolute() / "import_receipts.sqlite"

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA synchronous = FULL")
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        ver = db.execute("PRAGMA user_version").fetchone()[0]
        if app_id == 0 and ver == 0:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(_RECEIPTS_TABLE)
                db.execute(f"PRAGMA application_id = {_RECEIPTS_APP_ID}")
                db.execute(f"PRAGMA user_version = {_RECEIPTS_SCHEMA_VERSION}")
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                db.close()
                raise
        elif app_id != _RECEIPTS_APP_ID or ver != _RECEIPTS_SCHEMA_VERSION:
            db.close()
            fail("storage_corrupt", "Managed import receipt journal has an unknown format")
        return db

    def lookup(
        self,
        *,
        command_id: str,
        archive_digest: str,
        preview_fingerprint: str,
        mode: str,
        target_display_name: str | None,
    ) -> dict[str, Any] | None:
        if not self._path.exists():
            return None
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT * FROM managed_import_receipt WHERE command_id = ?",
                (command_id,),
            ).fetchone()
        if row is None:
            return None
        name_matches = target_display_name is None or row["target_display_name"] == target_display_name
        if (row["archive_digest"], row["preview_fingerprint"], row["mode"]) != (
            archive_digest,
            preview_fingerprint,
            mode,
        ) or not name_matches:
            fail("command_id_conflict", "Import command_id was already used with different inputs")
        return json.loads(row["receipt_json"])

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
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    "INSERT INTO managed_import_receipt("
                    "command_id, archive_digest, preview_fingerprint, mode, target_display_name, receipt_json"
                    ") VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        command_id,
                        archive_digest,
                        preview_fingerprint,
                        mode,
                        target_display_name,
                        json.dumps(receipt, sort_keys=True, separators=(",", ":")),
                    ),
                )
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
