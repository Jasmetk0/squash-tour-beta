"""Versioned import transaction journal (gen2_portable_import_tx.v1) and idempotent startup crash recovery."""

from __future__ import annotations

import shutil
import sqlite3
import stat
from collections.abc import Callable
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from beta_engine.experiment_gen2.managed_registry import ManagedRegistry, ManagedRegistryError
from beta_engine.experiment_gen2.portable.backups import (
    ImportReceiptStore,
    ReceiptValues,
    decode_receipt,
    insert_receipt,
    journal_json,
    require_receipt_identity,
    restore_verified_safety_backup,
)
from beta_engine.experiment_gen2.portable.fs_utils import require_closed_sqlite, sha256_file, storage_io_error_code
from beta_engine.experiment_gen2.portable.models import PortableArchiveError, fail

IMPORT_TX_SCHEMA = "gen2_portable_import_tx.v1"

_EPHEMERAL_ROOT_PREFIXES = (
    ".gen2-imp-confirm-",
    ".gen2-http-imp-",
    ".gen2-http-exp-",
    ".gen2-job-up-",
)
_EPHEMERAL_BACKUP_PREFIX = ".backup-"


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _target_sha256(path: Path) -> str | None:
    require_closed_sqlite(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise PortableArchiveError("storage_corrupt", "Recovery target is not a regular career file")
    return sha256_file(path)[1]


def _cleanup_ephemeral_path(path_text: str | None, *, root: Path) -> bool:
    """Only import-confirm staging belongs to the journal. Job cleanup needs the live job set."""
    if not isinstance(path_text, str) or not path_text:
        return False
    try:
        target = Path(path_text)
        prefix = ".gen2-imp-confirm-"
        if target.parent != root.resolve() or not target.name.startswith(prefix) or target.name == prefix:
            return False
        return _is_direct_directory(target) and _remove_temp_directory(target)
    except (OSError, ValueError, RuntimeError):
        # An invalid path or a failed cleanup cannot undo a published receipt.
        return False


class ImportTransactionJournal:
    """Durable WAL-style journal for managed archive imports stored in import_receipts.sqlite (v2)."""

    def __init__(self, receipts: ImportReceiptStore):
        self._receipts = receipts

    def begin_commit(
        self,
        *,
        command_id: str,
        mode: str,
        archive_digest: str,
        preview_fingerprint: str,
        target_run_id: str,
        sporting_run_id: str,
        target_branch_id: str,
        target_display_name: str,
        package_key: str | None,
        staged_dir: Path | None,
        staged_sha256: str,
        registry_command_id: str | None,
        target_storage_id: str,
        planned_receipt: dict[str, Any],
        previous_sha256: str | None = None,
        previous_display_name: str | None = None,
        previous_package_key: str | None = None,
        safety_backup: dict[str, Any] | None = None,
    ) -> str:
        tx_id = f"imptx-{uuid4().hex[:20]}"
        now = _utc_now()
        with closing(self._receipts.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    "INSERT INTO managed_import_tx("
                    "tx_id, command_id, mode, state, archive_digest, preview_fingerprint, "
                    "target_run_id, sporting_run_id, target_branch_id, target_display_name, package_key, "
                    "staged_dir, staged_sha256, registry_command_id, target_storage_id, "
                    "previous_sha256, previous_display_name, previous_package_key, "
                    "safety_backup_json, planned_receipt_json, note, created_at_utc, updated_at_utc"
                    ") VALUES (?, ?, ?, 'committing', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)",
                    (
                        tx_id,
                        command_id,
                        mode,
                        archive_digest,
                        preview_fingerprint,
                        target_run_id,
                        sporting_run_id,
                        target_branch_id,
                        target_display_name,
                        package_key,
                        str(staged_dir) if staged_dir is not None else None,
                        staged_sha256,
                        registry_command_id,
                        target_storage_id,
                        previous_sha256,
                        previous_display_name,
                        previous_package_key,
                        journal_json(safety_backup) if safety_backup else None,
                        journal_json(planned_receipt),
                        now,
                        now,
                    ),
                )
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return tx_id

    def finalize_committed(
        self,
        *,
        command_id: str,
        archive_digest: str,
        preview_fingerprint: str,
        mode: str,
        target_display_name: str,
        receipt: dict[str, Any],
        note: str | None = None,
    ) -> None:
        """Atomically persist the idempotent import receipt AND mark the journal tx committed."""
        now = _utc_now()
        backup = receipt.get("safety_backup")
        backup_json = journal_json(backup) if backup else None
        values = ReceiptValues(
            command_id, archive_digest, preview_fingerprint, mode, target_display_name,
            journal_json(receipt),
        )
        with closing(self._receipts.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                changed = db.execute(
                    "UPDATE managed_import_tx SET state = 'committed', note = ?, updated_at_utc = ? "
                    "WHERE command_id = ? AND archive_digest = ? AND preview_fingerprint = ? AND mode = ? "
                    "AND target_display_name = ? AND planned_receipt_json = ? "
                    "AND target_run_id = ? AND sporting_run_id = ? AND target_branch_id = ? AND package_key IS ? "
                    "AND safety_backup_json IS ? AND state IN ('staged', 'committing', 'committed')",
                    (note, now, *values, receipt.get("run_id"), receipt.get("sporting_run_id"),
                     receipt.get("branch_id"), receipt.get("profile_key"), backup_json),
                )
                if changed.rowcount != 1:
                    fail("storage_corrupt", "Import result does not match the reserved transaction")
                insert_receipt(db, values)
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def mark_terminal(self, command_id: str, state: str, *, note: str | None = None) -> None:
        now = _utc_now()
        with closing(self._receipts.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    "UPDATE managed_import_tx SET state = ?, note = ?, updated_at_utc = ? WHERE command_id = ?",
                    (state, note, now, command_id),
                )
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def recovery_rows(self, command_id: str | None) -> list[dict[str, Any]]:
        """Read both sides of publication in one snapshot under the portable storage lock."""
        if not self._receipts.path.exists():
            return []
        query = (
            "SELECT tx.*, r.command_id IS NOT NULL AS has_receipt FROM managed_import_tx AS tx "
            "LEFT JOIN managed_import_receipt AS r ON tx.command_id = r.command_id "
            "WHERE tx.state IN ('staged', 'committing', 'needs_attention') "
        )
        params = ()
        if command_id is not None:
            query += "AND tx.command_id = ? "
            params = (command_id,)
        with self._receipts.read_connection() as db:
            rows = db.execute(query + "ORDER BY tx.created_at_utc, tx.tx_id", params).fetchall()
        return [dict(row) for row in rows]

    def list_pending(self) -> list[dict[str, Any]]:
        pending = []
        for tx in self.recovery_rows(None):
            if tx["state"] in ("staged", "committing"):
                del tx["has_receipt"]
                pending.append(tx)
        return pending

    def get_by_command(self, command_id: str) -> dict[str, Any] | None:
        if not self._receipts.path.exists():
            return None
        with self._receipts.read_connection() as db:
            row = db.execute(
                "SELECT * FROM managed_import_tx WHERE command_id = ?",
                (command_id,),
            ).fetchone()
        return dict(row) if row is not None else None


    def recover_unfinished_creations(self, registry: ManagedRegistry) -> None:
        """Keep import-owned reservations under journal recovery, including those needing attention."""
        if not self._receipts.path.exists():
            registry.recover()
            return
        with self._receipts.read_connection() as db:
            reservations = db.execute(
                "SELECT registry_command_id, target_storage_id FROM managed_import_tx "
                "WHERE mode != 'replace_existing'"
            ).fetchall()
        registry.recover(
            reserved_commands=frozenset(command for command, _ in reservations if command is not None),
            reserved_slots=frozenset(slot for _, slot in reservations if slot is not None),
        )


def _planned_receipt(tx: dict[str, Any]) -> dict[str, Any]:
    receipt = decode_receipt(tx["planned_receipt_json"])
    require_receipt_identity(tx, receipt)
    return receipt


def _reconcile_new_committed(
    tx: dict[str, Any],
    dest: Path,
    planned: dict[str, Any],
    *,
    root: Path,
    registry: Any,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
) -> None:
    registry.publish_reserved_import(
        command_id=tx["registry_command_id"],
        staged_path=dest,
        expected_run_id=tx["target_run_id"],
        expected_storage_id=tx["target_storage_id"],
    )
    journal.finalize_committed(
        command_id=tx["command_id"],
        archive_digest=tx["archive_digest"],
        preview_fingerprint=tx["preview_fingerprint"],
        mode=tx["mode"],
        target_display_name=tx["target_display_name"],
        receipt=planned,
        note="reconciled_forward_on_startup",
    )
    _cleanup_ephemeral_path(tx["staged_dir"], root=root)
    report["reconciled_commits"].append(tx["command_id"])


def _rollback_unpublished_tx(
    tx: dict[str, Any],
    *,
    root: Path,
    registry: Any,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
) -> None:
    # The catalogue may already have published this Run even if its file is
    # now missing. A failed cancellation cannot establish a rollback.
    registry.cancel(tx["registry_command_id"])
    _cleanup_ephemeral_path(tx["staged_dir"], root=root)
    journal.mark_terminal(tx["command_id"], "rolled_back", note="rolled_back_unpublished_tx_on_startup")
    report["rolled_back"].append(tx["command_id"])


def _reconcile_new_or_copy_tx(
    tx: dict[str, Any],
    *,
    root: Path,
    registry: Any,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
    recovery_fault_hook: Callable[[str], None] | None = None,
) -> None:
    dest = registry.reserved_import_recovery_path(tx["registry_command_id"], tx["target_storage_id"])
    disk_sha = _target_sha256(dest)
    if disk_sha == tx["staged_sha256"]:
        planned = _planned_receipt(tx)
        if recovery_fault_hook is not None:
            recovery_fault_hook("before_publish_recovered_import")
        _reconcile_new_committed(tx, dest, planned, root=root, registry=registry, journal=journal, report=report)
        return
    if disk_sha is None:
        _rollback_unpublished_tx(tx, root=root, registry=registry, journal=journal, report=report)
        return
    journal.mark_terminal(tx["command_id"], "needs_attention", note="unexpected_disk_digest_preserved")
    report["needs_attention"].append({"command_id": tx["command_id"], "reason": "unexpected_disk_digest"})


def _restore_interrupted_replace(root: Path, backup: dict[str, Any], dest: Path, disk_sha: str | None) -> None:
    # A Save can follow a successful swap whose receipt failed. A different
    # digest alone cannot prove a torn write. Even one SQLite page (512 bytes
    # minimum) may contain data that is newer than the safety backup.
    if disk_sha is not None and dest.lstat().st_size >= 512:
        fail("storage_corrupt", "Unexpected replacement database preserved for review")

    def require_unchanged_target() -> None:
        # A missing or truncated target may have been replaced while copying.
        if _target_sha256(dest) != disk_sha:
            fail("storage_corrupt", "Replacement target changed during backup recovery")

    restore_verified_safety_backup(root / "backups", backup, dest, before_replace=require_unchanged_target)


def _reconcile_replace_tx(
    tx: dict[str, Any],
    *,
    root: Path,
    registry: Any,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
    recovery_fault_hook: Any = None,
) -> None:
    dest = registry.replacement_recovery_path(tx["target_run_id"], tx["target_storage_id"])
    disk_sha = _target_sha256(dest)
    if disk_sha == tx["staged_sha256"]:
        planned = _planned_receipt(tx)
        # Replacement file is durably on disk: ensure catalogue metadata matches and record receipt.
        registry.reconcile_replaced_metadata(
            run_id=tx["target_run_id"],
            name=tx["target_display_name"],
            package_key=tx["package_key"],
            expected_path=dest,
        )
        journal.finalize_committed(
            command_id=tx["command_id"],
            archive_digest=tx["archive_digest"],
            preview_fingerprint=tx["preview_fingerprint"],
            mode=tx["mode"],
            target_display_name=tx["target_display_name"],
            receipt=planned,
            note="reconciled_replace_forward_on_startup",
        )
        _cleanup_ephemeral_path(tx["staged_dir"], root=root)
        report["reconciled_commits"].append(tx["command_id"])
        return

    if disk_sha is not None and disk_sha == tx["previous_sha256"]:
        # Swap never occurred: ensure catalogue still points to original metadata & preserve backup.
        registry.reconcile_replaced_metadata(
            run_id=tx["target_run_id"],
            name=tx["previous_display_name"] or tx["target_display_name"],
            package_key=tx["previous_package_key"],
            expected_path=dest,
        )
        _cleanup_ephemeral_path(tx["staged_dir"], root=root)
        journal.mark_terminal(tx["command_id"], "rolled_back", note="replace_did_not_swap_original_intact")
        report["rolled_back"].append(tx["command_id"])
        return

    if tx["safety_backup_json"] is not None:
        # A previous recovery can have finished the file swap but not the catalogue.
        # Validate both recorded copies even when the file already has the backup digest.
        backup = _planned_receipt(tx)["safety_backup"]
        if disk_sha != backup["database_sha256"]:
            _restore_interrupted_replace(root, backup, dest, disk_sha)
        if recovery_fault_hook is not None:
            recovery_fault_hook("after_backup_restore_before_catalogue_restore")
        registry.reconcile_replaced_metadata(
            run_id=tx["target_run_id"],
            name=tx["previous_display_name"] or tx["target_display_name"],
            package_key=tx["previous_package_key"],
            expected_path=dest,
        )
        _cleanup_ephemeral_path(tx["staged_dir"], root=root)
        journal.mark_terminal(tx["command_id"], "recovered_from_backup", note="restored_verified_safety_backup")
        report["restored_from_backup"].append(tx["command_id"])
        return

    journal.mark_terminal(tx["command_id"], "needs_attention", note="replace_target_inconsistent_no_backup")
    report["needs_attention"].append({"command_id": tx["command_id"], "reason": "replace_target_inconsistent"})


def _is_direct_directory(path: Path) -> bool:
    return path.is_dir() and not path.is_symlink() and path.resolve() == path.absolute()


def _remove_temp_directory(entry: Path) -> bool:
    """Keep cleanup best-effort without reporting failed removals as successes."""
    shutil.rmtree(entry, ignore_errors=True)
    try:
        entry.lstat()
    except FileNotFoundError:
        return True
    except OSError:
        # An inaccessible path is not evidence that removal succeeded.
        return False
    return False


def _remove_matching_subdirs(
    parent: Path,
    *,
    prefixes: tuple[str, ...] | None = None,
    skip_resolved: frozenset[Path] = frozenset(),
    label_prefix: str = "",
) -> list[str]:
    if not _is_direct_directory(parent):
        return []
    removed: list[str] = []
    for entry in sorted(parent.iterdir(), key=lambda p: p.name):
        if not _is_direct_directory(entry):
            continue
        if prefixes is not None and not entry.name.startswith(prefixes):
            continue
        if skip_resolved and entry.resolve(strict=False) in skip_resolved:
            continue
        if _remove_temp_directory(entry):
            removed.append(f"{label_prefix}{entry.name}")
    return removed


def _cleanup_stale_ephemeral_dirs(root: Path, *, active_job_dirs: frozenset[Path]) -> list[str]:
    resolved_active = frozenset(p.resolve(strict=False) for p in active_job_dirs)
    cleaned: list[str] = []
    cleaned.extend(_remove_matching_subdirs(root, prefixes=_EPHEMERAL_ROOT_PREFIXES))
    cleaned.extend(
        _remove_matching_subdirs(root / "backups", prefixes=(_EPHEMERAL_BACKUP_PREFIX,), label_prefix="backups/")
    )
    cleaned.extend(
        _remove_matching_subdirs(root / ".archive-jobs", skip_resolved=resolved_active, label_prefix=".archive-jobs/")
    )
    return cleaned


def _reconcile_one_tx(
    tx: dict[str, Any],
    *,
    root: Path,
    registry: Any,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
    recovery_fault_hook: Any = None,
) -> None:
    if tx["has_receipt"]:
        fail("storage_corrupt", "Pending import unexpectedly has a published receipt")
    if tx["mode"] == "replace_existing":
        _reconcile_replace_tx(
            tx,
            root=root,
            registry=registry,
            journal=journal,
            report=report,
            recovery_fault_hook=recovery_fault_hook,
        )
    elif tx["mode"] in ("new", "independent_copy"):
        _reconcile_new_or_copy_tx(
            tx, root=root, registry=registry, journal=journal, report=report,
            recovery_fault_hook=recovery_fault_hook,
        )
    else:
        fail("storage_corrupt", "Import journal contains an invalid operation mode")
    if recovery_fault_hook is not None:
        recovery_fault_hook("after_reconcile_tx")


def _recovery_storage_code(exc: Exception) -> str | None:
    underlying = exc
    if isinstance(exc, (ManagedRegistryError, PortableArchiveError)) and exc.__cause__ is not None:
        underlying = exc.__cause__
    code = storage_io_error_code(underlying)
    if code != "storage_full" and isinstance(exc, PortableArchiveError) and exc.code in {
        "storage_full", "storage_unavailable",
    }:
        return exc.code
    return code


def _record_recovery_error(tx, exc, journal, report):
    code = _recovery_storage_code(exc)
    if code is None:
        if isinstance(exc, sqlite3.Error):
            raise exc
        try:
            journal.mark_terminal(tx["command_id"], "needs_attention", note=str(exc))
        except (PortableArchiveError, sqlite3.Error, OSError) as mark_error:
            code = _recovery_storage_code(mark_error)
            if code is None:
                raise
    attention = {"command_id": tx["command_id"], "reason": str(exc)}
    if code is not None:
        attention["code"] = code
    report["needs_attention"].append(attention)


def _recover_pending_transactions(
    root: Path,
    registry: ManagedRegistry,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
    *,
    command_id: str | None,
    fault_hook: Callable[[str], None] | None,
) -> bool:
    try:
        candidates = journal.recovery_rows(command_id)
    except (PortableArchiveError, sqlite3.Error, OSError) as exc:
        code = _recovery_storage_code(exc) or getattr(exc, "code", "storage_corrupt")
        report["needs_attention"].append({"code": code, "reason": "transaction_journal_corrupt_or_unavailable"})
        return False

    for tx in candidates:
        if tx["state"] == "needs_attention":
            report["needs_attention"].append({
                "command_id": tx["command_id"], "reason": tx["note"] or "unresolved_import",
            })
            continue
        try:
            if fault_hook is not None:
                fault_hook("before_reconcile_tx")
            _reconcile_one_tx(
                tx, root=root, registry=registry, journal=journal, report=report, recovery_fault_hook=fault_hook,
            )
        except (ManagedRegistryError, PortableArchiveError, OSError, ValueError, sqlite3.Error) as exc:
            if isinstance(exc, PortableArchiveError) and exc.code == "operation_cancelled":
                raise
            _record_recovery_error(tx, exc, journal, report)
    return True


def _finish_startup_recovery(
    root: Path,
    registry: ManagedRegistry,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
    *,
    active_job_dirs: frozenset[Path],
    recover_creations: bool,
) -> None:
    report["cleaned_temp_dirs"] = _cleanup_stale_ephemeral_dirs(root, active_job_dirs=active_job_dirs)
    if recover_creations:
        try:
            journal.recover_unfinished_creations(registry)
        except (PortableArchiveError, sqlite3.Error, OSError) as exc:
            code = _recovery_storage_code(exc) or getattr(exc, "code", "storage_corrupt")
            report["needs_attention"].append({"code": code, "reason": "creation_recovery_journal_unavailable"})


def recover_portable_storage(
    root: Path,
    registry: ManagedRegistry,
    journal: ImportTransactionJournal,
    *,
    active_job_dirs: frozenset[Path] = frozenset(),
    recovery_fault_hook: Callable[[str], None] | None = None,
    retry_command_id: str | None = None,
    recover_creations: bool = False,
) -> dict[str, Any]:
    """Idempotent, cross-process-locked startup crash recovery for portable imports & staging dirs.

    Never deletes real careers (`runs/*/career.sqlite`) or verified backups (`backups/pre-import-*`).
    If the transaction journal itself is corrupted, reports `journal_corrupt` in `needs_attention`
    without deleting any user career or backup.
    """
    from beta_engine.experiment_gen2.portable.process_lock import portable_storage_lock

    resolved_root = Path(root).absolute()
    report: dict[str, Any] = {
        "schema_version": "gen2_portable_recovery_report.v1",
        "reconciled_commits": [],
        "rolled_back": [],
        "restored_from_backup": [],
        "cleaned_temp_dirs": [],
        "needs_attention": [],
        "storage_audit": {"missing_databases": [], "untracked_run_dirs": []},
    }
    with portable_storage_lock(resolved_root):
        readable = _recover_pending_transactions(
            resolved_root, registry, journal, report, command_id=retry_command_id, fault_hook=recovery_fault_hook,
        )
        if readable and retry_command_id is None:
            _finish_startup_recovery(
                resolved_root, registry, journal, report, active_job_dirs=active_job_dirs,
                recover_creations=recover_creations,
            )
        if not readable or retry_command_id is None:
            report["storage_audit"] = registry.audit_storage_consistency()
    return report
