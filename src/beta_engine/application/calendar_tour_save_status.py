"""Resolve a lost Calendar Tour Save reply from its persisted evidence."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import select, text

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_fork_runtime_reducer import tour_fingerprint
from beta_engine.application.native_fork_runtime_service import NativeForkRuntimeService, is_native_fork
from beta_engine.domain.run_revisions import SAVED_REVISION_AUDIT_EVENT_KIND
from beta_engine.infrastructure.db.cyclic_gc import with_paused_cyclic_gc
from beta_engine.infrastructure.db.models import BranchRevisionAuditEventModel
from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope


@dataclass(frozen=True)
class SaveExpectation:
    draft_version: int
    tour_fingerprint: str


@with_paused_cyclic_gc
def save_status(repository, *, run_id, branch_id, expected: SaveExpectation):
    service = (
        NativeForkRuntimeService(repository)
        if is_native_fork(repository, run_id, branch_id)
        else CalendarTourService(repository)
    )
    with repository._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN"))
        revision, draft, current_fingerprint, unchanged = _save_context(service, session, run_id, branch_id)
        return project_save_status(
            run_id=run_id, branch_id=branch_id, revision=revision, draft=draft,
            current_fingerprint=current_fingerprint, unchanged=unchanged, expected=expected,
            matches_save=lambda: _matches_save(session, revision, draft, expected),
        )


def project_save_status(*, run_id, branch_id, revision, draft, current_fingerprint,
                        unchanged, expected, matches_save):
    """Common wire status after the caller has independently authenticated its context."""
    current = (draft.draft_version, current_fingerprint)
    status = "superseded"
    if current == (expected.draft_version, expected.tour_fingerprint):
        status = "not_saved"
    elif unchanged and draft.draft_version == expected.draft_version + 1:
        if matches_save():
            status = "saved"
    return {
        "schema_version": "calendar_tour_save_status.v1",
        "status": status,
        "run_id": run_id,
        "branch_id": branch_id,
        "expected_draft_version": expected.draft_version,
        "expected_calendar_tour_fingerprint": expected.tour_fingerprint,
        "draft_version": draft.draft_version,
        "saved_head_revision_id": revision.revision_id if status == "saved" else None,
        "tour_fingerprint": current_fingerprint,
    }


def _save_context(service, session, run_id, branch_id):
    # Reuse the same authenticated contexts as Inspect, without building its
    # edition and player projections. The status and its evidence share a read snapshot.
    if isinstance(service, NativeForkRuntimeService):
        _, _, revision, draft, signed, current, _, _ = service._context(session, run_id, branch_id)
        unchanged = current == signed and draft.status == "clean"
        return revision, draft, tour_fingerprint(current, draft.draft_version), unchanged

    context, current, signed = service._context(session, run_id, branch_id)
    _, revision_state, _, _, checkpoint, saved_checkpoint, _ = context
    same_tour = current is not None and current == signed
    return (
        revision_state.saved_revision,
        revision_state.working_draft,
        current.fingerprint if current is not None else None,
        same_tour and checkpoint == saved_checkpoint,
    )


def _matches_save(session, revision, draft, expected):
    summary = revision.change_summary
    if revision.kind == "native_fork_save":
        # Verify the request's fingerprint before Save advanced the draft version.
        return native_save_summary_matches(revision, expected)
    elif revision.kind == "calendar_tour_authority":
        recorded = (_audited_draft_version(session, revision, draft), summary.get("tour_fingerprint"))
    else:
        return False
    return recorded == (expected.draft_version, expected.tour_fingerprint)


def native_save_summary_matches(revision, expected):
    if revision.kind != "native_fork_save":
        return False
    summary = revision.change_summary
    return (summary.get("input_draft_version"), summary.get("input_tour_fingerprint")) == (
        expected.draft_version, expected.tour_fingerprint)


def _audited_draft_version(session, revision, draft):
    rows = session.scalars(
        select(BranchRevisionAuditEventModel.payload_json)
        .where(
            BranchRevisionAuditEventModel.run_id == revision.run_id,
            BranchRevisionAuditEventModel.branch_id == revision.branch_id,
            BranchRevisionAuditEventModel.saved_revision_id == revision.revision_id,
            BranchRevisionAuditEventModel.event_kind == SAVED_REVISION_AUDIT_EVENT_KIND,
        )
        .limit(2)
    ).all()
    if len(rows) != 1:
        return None
    audit = json.loads(rows[0])
    if not isinstance(audit, dict):
        return None
    binding = (audit.get("draft_id"), audit.get("base_saved_revision_id"))
    if binding != (draft.draft_id, revision.parent_revision_id):
        return None
    version = audit.get("saved_draft_version")
    return version if type(version) is int else None
