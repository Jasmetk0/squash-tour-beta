"""Versioned import transaction journal (gen2_portable_import_tx.v1) and idempotent startup crash recovery."""

from __future__ import annotations

import json
import shutil
import stat
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from beta_engine.experiment_gen2.managed_registry import ManagedRegistryError
from beta_engine.experiment_gen2.portable.backups import (
    ImportReceiptStore,
    restore_verified_safety_backup,
)
from beta_engine.experiment_gen2.portable.fs_utils import is_disk_full_error, require_closed_sqlite, sha256_file
from beta_engine.experiment_gen2.portable.models import PortableArchiveError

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
    if not stat.S_ISREG(info.st_mode):
        raise PortableArchiveError("storage_corrupt", "Recovery target is not a regular career file")
    return sha256_file(path)[1]


def _cleanup_ephemeral_path(path_text: str | None, *, root: Path) -> bool:
    """Remove only an explicitly ephemeral staging directory under root; never touch runs/ or backups/pre-import-*."""
    if not path_text:
        return False
    target = Path(path_text).resolve(strict=False)
    resolved_root = root.resolve(strict=False)
    try:
        rel = target.relative_to(resolved_root)
    except ValueError:
        return False
    if not rel.parts or rel.parts[0] == "runs":
        return False
    if not any(rel.parts[0].startswith(p) for p in (*_EPHEMERAL_ROOT_PREFIXES, ".archive-jobs")):
        return False
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
        return True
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
                        json.dumps(safety_backup, sort_keys=True, separators=(",", ":")) if safety_backup else None,
                        json.dumps(planned_receipt, sort_keys=True, separators=(",", ":")),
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
        receipt_json = json.dumps(receipt, sort_keys=True, separators=(",", ":"))
        with closing(self._receipts.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    "INSERT OR IGNORE INTO managed_import_receipt("
                    "command_id, archive_digest, preview_fingerprint, mode, target_display_name, receipt_json"
                    ") VALUES (?, ?, ?, ?, ?, ?)",
                    (command_id, archive_digest, preview_fingerprint, mode, target_display_name, receipt_json),
                )
                db.execute(
                    "UPDATE managed_import_tx SET state = 'committed', planned_receipt_json = ?, "
                    "note = ?, updated_at_utc = ? WHERE command_id = ?",
                    (receipt_json, note, now, command_id),
                )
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

    def list_pending(self) -> list[dict[str, Any]]:
        if not self._receipts.path.exists():
            return []
        with closing(self._receipts.connect()) as db:
            rows = db.execute(
                "SELECT * FROM managed_import_tx WHERE state IN ('staged', 'committing') ORDER BY created_at_utc, tx_id"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_by_command(self, command_id: str) -> dict[str, Any] | None:
        if not self._receipts.path.exists():
            return None
        with closing(self._receipts.connect()) as db:
            row = db.execute(
                "SELECT * FROM managed_import_tx WHERE command_id = ?",
                (command_id,),
            ).fetchone()
        return dict(row) if row is not None else None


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
    if tx["registry_command_id"]:
        try:
            registry.cancel(tx["registry_command_id"])
        except ManagedRegistryError:
            pass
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
) -> None:
    dest = root / "runs" / tx["target_storage_id"] / "career.sqlite"
    disk_sha = _target_sha256(dest)
    if disk_sha == tx["staged_sha256"]:
        planned = json.loads(tx["planned_receipt_json"])
        _reconcile_new_committed(tx, dest, planned, root=root, registry=registry, journal=journal, report=report)
        return
    if disk_sha is None:
        _rollback_unpublished_tx(tx, root=root, registry=registry, journal=journal, report=report)
        return
    journal.mark_terminal(tx["command_id"], "needs_attention", note="unexpected_disk_digest_preserved")
    report["needs_attention"].append({"command_id": tx["command_id"], "reason": "unexpected_disk_digest"})


