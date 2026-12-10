"""Resolve a lost Calendar Tour Save reply from its persisted evidence."""

from __future__ import annotations

import json

from sqlalchemy import select, text

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_fork_runtime_reducer import tour_fingerprint
from beta_engine.application.native_fork_runtime_service import NativeForkRuntimeService, is_native_fork
from beta_engine.domain.run_revisions import SAVED_REVISION_AUDIT_EVENT_KIND
from beta_engine.infrastructure.db.cyclic_gc import with_paused_cyclic_gc
from beta_engine.infrastructure.db.models import BranchRevisionAuditEventModel
from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope


@with_paused_cyclic_gc
def save_status(repository, *, run_id, branch_id, expected_draft_version, expected_calendar_tour_fingerprint):
    native_fork = is_native_fork(repository, run_id, branch_id)
    with repository._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN"))
        revision, draft, current_fingerprint = _save_context(
            repository, session, run_id, branch_id, native_fork=native_fork,
        )
        if draft.draft_version == expected_draft_version and current_fingerprint == expected_calendar_tour_fingerprint:
            status = "not_saved"
        elif (
            draft.status == "clean"
            and draft.draft_version == expected_draft_version + 1
            and _matches_save(session, revision, draft, expected_draft_version, expected_calendar_tour_fingerprint)
        ):
            status = "saved"
        else:
            status = "superseded"
        return {
            "schema_version": "calendar_tour_save_status.v1",
            "status": status,
            "run_id": run_id,
            "branch_id": branch_id,
            "expected_draft_version": expected_draft_version,
            "expected_calendar_tour_fingerprint": expected_calendar_tour_fingerprint,
            "draft_version": draft.draft_version,
            "saved_head_revision_id": revision.revision_id if status == "saved" else None,
            "tour_fingerprint": current_fingerprint,
        }


def _save_context(repository, session, run_id, branch_id, *, native_fork):
    # Reuse the same authenticated contexts as Inspect, without building its
    # edition and player projections. The status and its evidence share a read snapshot.
    if native_fork:
        _, _, revision, draft, _, current, _, _ = NativeForkRuntimeService(repository)._context(
            session, run_id, branch_id,
        )
        return revision, draft, tour_fingerprint(current, draft.draft_version)

    context, current, _ = CalendarTourService(repository)._context(session, run_id, branch_id)
    revision_state = context[1]
    return (
        revision_state.saved_revision,
        revision_state.working_draft,
        current.fingerprint if current is not None else None,
    )


def _matches_save(session, revision, draft, expected_version, expected_fingerprint):
    summary = revision.change_summary
    if revision.kind == "native_fork_save":
        # The fork fingerprint includes the draft version. The immutable Save
        # summary records the input fingerprint before the version advanced.
        return (
            summary.get("input_draft_version") == expected_version
            and summary.get("input_tour_fingerprint") == expected_fingerprint
        )

    if revision.kind != "calendar_tour_authority" or summary.get("tour_fingerprint") != expected_fingerprint:
        return False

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
        return False
    audit = json.loads(rows[0])
    return (
        isinstance(audit, dict)
        and audit.get("draft_id") == draft.draft_id
        and audit.get("base_saved_revision_id") == revision.parent_revision_id
        and audit.get("saved_draft_version") == expected_version
    )
