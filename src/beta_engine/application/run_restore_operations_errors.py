"""Typed HTTP boundary for server-owned Run recovery operations.

Publication describes recovery evidence on disk, never a successful database
commit. Clients resolve an uncertain write by retrying the original command.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, OperationalError

from beta_engine.domain.run_branch_archive import ArchiveError
from beta_engine.infrastructure.db.run_restore_operation_store import OperationStoreError
from beta_engine.infrastructure.db.run_restore_preparation_manifest import RunRestorePreparationError
from beta_engine.infrastructure.db.run_restore_projection import MetadataRestoreError
from beta_engine.infrastructure.db.sqlite_safety_backup_records import SqliteSafetyBackupError


class RunRestoreOperationError(RuntimeError):
    def __init__(self, code, message, *, http_status=400, operation_id=None,
                 published=False, blockers=()):
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.operation_id = operation_id
        self.published = published
        self.blockers = tuple(blockers)


@dataclass
class _OperationProgress:
    operation_id: str | None = None
    published: bool = False


_CONFLICT_CODES = frozenset({
    "command_id_reused", "preparation_mismatch", "stale_restore_preview",
    "stale_restore_target", "target_busy", "replacement_receipt_missing",
    "invalid_restore_receipt", "restore_already_returned", "restore_identity_conflict",
    "retired_restore_identity", "restore_coverage_incomplete",
    "incomplete_restore_coverage", "unsupported_restore_profile",
    "unsupported_metadata_restore", "restore_candidate_mismatch",
    "source_archive_mismatch", "snapshot_mismatch", "inventory_mismatch",
    "operation_binding_reused", "binding_reused", "operation_incomplete",
    "incomplete", "operation_record_mismatch", "operation_review_mismatch",
})
_INPUT_CODES = frozenset({
    "invalid_request", "invalid_control", "invalid_operation_id",
    "invalid_prepare_request_id", "invalid_source_digest", "invalid_target_run_id", "invalid_operation_target",
    "source_scope_unsupported", "source_run_mismatch",
})
_UNAVAILABLE_CODES = frozenset({
    "publication_uncertain", "snapshot_publication_uncertain",
    "operation_publication_uncertain", "write_failed", "operation_storage_failed",
    "backup_timeout", "backup_cancelled", "insufficient_target_space", "operation_write_failed", "operation_failed",
})
_NOT_FOUND_CODES = frozenset({"operation_not_found", "not_found", "target_missing"})
_STORAGE_MESSAGE = (
    "The server could not finish reading or publishing recovery evidence. "
    "Keep the operation ID and retry the exact request to resolve its outcome."
)


def _translated(exc, progress):
    if isinstance(exc, RunRestoreOperationError):
        return RunRestoreOperationError(
            exc.code, str(exc), http_status=exc.http_status,
            operation_id=exc.operation_id or progress.operation_id,
            published=exc.published or progress.published, blockers=exc.blockers,
        )
    code = getattr(exc, "code", "invalid_restore_request")
    message = str(exc)
    if isinstance(exc, IntegrityError):
        code, message = "restore_identity_conflict", "A database invariant rejected this recovery operation."
    elif isinstance(exc, OperationalError):
        code, message = "operation_storage_failed", _STORAGE_MESSAGE
    elif isinstance(exc, OSError):
        code, message = "operation_storage_failed", _STORAGE_MESSAGE
    elif isinstance(exc, ValidationError):
        code, message = "invalid_archive", "The archive does not match the supported strict transport schema."
    if code == "archive_request_too_large":
        status = 413
    elif code in _NOT_FOUND_CODES:
        status = 404
    elif code in _UNAVAILABLE_CODES:
        status, message = 503, _STORAGE_MESSAGE
    elif code in _INPUT_CODES:
        status = 400
    elif code in _CONFLICT_CODES or isinstance(
        exc, (MetadataRestoreError, RunRestorePreparationError, SqliteSafetyBackupError, OperationStoreError),
    ):
        status = 409
    else:
        status = 400
    return RunRestoreOperationError(
        code, message, http_status=status,
        operation_id=getattr(exc, "operation_id", None) or progress.operation_id,
        published=bool(getattr(exc, "published", False) or progress.published),
        blockers=getattr(exc, "blockers", ()),
    )


@contextmanager
def operation_errors(operation_id=None):
    progress = _OperationProgress(operation_id)
    try:
        yield progress
    except (
        RunRestoreOperationError, OperationStoreError, RunRestorePreparationError,
        SqliteSafetyBackupError, MetadataRestoreError, ArchiveError,
        ValidationError, IntegrityError, OperationalError, OSError,
    ) as exc:
        raise _translated(exc, progress) from exc
