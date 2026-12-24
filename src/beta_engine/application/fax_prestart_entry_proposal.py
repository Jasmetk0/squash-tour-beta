"""Plan historical Entry evidence from authenticated FAX History, without writing."""

from dataclasses import dataclass

from beta_engine.application.automatic_entry_plan import plan_historical_entry_slot
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    HISTORY,
    following_plan,
    opening_events,
)
from beta_engine.application.prestart_entry_audit import audited_prestart_packages
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_lifecycle import CalendarPlayerLifecycleState
from beta_engine.domain.run_packages import RunPackageState
from beta_engine.domain.tournaments import (
    saved_application_validation_slots as saved_validations,
)
from beta_engine.domain.tournaments import saved_run_entry_decision_slots as saved_slots
from beta_engine.domain.tournaments import (
    saved_tournament_application_submissions as saved_submissions,
)
from beta_engine.domain.tournaments.application_validation_authority import (
    ResolvedApplicationValidationSlot,
)
from beta_engine.domain.tournaments.prestart_participation import (
    PARTICIPATION,
    participation_index,
)


@dataclass(frozen=True, slots=True)
class FaxPrestartEntryProposal:
    packages: RunPackageState
    resolutions: tuple[ResolvedApplicationValidationSlot, ...]
    components: dict[str, dict]


def _encode_component(rows, *, collection_key, codec):
    canonical = codec._canonical(rows)
    return {
        "fingerprint": codec._component_fingerprint(canonical),
        collection_key: [row.model_dump(mode="json") for row in canonical],
    }


def _entry_components(resolutions, scope):
    slots = tuple(result.slot for result in resolutions)
    batches = tuple(
        result.to_validated_entry_slot().to_submission_batch() for result in resolutions
    )
    submissions = tuple(
        submission
        for batch in batches
        if batch is not None
        for submission in batch.submissions
    )
    components = {
        saved_slots.RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY: _encode_component(
            slots, collection_key="slots", codec=saved_slots
        ),
        saved_validations.APPLICATION_VALIDATION_SLOT_COMPONENT_KEY: _encode_component(
            resolutions, collection_key="slots", codec=saved_validations
        ),
        saved_submissions.TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY: (
            _encode_component(
                submissions, collection_key="submissions", codec=saved_submissions
            )
        ),
    }
    # Keep stock readers as the final gate on encoded scope, IDs and layout.
    payload = {"content": components}
    saved_slots.load_saved_run_entry_decision_slots(payload, **scope)
    saved_validations.load_saved_application_validation_slots(payload, **scope)
    saved_submissions.load_saved_application_submissions(payload, **scope)
    return components


def _entry_positions(packages, lifecycle, clock):
    versions = packages.package_versions
    if len(versions) != 3 or {v.package_id for v in versions} != {
        "official_fax_world",
        CALENDAR,
        HISTORY,
    }:
        raise ValueError("Historical Entry needs the installed FAX History and timing")
    history = next(version for version in versions if version.package_id == HISTORY)
    if (
        history.provenance.get("population")
        != lifecycle.source_initial_world_fingerprint
    ):
        raise ValueError(
            "Historical Entry lifecycle differs from the original population"
        )
    metadata = [
        e
        for e in packages.entities
        if e.source_package_id == CALENDAR and e.entity_kind == "calendar.metadata.v1"
    ]
    if len(metadata) != 1 or "prestart_validations" in metadata[0].payload:
        raise ValueError("Historical Entry needs an unaudited Calendar")
    edition_ids = {
        event.event_id
        for event, _, _ in opening_events(
            packages, lifecycle.week, following=following_plan(packages)
        )
    }
    rows = [e for e in packages.entities if e.entity_kind == PARTICIPATION]
    if any(e.source_package_id != HISTORY for e in rows):
        raise ValueError("Historical Entry participation belongs to another Package")
    actions = participation_index(packages)
    if len(actions) != len(rows):
        raise ValueError("Historical Entry participation has a foreign owner")
    by_position = {}
    for action in actions.values():
        if action.event_id not in edition_ids or action.effective.calendar != clock:
            raise ValueError(
                "Historical Entry participation differs from the reviewed scope"
            )
        if action.action != "definitive_wc":
            key = (action.effective.ordinal, action.decision_slot_ordinal)
            by_position[key] = action.effective
    if not by_position:
        raise ValueError("Historical Entry has no recorded application decisions")
    # Same canonical (calendar ordinal, slot ordinal) order as stock capture.
    return tuple((week, key[1]) for key, week in sorted(by_position.items()))


def propose_fax_prestart_entry(
    packages: RunPackageState,
    lifecycle: CalendarPlayerLifecycleState,
    *,
    clock: RunCalendar,
) -> FaxPrestartEntryProposal:
    """Derive every recorded slot from already authenticated History and opening life.

    Not a signed command: the caller still owns source authentication, any
    future receipts, and Save/stock CAS. Wild Card authorities are not created.
    """
    scope = {"run_id": packages.run_id, "branch_id": packages.branch_id}
    if (
        (lifecycle.run_id, lifecycle.branch_id) != (packages.run_id, packages.branch_id)
        or clock != RunCalendar(61, 37, 2000, 50, schema_version="run_calendar.v1")
        or lifecycle.week.calendar != clock
        or lifecycle.week.ordinal != 0
        or lifecycle.policy.policy_id != "fax-opening-native.v1"
        or not lifecycle.policy.requires_turn_pro
    ):
        raise ValueError("Historical Entry needs the exact owned FAX opening lifecycle")
    positions: tuple[tuple[PrestartWeek, int], ...] = _entry_positions(
        packages, lifecycle, clock
    )
    state = packages
    resolutions = []
    for week, ordinal in positions:
        result = plan_historical_entry_slot(
            state,
            lifecycle,
            **scope,
            clock=clock,
            week=week,
            decision_slot_ordinal=ordinal,
        )
        state = audited_prestart_packages(state, result, retry=False)
        resolutions.append(result)
    complete = tuple(resolutions)
    return FaxPrestartEntryProposal(
        state.model_copy(deep=True), complete, _entry_components(complete, scope)
    )
