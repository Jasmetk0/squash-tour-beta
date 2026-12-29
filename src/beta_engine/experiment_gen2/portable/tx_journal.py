"""Versioned import transaction journal (gen2_portable_import_tx.v1) and idempotent startup crash recovery."""

from __future__ import annotations

import shutil
import sqlite3
import stat
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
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
    is_reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    is_private_file = stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    if not is_private_file or is_reparse:
        raise PortableArchiveError("storage_corrupt", "Recovery target is not a regular career file")
    return sha256_file(path)[1]


def _cleanup_ephemeral_path(path_text: str | None, *, root: Path) -> bool:
    """Only import-confirm staging belongs to the journal. Job cleanup needs the live job set."""
    if not isinstance(path_text, str) or not path_text:
        return False
    try:
        target = Path(path_text)
        prefix = ".gen2-imp-confirm-"
        local_child = target.parent == root.resolve()
        import_stage = target.name.startswith(prefix) and target.name != prefix
        if not local_child or not import_stage:
            return False
        return _is_direct_directory(target) and _remove_temp_directory(target)
    except (OSError, ValueError, RuntimeError):
        # An invalid path or a failed cleanup cannot undo a published receipt.
        return False


@dataclass(frozen=True, slots=True)
class StagedPublication:
    """File and catalogue slot pinned by one commit attempt."""

    directory: Path | None
    digest: str
    storage_id: str
    registry_command_id: str | None = None


@dataclass(frozen=True, slots=True)
class PreviousPublication:
    """Original file identity and catalogue metadata required during replacement recovery."""

    digest: str
    display_name: str
    package_key: str | None


class ImportTransactionJournal:
    """Durable WAL-style journal for managed archive imports stored in import_receipts.sqlite (v2)."""

    def __init__(self, receipts: ImportReceiptStore):
        self._receipts = receipts

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        with closing(self._receipts.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def begin_commit(
        self,
        *,
        planned: dict[str, Any],
        staged: StagedPublication,
        previous: PreviousPublication | None = None,
    ) -> str:
        tx_id = f"imptx-{uuid4().hex[:20]}"
        now = _utc_now()
        backup = planned["safety_backup"]
        with self._write() as db:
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
                    planned["command_id"],
                    planned["mode"],
                    planned["archive_digest"],
                    planned["preview_fingerprint"],
                    planned["run_id"],
                    planned["sporting_run_id"],
                    planned["branch_id"],
                    planned["display_name"],
                    planned["profile_key"],
                    str(staged.directory) if staged.directory is not None else None,
                    staged.digest,
                    staged.registry_command_id,
                    staged.storage_id,
                    previous.digest if previous is not None else None,
                    previous.display_name if previous is not None else None,
                    previous.package_key if previous is not None else None,
                    journal_json(backup) if backup else None,
                    journal_json(planned),
                    now,
                    now,
                ),
            )
        return tx_id

    def publish_receipt(self, receipt: dict[str, Any], *, note: str | None = None) -> None:
        self.finalize_committed(
            command_id=receipt["command_id"],
            archive_digest=receipt["archive_digest"],
            preview_fingerprint=receipt["preview_fingerprint"],
            mode=receipt["mode"],
            target_display_name=receipt["display_name"],
            receipt=receipt,
            note=note,
        )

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
        with self._write() as db:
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

    def mark_terminal(self, command_id: str, state: str, *, note: str | None = None) -> None:
        now = _utc_now()
        with self._write() as db:
            db.execute(
                "UPDATE managed_import_tx SET state = ?, note = ?, updated_at_utc = ? WHERE command_id = ?",
                (state, note, now, command_id),
            )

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


def _is_stale_child(entry: Path, prefixes: tuple[str, ...] | None, active: frozenset[Path]) -> bool:
    if not _is_direct_directory(entry):
        return False
    if prefixes is not None and not entry.name.startswith(prefixes):
        return False
    return not active or entry.resolve(strict=False) not in active


def _remove_matching_subdirs(
    parent: Path,
    *,
    prefixes: tuple[str, ...] | None = None,
    skip_resolved: frozenset[Path] = frozenset(),
    label_prefix: str = "",
) -> list[str]:
    if not _is_direct_directory(parent):
        return []
    entries = sorted(parent.iterdir(), key=lambda p: p.name)
    stale = (entry for entry in entries if _is_stale_child(entry, prefixes, skip_resolved))
    return [f"{label_prefix}{entry.name}" for entry in stale if _remove_temp_directory(entry)]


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


