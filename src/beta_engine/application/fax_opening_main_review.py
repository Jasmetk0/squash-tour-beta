"""Join the final historical Main slot to verified live Official publications."""

from beta_engine.application.fax_first_live_qualification import _saved_inputs
from beta_engine.application.fax_opening_history import (
    OPENING_MAIN,
    confirmed_opening_mains,
)
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import ranking_week
from beta_engine.infrastructure.db.application_validation_slots import (
    load_saved_application_validation_slots,
)
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.tournament_application_submissions import (
    load_saved_application_submissions,
)


def exact_entry_publication(signed, position: RunWeekPosition):
    """Select by the closing week, even when later rankings already exist."""

    if (
        not isinstance(position, RunWeekPosition)
        or position.calendar != signed.week.calendar
        or position.ordinal > signed.week.ordinal
    ):
        raise ValueError("Entry publication must be available on this Tour clock")
    matches = [r for r in signed.rankings if r.week == ranking_week(position)]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous exact Official publication")
    snapshot, = matches
    if (
        (snapshot.run_id, snapshot.branch_id) != (signed.run_id, signed.branch_id)
        or snapshot.run_calendar != position.calendar.to_metadata()
    ):
        raise ValueError("Foreign Official Entry publication")
    return snapshot


def _verified_main_submissions(slot, submissions):
    """Compare every field, including the original week, token and validation source."""
    batch = slot.to_validated_entry_slot().to_submission_batch()
    if batch is None:
        raise ValueError("Missing simultaneous YW36 submissions")
    expected = [s for s in batch.submissions if s.entry_window == "main"]
    historical = [s for s in submissions if s.event_id in OPENING_MAIN]
    if (
        len(historical) != len({s.player_id for s in historical})
        or sorted(historical, key=lambda a: a.application_id)
        != sorted(expected, key=lambda a: a.application_id)
    ):
        raise ValueError("Opening Main differs from original simultaneous submissions")
    return historical


def review_opening_mains(repository, *, run_id, branch_id, expected_revision_id):
    """Admin-only read from one verified, unplayed native W1. No command authority."""

    scope = {"run_id": run_id, "branch_id": branch_id}
    payload, _, signed = _saved_inputs(repository, scope, expected_revision_id)
    packages = load_saved_run_package_state(payload, **scope)
    return opening_main_evidence(payload, packages, signed, expected_revision_id)


def _reviewed_yw36(payload, scope):
    slots = load_saved_application_validation_slots(payload, **scope) or ()
    final = [s for s in slots if s.slot.week.ordinal == -1]
    if len(final) != 1 or final[0].slot.decision_slot_ordinal != 1:
        raise ValueError("Expected one simultaneous YW36 Entry slot")
    slot = final[0]
    required = {("FAX-ACCEPT-WT-007", "qualification")}
    required.update((eid, "main") for eid in OPENING_MAIN[:2])
    verdicts = slot.validations
    if (
        {(v.event_id, v.entry_window) for v in verdicts} != required
        or any(v.outcome != "valid" for v in verdicts)
    ):
        raise ValueError("Unexpected YW36 Entry windows or validation outcomes")
    submissions = load_saved_application_submissions(payload, **scope) or ()
    historical = _verified_main_submissions(slot, submissions)
    return slot, historical


def _main_summary(eid, binding, play, signed, historical):
    dates = binding.timing.resolve(play)
    publication = dates["ranking_publication_week"]
    snapshot = None
    if publication.ordinal <= signed.week.ordinal:
        snapshot = exact_entry_publication(signed, publication)
    rows = [s for s in historical if s.event_id == eid]
    if bool(rows) != (eid in OPENING_MAIN[:2]):
        raise ValueError("Unexpected archived Main applications")
    return {
        "event_id": eid,
        "announcement_fingerprint": binding.announcement.fingerprint,
        "main_open": dates["main_open"].model_dump(mode="json"),
        "main_close": dates["main_close"].model_dump(mode="json"),
        "qualification": dates["qualification_open"].model_dump(mode="json"),
        "ranking_completed_week": dates["default_ranking_completed_week"].model_dump(mode="json"),
        "ranking_publication_week": publication.model_dump(mode="json"),
        "ranking_fingerprint": snapshot.fingerprint if snapshot is not None else None,
        "archived_main_count": len(rows),
        "archived_main_fingerprint": canonical_hash(sorted(s.fingerprint for s in rows)),
        "draw_week": binding.timing.draw.week,
        "play_week": play.week,
    }


def opening_main_evidence(payload, packages, signed, expected_revision_id):
    """Read the same immutable ledger at the opening position during full replay."""
    scope = {"run_id": signed.run_id, "branch_id": signed.branch_id}
    if signed.week.ordinal or signed.slot_cursor or signed.receipts or signed.editions:
        raise ValueError("Opening Main requires the original unplayed W1")
    bindings = confirmed_opening_mains(packages, signed.week.calendar)
    slot, historical = _reviewed_yw36(payload, scope)
    editions = [
        _main_summary(eid, binding, play, signed, historical)
        for eid, (binding, play) in bindings.items()
    ]
    report = {
        "schema_version": "fax_opening_main_review.v1",
        **scope, "saved_revision_id": expected_revision_id,
        "tour_fingerprint": signed.fingerprint,
        "historical_slot_fingerprint": slot.fingerprint,
        "historical_slot_count": len(slot.validations),
        "editions": editions,
    }
    return {**report, "review_fingerprint": canonical_hash(report)}
