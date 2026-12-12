"""Server-owned preparation discovery and explicitly pinned Admin commands.

Opaque IDs locate immutable evidence. They never authorize a replacement.
A committed exact request is resolved before any filesystem access.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from sqlalchemy import text

from beta_engine.application.run_restore_command_service import RunRestoreCommandService
from beta_engine.application.run_restore_operations_errors import (
    RunRestoreOperationError, operation_errors,
)
from beta_engine.application.run_restore_preparation_service import (
    PrepareRunRestoreRequest, prepare_run_restore,
)
from beta_engine.domain.run_branch_archive import (
    Archive, FULL_RUN_FORMAT, FULL_RUN_SCOPE, MAX_ARCHIVE_BYTES,
)
from beta_engine.domain.run_restore_command_receipt import REPLACE_MODE, RETURN_MODE, require_hash
from beta_engine.infrastructure.db.run_restore_operation_store import (
    OperationReview, ReadyOperation, RunRestoreOperationStore,
)

_OPERATION_ID = re.compile(r"[0-9a-f]{64}\Z")
_COMMAND_ID = re.compile(r"[0-9a-f]{64}\.[0-9a-f]{32}\Z")
_PREPARATION_SCHEMA = "admin_run_restore_preparation.v1"


def _operation_id(value):
    if type(value) is not str or _OPERATION_ID.fullmatch(value) is None:
        raise RunRestoreOperationError("invalid_operation_id", "Use the server-issued recovery operation ID.")
    return value


def _command_binding(operation_id, value):
    if (
        type(value) is not str or _COMMAND_ID.fullmatch(value) is None
        or value[:64] != operation_id
    ):
        raise RunRestoreOperationError(
            "invalid_command_id", "A command ID must contain this operation ID and a fresh 32-character hex token.",
        )


def _checked_source(raw, target_run_id):
    if type(raw) is not bytes:
        raise RunRestoreOperationError("invalid_request", "The source archive must be immutable bytes.")
    if not raw or len(raw) > MAX_ARCHIVE_BYTES:
        code = "archive_request_too_large" if raw else "invalid_request"
        raise RunRestoreOperationError(code, "A bounded complete Run archive is required.",
                                       http_status=413 if raw else 400)
    if type(target_run_id) is not str or not target_run_id.strip() or len(target_run_id) > 128:
        raise RunRestoreOperationError("invalid_target_run_id", "A target Run ID up to 128 characters is required.")
    archive = Archive(raw)
    if (archive.envelope.format, archive.envelope.scope) != (FULL_RUN_FORMAT, FULL_RUN_SCOPE):
        raise RunRestoreOperationError("source_scope_unsupported", "Prepare recovery from a complete Saved Run archive.")
    if archive.run.run_id != target_run_id:
        raise RunRestoreOperationError("source_run_mismatch", "The archive and requested target must have the same Run ID.")
    return archive


def _require_pins(record, preparation_fingerprint, expected_preview_fingerprint):
    require_hash(preparation_fingerprint, code="preparation_mismatch")
    require_hash(expected_preview_fingerprint)
    if (
        preparation_fingerprint != record.preparation_fingerprint
        or expected_preview_fingerprint != record.preview_fingerprint
    ):
        raise RunRestoreOperationError(
            "operation_review_mismatch", "This operation differs from the original external review pins.",
            http_status=409,
        )


def _preparation_result(record, preview):
    if (
        preview["preparation_fingerprint"] != record.preparation_fingerprint
        or preview["preview_fingerprint"] != record.preview_fingerprint
        or preview["reviewed_at"] != record.reviewed_at
        or preview["archive_digest"] != record.source_archive_digest
        or preview["run_id"] != record.target_run_id
    ):
        raise RunRestoreOperationError(
            "operation_record_mismatch", "Stored discovery data differs from independently recovered evidence.",
            http_status=409,
        )
    return {
        "schema_version": _PREPARATION_SCHEMA,
        "operation_id": record.operation_id,
        "prepare_request_id": record.prepare_request_id,
        "preparation_fingerprint": record.preparation_fingerprint,
        "preview": preview,
    }


def _result(operation_id, result):
    return {"schema_version": "admin_run_restore_result.v1", "operation_id": operation_id, "result": result}


@dataclass
class RunRestoreOperationsService:
    repository: object
    operations_root: Path | None = None

    def _storage(self):
        # Resolve the database actually opened by the repository. URL strings
        # can be relative or SQLite URIs and are not filesystem authority.
        if self.repository._engine.dialect.name != "sqlite":
            raise RunRestoreOperationError(
                "unsupported_restore_storage", "Recovery requires a file-backed SQLite database.", http_status=409,
            )
        with self.repository._session_factory() as session:
            rows = session.execute(text("PRAGMA database_list")).all()
        filenames = [row[2] for row in rows if row[1] == "main" and row[2]]
        if len(filenames) != 1:
            raise RunRestoreOperationError(
                "unsupported_restore_storage", "Recovery requires a file-backed SQLite database.", http_status=409,
            )
        database = Path(filenames[0])
        root = self.operations_root
        if root is None:
            root = database.with_name(database.name + ".run-restore-operations")
        return database, RunRestoreOperationStore(Path(root))

    def _commands(self):
        return RunRestoreCommandService(self.repository)

    def _review_record(self, record):
        preview = self._commands().preview(
            record.bundle_path, preparation_fingerprint=record.preparation_fingerprint,
            reviewed_at=record.reviewed_at,
        )
        return _preparation_result(record, preview)

    def prepare(self, raw: bytes, *, target_run_id: str, prepare_request_id: str):
        """Explicitly create evidence; exact nonce retry never captures a new target."""
        with operation_errors() as progress:
            archive = _checked_source(raw, target_run_id)
            database, store = self._storage()
            record = store.reserve(
                prepare_request_id=prepare_request_id,
                source_archive_digest=archive.raw_digest, target_run_id=target_run_id,
            )
            progress.operation_id = record.operation_id
            progress.published = True
            if isinstance(record, ReadyOperation):
                return self._review_record(record)
            prepared = prepare_run_restore(
                PrepareRunRestoreRequest(raw, target_run_id), database, record.bundle_path,
            )
            progress.published = True
            preview = self._commands().preview(
                record.bundle_path, preparation_fingerprint=prepared.fingerprint,
            )
            ready = store.complete(record, OperationReview(
                preparation_fingerprint=prepared.fingerprint,
                reviewed_at=preview["reviewed_at"], preview_fingerprint=preview["preview_fingerprint"],
            ))
            return _preparation_result(ready, preview)

    def review(self, operation_id, *, preparation_fingerprint, expected_preview_fingerprint):
        with operation_errors(operation_id) as progress:
            _operation_id(operation_id)
            _, store = self._storage()
            record = store.read(operation_id)
            progress.published = True
            _require_pins(record, preparation_fingerprint, expected_preview_fingerprint)
            return self._review_record(record)

    def _confirm(self, operation_id, mode, consent, progress):
        _operation_id(operation_id)
        _command_binding(operation_id, consent.get("command_id"))
        if mode == RETURN_MODE:
            _command_binding(operation_id, consent.get("replacement_command_id"))
        if "mode" in consent:
            raise RunRestoreOperationError("invalid_restore_request", "The route defines the recovery mode.")
        commands = self._commands()
        prior = commands.find_result(mode=mode, **consent)
        if prior is not None:
            return _result(operation_id, prior)
        _, store = self._storage()
        record = store.read(operation_id)
        progress.published = True
        _require_pins(
            record, consent.get("preparation_fingerprint"), consent.get("expected_preview_fingerprint"),
        )
        if mode == REPLACE_MODE and consent.get("reviewed_at") != record.reviewed_at:
            raise RunRestoreOperationError(
                "operation_review_mismatch", "Use the originally reviewed UTC operation time.", http_status=409,
            )
        command = commands.confirm if mode == REPLACE_MODE else commands.return_to_backup
        return _result(operation_id, command(record.bundle_path, **consent))

    def confirm(self, operation_id, **consent):
        with operation_errors(operation_id) as progress:
            return self._confirm(operation_id, REPLACE_MODE, consent, progress)

    def return_to_backup(self, operation_id, **consent):
        with operation_errors(operation_id) as progress:
            return self._confirm(operation_id, RETURN_MODE, consent, progress)

    def preview_return(self, operation_id, *, preparation_fingerprint,
                       expected_preview_fingerprint, replacement_command_id,
                       expected_current_fingerprint):
        with operation_errors(operation_id) as progress:
            _operation_id(operation_id)
            _command_binding(operation_id, replacement_command_id)
            _, store = self._storage()
            record = store.read(operation_id)
            progress.published = True
            _require_pins(record, preparation_fingerprint, expected_preview_fingerprint)
            preview = self._commands().preview_return(
                record.bundle_path, preparation_fingerprint=preparation_fingerprint,
                expected_preview_fingerprint=expected_preview_fingerprint,
                replacement_command_id=replacement_command_id,
                expected_current_fingerprint=expected_current_fingerprint,
            )
            if preview["run_id"] != record.target_run_id:
                raise RunRestoreOperationError(
                    "operation_record_mismatch", "The original replacement belongs to a different target.", http_status=409,
                )
            return {
                "schema_version": "admin_run_restore_return_preview.v1",
                "operation_id": operation_id, "preview": preview,
            }
