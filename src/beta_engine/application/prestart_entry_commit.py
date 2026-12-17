"""Atomic prestart validation with strictly read-only retries."""

from beta_engine.infrastructure.db.run_entry_decision_slots import RunEntryDecisionSlotStore
from beta_engine.infrastructure.db.run_package_state import get_run_package_state
from beta_engine.infrastructure.db.tournament_application_submissions import (
    TournamentApplicationSubmissionStore,
)


def _calendar_metadata(saved, event):
    entity = next(
        e
        for e in saved.entities
        if e.entity_kind == "calendar.event.v1" and e.source_entity_id == event
    )
    metadata = [
        e
        for e in saved.entities
        if e.source_package_id == entity.source_package_id
        and e.entity_kind == "calendar.metadata.v1"
    ]
    if len(metadata) != 1:
        raise ValueError("Historical Entry needs its Calendar metadata")
    return metadata[0]


def _audited_row(saved, resolved, *, retry):
    row = _calendar_metadata(saved, resolved.slot.decisions[0].event_id)
    audit = row.payload.get("prestart_validations", {})
    if not isinstance(audit, dict):
        raise ValueError("Inconsistent historical slot audit")
    key = resolved.slot.fingerprint
    if key in audit:
        if retry and audit[key] == resolved.fingerprint:
            return row
        raise ValueError("Inconsistent historical slot audit")
    payload = {**row.payload, "prestart_validations": {**audit, key: resolved.fingerprint}}
    return row.model_copy(update={"payload": payload, "provenance": "manual"})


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
    updated = _audited_row(saved, resolved, retry=True)
    entities = tuple(
        updated if row.run_local_id == updated.run_local_id else row for row in saved.entities
    )
    return saved.model_copy(update={"entities": entities})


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
