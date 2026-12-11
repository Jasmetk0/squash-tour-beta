"""Explicit, atomic confirmation of the supported independent archive copy.

Preview never reserves a name or writes the target. Confirmation rebuilds the
exact candidate, checks an immutable receipt before self-collisions, and repeats
the namespace review under the writer lock. No preview fingerprint is authority.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError

from beta_engine.application.run_archive_copy_planning_service import target_copy_conflicts
from beta_engine.application.run_archive_supported_copy_service import (
    SupportedArchiveCopy, build_supported_archive_copy,
    supported_copy_adapter, validate_supported_archive_copy,
)
from beta_engine.domain.run_archive_copy_origin import (
    ADAPTER_VERSION, STANDALONE_ADAPTER_VERSION, STANDALONE_HISTORY_ADAPTER_VERSION,
    validate_copy_created_at,
)
from beta_engine.domain.run_archive_copy_references import validate_identity_text
from beta_engine.domain.run_branch_archive import Archive, decode, digest, encode, fail
from beta_engine.domain.run_containers import (
    RUN_DISPLAY_NAME_MAX_LENGTH, normalize_run_display_name,
)
from beta_engine.infrastructure.db.models import RunContainerModel
from beta_engine.infrastructure.db.run_branch_archive import (
    RunBranchArchiveReceiptModel, install_archive,
)

OPERATION = "metadata_archive_copy.v1"
STANDALONE_OPERATION = "standalone_archive_copy.v1"
COPY_OPERATIONS = {
    ADAPTER_VERSION: OPERATION,
    STANDALONE_ADAPTER_VERSION: STANDALONE_OPERATION,
    STANDALONE_HISTORY_ADAPTER_VERSION: "standalone_archive_copy.v2",
}
PREVIEW_SCHEMA = "run_archive_metadata_copy_preview.v1"
RECEIPT_SCHEMA = "run_archive_metadata_copy_receipt.v1"


@dataclass(frozen=True)
class CopyPreviewRequest:
    command_id: str
    target_display_name: str | None = None
    created_at: str | None = None


@dataclass(frozen=True)
class CopyConfirmRequest:
    command_id: str
    target_display_name: str
    created_at: str
    expected_source_archive_digest: str
    expected_candidate_archive_digest: str
    expected_plan_fingerprint: str
    expected_preview_fingerprint: str
    explicit_confirmation: bool = False
    operator_label: str = ""
    audit_reason: str = ""


@dataclass(frozen=True)
class _CopyContext:
    command_id: str
    target_display_name: str
    created_at: str


@dataclass(frozen=True)
class _CopyCommand:
    source: Archive
    derived: Archive
    copy: SupportedArchiveCopy
    created_at: str

    @property
    def plan(self):
        return self.copy.plan

    @property
    def candidate(self):
        return self.copy.candidate


def _source_descriptor(source):
    return {
        "archive_digest": source.raw_digest,
        "archive_size_bytes": source.size,
        "run_id": source.run.run_id,
        "display_name": source.run.display_name,
    }


def _candidate_descriptor(command):
    candidate, archive = command.candidate, command.derived
    return {
        "archive_digest": candidate.archive_digest,
        "archive_size_bytes": len(candidate.raw),
        "boundary_revision_id": candidate.boundary_revision_id,
        "boundary_audit_id": candidate.boundary_audit_id,
        "source_canonical_digest": candidate.source_canonical_digest,
        "origin_manifest_digest": candidate.origin_manifest_digest,
        "run_id": archive.run.run_id,
        "display_name": archive.run.display_name,
        "viewer_branch_id": archive.run.viewer_branch_id,
        "selected_branch_id": archive.envelope.selected_branch_id,
        "saved_head_revision_id": archive.envelope.selected_head_revision_id,
        "branch_count": len(archive.branches),
        "revision_count": len(archive.revisions),
    }


def _preview_descriptor(command, conflicts):
    return {
        "schema_version": PREVIEW_SCHEMA,
        "command_id": command.plan.command_id,
        "target_display_name": command.plan.target_display_name,
        "created_at": command.created_at,
        "source": _source_descriptor(command.source),
        "plan": command.plan.to_dict(),
        "candidate": _candidate_descriptor(command),
        "copy_adapter": command.copy.adapter_version,
        "target_conflicts": [item.to_dict() for item in conflicts],
        "can_copy": not conflicts,
    }


def _review_copy(session, command):
    conflicts = target_copy_conflicts(
        session, command.plan, prepared_archive=command.derived,
    )
    descriptor = _preview_descriptor(command, conflicts)
    return {**descriptor, "preview_fingerprint": digest(encode(descriptor))}


def _supported_source(raw):
    if not isinstance(raw, bytes):
        fail("invalid_copy_source", "Copy requires immutable original archive bytes")
    source = Archive(raw)
    # Each complete profile fails closed before even the target name proposal.
    # Ordinary cold import retains its independent, broader supported scope.
    supported_copy_adapter(source)
    return source


def _copy_name(value):
    try:
        return normalize_run_display_name(value)
    except ValueError as exc:
        fail("invalid_copy_name", str(exc))


def _proposed_name(base, reserved):
    for number in range(1, len(reserved) + 2):
        suffix = " (copy)" if number == 1 else f" (copy {number})"
        name = base[:RUN_DISPLAY_NAME_MAX_LENGTH - len(suffix)].rstrip() + suffix
        if name not in reserved:
            return name
    raise RuntimeError("The finite copy-name search found no free candidate")


def _available_name(repository, source):
    with repository._session_factory() as session:
        session.execute(text("BEGIN"))
        reserved = set(session.scalars(select(RunContainerModel.display_name)).all())
    return _proposed_name(source.run.display_name, reserved)


def _preview_context(repository, source, request):
    command_id = validate_identity_text(request.command_id, code="invalid_copy_command")
    created_at = (
        datetime.now(timezone.utc).isoformat(timespec="seconds")
        if request.created_at is None else validate_copy_created_at(request.created_at)
    )
    name = (
        _available_name(repository, source)
        if request.target_display_name is None else _copy_name(request.target_display_name)
    )
    return _CopyContext(command_id, name, created_at)


def _build_command(raw, source, context):
    copy = build_supported_archive_copy(
        raw, command_id=context.command_id,
        target_display_name=context.target_display_name, created_at=context.created_at,
    )
    return _CopyCommand(source, Archive(copy.candidate.raw), copy, context.created_at)


def _require_digest(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        fail("invalid_copy_review", "Copy confirmation requires exact SHA-256 review digests")


def _validate_copy_audit_field(value, maximum):
    if not isinstance(value, str):
        fail("invalid_copy_audit", "Copy import requires an operator label and an audit reason")
    if not value.strip() or len(value) > maximum:
        fail("invalid_copy_audit", "Copy import requires an operator label and an audit reason")


def _validate_copy_audit(operator_label, audit_reason):
    for value, maximum in ((operator_label, 160), (audit_reason, 1000)):
        _validate_copy_audit_field(value, maximum)


def _confirm_context(request):
    if request.explicit_confirmation is not True:
        fail("confirmation_required", "Copy import requires explicit confirmation of the reviewed copy")
    command_id = validate_identity_text(request.command_id, code="invalid_copy_command")
    name = _copy_name(request.target_display_name)
    if name != request.target_display_name:
        fail("invalid_copy_name", "Confirmation must retain the exact reviewed normalized name")
    created_at = validate_copy_created_at(request.created_at)
    _validate_copy_audit(request.operator_label, request.audit_reason)
    for value in (
        request.expected_source_archive_digest, request.expected_candidate_archive_digest,
        request.expected_plan_fingerprint, request.expected_preview_fingerprint,
    ):
        _require_digest(value)
    return _CopyContext(command_id, name, created_at)


def _guard_bindings(command, request):
    bindings = (
        (command.source.raw_digest, request.expected_source_archive_digest, "copy_source_changed"),
        (command.candidate.archive_digest, request.expected_candidate_archive_digest, "copy_candidate_changed"),
        (command.plan.fingerprint, request.expected_plan_fingerprint, "copy_plan_changed"),
    )
    for actual, expected, code in bindings:
        if actual != expected:
            fail(code, "Source, planned identities or derived copy changed since preview")


def _request_fingerprint(command, request):
    return digest(encode({
        "operation": COPY_OPERATIONS[command.copy.adapter_version],
        "command_id": command.plan.command_id,
        "source_archive_digest": command.source.raw_digest,
        "source_archive_size_bytes": command.source.size,
        "plan_fingerprint": command.plan.fingerprint,
        "created_at": command.created_at,
        "target_display_name": command.plan.target_display_name,
        "candidate_archive_digest": command.candidate.archive_digest,
        "source_canonical_digest": command.candidate.source_canonical_digest,
        "origin_manifest_digest": command.candidate.origin_manifest_digest,
        "preview_fingerprint": request.expected_preview_fingerprint,
        "operator_label": request.operator_label,
        "audit_reason": request.audit_reason,
        "explicit_confirmation": True,
    }))


def _copy_result(command, request):
    archive, candidate = command.derived, command.candidate
    return {
        "schema_version": RECEIPT_SCHEMA,
        "command_id": command.plan.command_id,
        "created_at": command.created_at,
        "source_archive_digest": command.source.raw_digest,
        "source_run_id": command.source.run.run_id,
        "plan_fingerprint": command.plan.fingerprint,
        "preview_fingerprint": request.expected_preview_fingerprint,
        "archive_digest": candidate.archive_digest,
        "source_canonical_digest": candidate.source_canonical_digest,
        "origin_manifest_digest": candidate.origin_manifest_digest,
        "run_id": archive.run.run_id,
        "display_name": archive.run.display_name,
        "selected_branch_id": archive.envelope.selected_branch_id,
        "saved_head_revision_id": archive.envelope.selected_head_revision_id,
        "viewer_branch_id": archive.run.viewer_branch_id,
        "boundary_revision_id": candidate.boundary_revision_id,
        "boundary_audit_id": candidate.boundary_audit_id,
        "copied_branch_ids": [row.branch_id for row in archive.branches],
        "copied_revision_ids": [row.revision_id for row in archive.revisions],
    }


def _checked_receipt(prior, command, request):
    try:
        result = decode(prior.result_json)
    except (ValueError, TypeError):
        fail("invalid_copy_receipt", "Stored copy receipt contains invalid JSON")
    expected = _copy_result(command, request)
    metadata = (
        prior.archive_digest, prior.preview_fingerprint,
        prior.operator_label, prior.audit_reason,
    )
    required = (
        command.candidate.archive_digest, request.expected_preview_fingerprint,
        request.operator_label, request.audit_reason,
    )
    if metadata != required or encode(result) != encode(expected):
        fail("invalid_copy_receipt", "Stored copy receipt differs from its original command and archive")
    return result


def _prior_copy_result(session, command, request):
    prior = session.get(RunBranchArchiveReceiptModel, command.plan.command_id)
    if prior is None:
        return None
    if prior.request_fingerprint != _request_fingerprint(command, request):
        fail("command_id_reused", "Import command ID was already used with a different operation or reviewed request")
    return _checked_receipt(prior, command, request)


def _guard_copy_review(session, command, request):
    review = _review_copy(session, command)
    if review["preview_fingerprint"] != request.expected_preview_fingerprint:
        fail("stale_copy_preview", "Copy target identities or the approved name changed; review the copy again")
    if not review["can_copy"]:
        fail("copy_identity_conflict", "A planned copy identity or name is already reserved")


def _validate_copy_before_write(command):
    """Real isolated validation boundary, before acquiring the target writer lock."""
    validate_supported_archive_copy(command.copy)


def _check_target_space(repository, command):
    database = repository._engine.url.database
    if database and database != ":memory:":
        available = shutil.disk_usage(Path(database).resolve().parent).free
        if available < command.derived.size * 3:
            fail("insufficient_target_space", "Insufficient target space for this atomic copy")


def _install_copy(session, repository, command, request):
    _check_target_space(repository, command)
    install_archive(repository, session, command.derived)
    result = _copy_result(command, request)
    session.add(RunBranchArchiveReceiptModel(
        command_id=command.plan.command_id,
        request_fingerprint=_request_fingerprint(command, request),
        archive_digest=command.candidate.archive_digest,
        preview_fingerprint=request.expected_preview_fingerprint,
        operator_label=request.operator_label,
        audit_reason=request.audit_reason,
        result_json=encode(result).decode(),
    ))
    session.flush()  # Last: receipt failure rolls back every installed copy row.
    return result


def _storage_failure(exc):
    message = str(exc.orig).lower()
    if "locked" in message or "busy" in message:
        fail("target_busy", "Target writer is busy; retry this exact copy command")
    if "full" in message:
        fail("insufficient_target_space", "SQLite could not finish this atomic copy; no partial copy was activated")
    raise exc


@dataclass
class RunArchiveCopyCommandService:
    repository: object

    def preview(self, raw, *, request: CopyPreviewRequest):
        source = _supported_source(raw)
        context = _preview_context(self.repository, source, request)
        command = _build_command(raw, source, context)
        validate_supported_archive_copy(command.copy)
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            return _review_copy(session, command)

    def _confirmed_write(self, command, request):
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            prior = _prior_copy_result(session, command, request)
            if prior is not None:
                return prior
            _guard_copy_review(session, command, request)
            return _install_copy(session, self.repository, command, request)

    def confirm(self, raw, *, request: CopyConfirmRequest):
        context = _confirm_context(request)
        source = _supported_source(raw)
        command = _build_command(raw, source, context)
        _guard_bindings(command, request)
        try:
            with self.repository._session_factory() as session:
                session.execute(text("BEGIN"))
                prior = _prior_copy_result(session, command, request)
                if prior is not None:
                    return prior
                _guard_copy_review(session, command, request)
            _validate_copy_before_write(command)
            return self._confirmed_write(command, request)
        except IntegrityError:
            fail("copy_identity_conflict", "A copy identity or name was reserved concurrently; no copy rows were committed")
        except OperationalError as exc:
            _storage_failure(exc)