def _recovery_storage_code(exc: Exception) -> str | None:
    underlying = exc
    if isinstance(exc, (ManagedRegistryError, PortableArchiveError)) and exc.__cause__ is not None:
        underlying = exc.__cause__
    code = storage_io_error_code(underlying)
    retryable_error = isinstance(exc, PortableArchiveError) and exc.code in {"storage_full", "storage_unavailable"}
    if code != "storage_full" and retryable_error:
        return exc.code
    return code


class _RecoveryPass:
    """One startup or retry recovery pass under the Portable storage lock."""

    def __init__(
        self, root: Path, registry: ManagedRegistry, journal: ImportTransactionJournal,
        fault_hook: Callable[[str], None] | None,
    ):
        self.root = root
        self.registry = registry
        self.journal = journal
        self.fault_hook = fault_hook
        self.report: dict[str, Any] = {
            "schema_version": "gen2_portable_recovery_report.v1",
            "reconciled_commits": [],
            "rolled_back": [],
            "restored_from_backup": [],
            "cleaned_temp_dirs": [],
            "needs_attention": [],
            "storage_audit": {"missing_databases": [], "untracked_run_dirs": []},
        }

    def _invoke_fault(self, stage: str) -> None:
        if self.fault_hook is not None:
            self.fault_hook(stage)

    def _finish_published(self, tx: dict[str, Any], receipt: dict[str, Any], note: str) -> None:
        self.journal.publish_receipt(receipt, note=note)
        _cleanup_ephemeral_path(tx["staged_dir"], root=self.root)
        self.report["reconciled_commits"].append(tx["command_id"])

    def _finish_unpublished(self, tx: dict[str, Any], state: str, note: str) -> None:
        _cleanup_ephemeral_path(tx["staged_dir"], root=self.root)
        self.journal.mark_terminal(tx["command_id"], state, note=note)
        bucket = "restored_from_backup" if state == "recovered_from_backup" else "rolled_back"
        self.report[bucket].append(tx["command_id"])

    def _mark_inconsistent(self, tx: dict[str, Any], note: str, reason: str) -> None:
        self.journal.mark_terminal(tx["command_id"], "needs_attention", note=note)
        self.report["needs_attention"].append({"command_id": tx["command_id"], "reason": reason})

    def _reconcile_creation(self, tx: dict[str, Any]) -> None:
        dest = self.registry.reserved_import_recovery_path(tx["registry_command_id"], tx["target_storage_id"])
        disk_sha = _target_sha256(dest)
        if disk_sha == tx["staged_sha256"]:
            planned = _planned_receipt(tx)
            self._invoke_fault("before_publish_recovered_import")
            self.registry.publish_reserved_import(
                command_id=tx["registry_command_id"], staged_path=dest,
                expected_run_id=tx["target_run_id"], expected_storage_id=tx["target_storage_id"],
            )
            self._finish_published(tx, planned, "reconciled_forward_on_startup")
        elif disk_sha is None:
            # A missing file alone cannot prove that the catalogue was never committed.
            self.registry.cancel(tx["registry_command_id"])
            self._finish_unpublished(tx, "rolled_back", "rolled_back_unpublished_tx_on_startup")
        else:
            self._mark_inconsistent(tx, "unexpected_disk_digest_preserved", "unexpected_disk_digest")

    def _reconcile_replacement(self, tx: dict[str, Any]) -> None:
        dest = self.registry.replacement_recovery_path(tx["target_run_id"], tx["target_storage_id"])
        disk_sha = _target_sha256(dest)
        if disk_sha == tx["staged_sha256"]:
            planned = _planned_receipt(tx)
            self.registry.reconcile_replaced_metadata(
                run_id=tx["target_run_id"], name=tx["target_display_name"],
                package_key=tx["package_key"], expected_path=dest,
            )
            self._finish_published(tx, planned, "reconciled_replace_forward_on_startup")
            return

        if disk_sha is not None and disk_sha == tx["previous_sha256"]:
            self._restore_catalogue(tx, dest)
            self._finish_unpublished(tx, "rolled_back", "replace_did_not_swap_original_intact")
        elif tx["safety_backup_json"] is not None:
            self._recover_from_backup(tx, dest, disk_sha)
        else:
            self._mark_inconsistent(tx, "replace_target_inconsistent_no_backup", "replace_target_inconsistent")

    def _restore_catalogue(self, tx: dict[str, Any], dest: Path) -> None:
        self.registry.reconcile_replaced_metadata(
            run_id=tx["target_run_id"], name=tx["previous_display_name"] or tx["target_display_name"],
            package_key=tx["previous_package_key"], expected_path=dest,
        )

    def _recover_from_backup(self, tx: dict[str, Any], dest: Path, disk_sha: str | None) -> None:
        # Validate both recorded copies even when an earlier recovery already restored the file.
        backup = _planned_receipt(tx)["safety_backup"]
        if disk_sha != backup["database_sha256"]:
            _restore_interrupted_replace(self.root, backup, dest, disk_sha)
        self._invoke_fault("after_backup_restore_before_catalogue_restore")
        self._restore_catalogue(tx, dest)
        self._finish_unpublished(tx, "recovered_from_backup", "restored_verified_safety_backup")

    def _record_recovery_error(self, tx: dict[str, Any], exc: Exception) -> None:
        code = _recovery_storage_code(exc)
        if code is None:
            if isinstance(exc, sqlite3.Error):
                raise exc
            try:
                self.journal.mark_terminal(tx["command_id"], "needs_attention", note=str(exc))
            except (PortableArchiveError, sqlite3.Error, OSError) as mark_error:
                code = _recovery_storage_code(mark_error)
                if code is None:
                    raise
        attention = {"command_id": tx["command_id"], "reason": str(exc)}
        if code is not None:
            attention["code"] = code
        self.report["needs_attention"].append(attention)

    def _reconcile_one(self, tx: dict[str, Any]) -> None:
        if tx["has_receipt"]:
            fail("storage_corrupt", "Pending import unexpectedly has a published receipt")
        if tx["mode"] == "replace_existing":
            self._reconcile_replacement(tx)
        elif tx["mode"] in ("new", "independent_copy"):
            self._reconcile_creation(tx)
        else:
            fail("storage_corrupt", "Import journal contains an invalid operation mode")
        self._invoke_fault("after_reconcile_tx")

    def _retry(self, tx: dict[str, Any]) -> None:
        if tx["state"] == "needs_attention":
            self.report["needs_attention"].append({
                "command_id": tx["command_id"], "reason": tx["note"] or "unresolved_import",
            })
            return
        try:
            self._invoke_fault("before_reconcile_tx")
            self._reconcile_one(tx)
        except (ManagedRegistryError, PortableArchiveError, OSError, ValueError, sqlite3.Error) as exc:
            if isinstance(exc, PortableArchiveError) and exc.code == "operation_cancelled":
                raise
            self._record_recovery_error(tx, exc)

    def _report_unavailable_journal(self, exc: Exception, reason: str) -> None:
        code = _recovery_storage_code(exc) or getattr(exc, "code", "storage_corrupt")
        self.report["needs_attention"].append({"code": code, "reason": reason})

    def reconcile_pending(self, command_id: str | None) -> bool:
        try:
            candidates = self.journal.recovery_rows(command_id)
        except (PortableArchiveError, sqlite3.Error, OSError) as exc:
            self._report_unavailable_journal(exc, "transaction_journal_corrupt_or_unavailable")
            return False
        for tx in candidates:
            self._retry(tx)
        return True

    def finish_startup(self, active_job_dirs: frozenset[Path], recover_creations: bool) -> None:
        self.report["cleaned_temp_dirs"] = _cleanup_stale_ephemeral_dirs(self.root, active_job_dirs=active_job_dirs)
        if recover_creations:
            try:
                self.journal.recover_unfinished_creations(self.registry)
            except (PortableArchiveError, sqlite3.Error, OSError) as exc:
                self._report_unavailable_journal(exc, "creation_recovery_journal_unavailable")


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
    recovery = _RecoveryPass(resolved_root, registry, journal, recovery_fault_hook)
    with portable_storage_lock(resolved_root):
        readable = recovery.reconcile_pending(retry_command_id)
        if readable and retry_command_id is None:
            recovery.finish_startup(active_job_dirs, recover_creations)
        if not readable or retry_command_id is None:
            recovery.report["storage_audit"] = registry.audit_storage_consistency()
    return recovery.report
