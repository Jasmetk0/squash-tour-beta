"""Resolve a complete Entry slot against recorded sources inside the driver's transaction."""

from pydantic import Field

from beta_engine.application.automatic_entry_plan import (
    POLICY as POLICY,
    _CurrentAuthority,
    _build_historical_authority,
    _edition as _edition,
    _resolve_slot,
    current_context as current_context,
    stable_application_identity as stable_application_identity,
)
from beta_engine.application.run_calendar_read_authority import (
    resolve_saved_run_calendar,
)
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.prestart_history import Digest
from beta_engine.domain.rankings.official import FrozenInput, RankingWeek
from beta_engine.infrastructure.db.player_lifecycle_state import (
    get_lifecycle,
    load_saved_lifecycle,
)
from beta_engine.infrastructure.db.run_entry_decision_slots import (
    RunEntryDecisionSlotStore,
)
from beta_engine.infrastructure.db.run_package_state import (
    get_run_package_state,
    load_saved_run_package_state,
)


class AutomaticSlotRequest(FrozenInput):
    run_id: str
    branch_id: str
    expected_week: PrestartWeek | RankingWeek
    decision_slot_ordinal: int = Field(ge=1)
    expected_revision_id: str = Field(min_length=1)


class AutomaticSlotCommit(AutomaticSlotRequest):
    expected_entry_slot_fingerprint: Digest
    expected_position_fingerprint: Digest
    expected_validation_fingerprint: Digest


def freeze_current_context(session, slot):
    scope = {"run_id": slot.run_id, "branch_id": slot.branch_id}
    packages = get_run_package_state(session, **scope)
    event_ids = {d.event_id for d in slot.decisions}
    if packages is None or not any(
        "entry_timing" in e.payload.get("event_level_overrides", {})
        for e in packages.entities
        if e.entity_kind == "calendar.event.v1" and e.source_entity_id in event_ids
    ):
        return slot
    life = get_lifecycle(session, week=slot.week, **scope)
    if life is None:
        raise ValueError("Missing Entry lifecycle")
    return slot.model_copy(
        update={"validation_context_fingerprint": current_context(slot, packages, life)}
    )


def _historical_authority(session, command, scope, packages, payload, clock):
    week = command.expected_week
    lives = load_saved_lifecycle(payload, **scope)
    if not lives or not lives[0].policy.requires_turn_pro or week.calendar != clock:
        raise ValueError(
            "Historical Entry requires the exact native v87 clock and policy"
        )
    life = lives[0]
    if get_lifecycle(session, week=life.week, **scope) != life:
        raise ValueError("Live opening identity differs from Saved authority")
    return _build_historical_authority(
        packages, life, week, command.decision_slot_ordinal
    )


def _current_authority(session, command, scope, packages, clock):
    week = command.expected_week
    slot = RunEntryDecisionSlotStore(session).get(
        **scope,
        week_ordinal=week.ordinal,
        decision_slot_ordinal=command.decision_slot_ordinal,
    )
    life = get_lifecycle(session, week=week, **scope)
    if (
        not slot
        or not life
        or slot.validation_context_fingerprint
        != current_context(slot, packages, life)
    ):
        raise ValueError("Missing or stale frozen window and lifecycle evidence")
    if get_run_package_state(session, **scope) != packages:
        raise ValueError("Working Calendar differs from Saved authority")
    current = RunWeekPosition(
        calendar=clock, season_index=week.season_index, week=week.week
    )
    return _CurrentAuthority(slot, life, current)


def _load_slot_authority(session, command, scope):
    payloads = []
    clock = resolve_saved_run_calendar(session, **scope, _verified_payload_out=payloads)
    if not payloads:
        raise ValueError("Automatic Entry requires a Saved revision")
    payload = payloads[0]
    packages = load_saved_run_package_state(payload, **scope)
    if not packages:
        raise ValueError("Missing Saved Calendar authority")
    week = command.expected_week
    if isinstance(week, PrestartWeek):
        authority = _historical_authority(session, command, scope, packages, payload, clock)
    else:
        authority = _current_authority(session, command, scope, packages, clock)
    return authority, packages, clock


def resolve_automatic_slot(session, command):
    scope = {"run_id": command.run_id, "branch_id": command.branch_id}
    authority, packages, clock = _load_slot_authority(session, command, scope)
    week = command.expected_week
    return _resolve_slot(authority, packages, clock, scope, week), packages
