"""Atomic prestart validation with strictly read-only retries."""

from beta_engine.application.prestart_entry_audit import (
    _audited_row,
    audited_prestart_packages,
)
from beta_engine.infrastructure.db.run_entry_decision_slots import (
    RunEntryDecisionSlotStore,
)
from beta_engine.infrastructure.db.run_package_state import get_run_package_state
from beta_engine.infrastructure.db.tournament_application_submissions import (
    TournamentApplicationSubmissionStore,
)


def stage_audit(session, service, saved, draft, resolved):
    """Use the ordinary Working Draft write inside this validation transaction."""
    row = _audited_row(saved, resolved, retry=False)
    service._edit_entity_in_session(
        session,
        run_id=saved.run_id,
        branch_id=saved.branch_id,
        run_local_id=row.run_local_id,
        expected_state_fingerprint=saved.fingerprint,
        expected_draft_version=draft.draft_version,
        payload=row.payload,
    )


def _expected_packages(saved, resolved):
    # Before Save only this slot's audit edit may differ. After Save the
    # already recorded audit must match exactly, under the new Saved head.
    return audited_prestart_packages(saved, resolved, retry=True)


def _verify_retry(resolved, source, rows):
    if source != resolved.slot:
        raise ValueError("Historical Entry retry lacks its original decision slot")
    batch = resolved.to_validated_entry_slot().to_submission_batch()
    expected = () if batch is None else batch.submissions
    if rows != expected:
        raise ValueError("Historical Entry retry differs from its original submissions")
    return {"valid_submission_count": len(expected), "first_tour_entry_trigger_fingerprints": []}


def check_prestart_position(session, saved, resolved, existing):
    """A missing row is a conflict, never permission to repair an earlier commit."""
    slot = resolved.slot
    scope = {"run_id": slot.run_id, "branch_id": slot.branch_id}
    current = get_run_package_state(session, **scope)
    source = RunEntryDecisionSlotStore(session).validate_candidate(slot)
    rows = TournamentApplicationSubmissionStore(session).list_for_prestart_slot(
        **scope, week=slot.week, decision_slot_ordinal=slot.decision_slot_ordinal
    )
    if existing is None:
        if current != saved:
            raise ValueError("Unsaved historical Entry changes")
        if source is not None or rows:
            raise ValueError("Historical Entry has only partial authority")
        return None
    if current != _expected_packages(saved, resolved):
        raise ValueError("Historical Entry retry needs its exact staged or Saved audit")
    return _verify_retry(resolved, source, rows)