def _reconcile_replace_tx(
    tx: dict[str, Any],
    *,
    root: Path,
    registry: Any,
    journal: ImportTransactionJournal,
    report: dict[str, Any],
    recovery_fault_hook: Any = None,
) -> None:
    storage_id = tx["target_storage_id"]
    dest = root / "runs" / storage_id / "career.sqlite"
    disk_sha = _target_sha256(dest)
    planned = json.loads(tx["planned_receipt_json"])
    backup = json.loads(tx["safety_backup_json"]) if tx["safety_backup_json"] else None

    if disk_sha == tx["staged_sha256"]:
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

    if backup is not None:
        backup_sha = backup.get("database_sha256")
        if disk_sha != backup_sha:
            restore_verified_safety_backup(root / "backups", backup, dest)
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


def _remove_matching_subdirs(
    parent: Path,
    *,
    prefixes: tuple[str, ...] | None = None,
    skip_resolved: frozenset[Path] = frozenset(),
    label_prefix: str = "",
) -> list[str]:
    if not parent.is_dir():
        return []
    removed: list[str] = []
    for entry in sorted(parent.iterdir(), key=lambda p: p.name):
        if not entry.is_dir():
            continue
        if prefixes is not None and not any(entry.name.startswith(p) for p in prefixes):
            continue
        if skip_resolved and entry.resolve(strict=False) in skip_resolved:
            continue
        shutil.rmtree(entry, ignore_errors=True)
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
    if tx["mode"] == "replace_existing":
        _reconcile_replace_tx(
            tx,
            root=root,
            registry=registry,
            journal=journal,
            report=report,
            recovery_fault_hook=recovery_fault_hook,
        )
    else:
        _reconcile_new_or_copy_tx(tx, root=root, registry=registry, journal=journal, report=report)
    if recovery_fault_hook is not None:
        recovery_fault_hook("after_reconcile_tx")


def _record_recovery_error(tx, exc, journal, report):
    transient = isinstance(exc, OSError) or (
        isinstance(exc, PortableArchiveError) and exc.code in {"storage_full", "storage_unavailable"}
    )
    attention = {"command_id": tx["command_id"], "reason": str(exc)}
    if transient:
        attention["code"] = (
            "storage_full"
            if is_disk_full_error(exc) or getattr(exc, "code", None) == "storage_full"
            else "storage_unavailable"
        )
    else:
        journal.mark_terminal(tx["command_id"], "needs_attention", note=str(exc))
    report["needs_attention"].append(attention)


def recover_portable_storage(
    root: Path,
    registry: Any,
    journal: ImportTransactionJournal,
    *,
    active_job_dirs: frozenset[Path] = frozenset(),
    recovery_fault_hook: Any = None,
    retry_command_id: str | None = None,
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
        try:
            if retry_command_id is None:
                pending = journal.list_pending()
            else:
                tx = journal.get_by_command(retry_command_id)
                pending = [tx] if tx is not None and tx["state"] in ("staged", "committing") else []
        except PortableArchiveError as exc:
            report["needs_attention"].append({"code": exc.code, "reason": "transaction_journal_corrupt_or_unavailable"})
            report["storage_audit"] = registry.audit_storage_consistency()
            return report

        for tx in pending:
            try:
                if recovery_fault_hook is not None:
                    recovery_fault_hook("before_reconcile_tx")
                _reconcile_one_tx(
                    tx,
                    root=resolved_root,
                    registry=registry,
                    journal=journal,
                    report=report,
                    recovery_fault_hook=recovery_fault_hook,
                )
            except (ManagedRegistryError, PortableArchiveError, OSError, ValueError) as exc:
                _record_recovery_error(tx, exc, journal, report)

        if retry_command_id is None:
            report["cleaned_temp_dirs"] = _cleanup_stale_ephemeral_dirs(resolved_root, active_job_dirs=active_job_dirs)
            report["storage_audit"] = registry.audit_storage_consistency()
    return report
