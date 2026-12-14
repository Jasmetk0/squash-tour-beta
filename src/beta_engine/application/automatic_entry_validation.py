"""Resolve a complete Entry slot against recorded sources inside the driver's transaction."""

import json
from dataclasses import dataclass

from pydantic import Field

from beta_engine.application.prestart_entry_timing import planned_opening
from beta_engine.application.run_calendar_read_authority import (
    resolve_saved_run_calendar,
)
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.prestart_history import Digest
from beta_engine.domain.rankings.official import FrozenInput, RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.simulation_slots import fingerprint
from beta_engine.domain.tournaments.application_validation_authority import (
    ResolvedApplicationValidationSlot,
    TournamentApplicationValidationAuthority,
)
from beta_engine.domain.tournaments.edition_entry_timing import (
    PrestartEntryTiming,
    entry_window_at,
    parse_entry_timing,
    resolve_entry_timing,
)
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding
from beta_engine.domain.tournaments.prestart_participation import (
    HistoricalEntryReview,
    OutsideEntryWindow,
    participation_index,
)
from beta_engine.domain.tournaments.run_entry_decision_slot import (
    EntryDecisionEvidence,
    RunEntryDecisionSlotAuthority,
)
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

POLICY = "automatic_entry_validation.v1"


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


def stable_application_identity(slot, decision, *, slot_fingerprint=None):
    return fingerprint(
        {
            "run_id": slot.run_id,
            "branch_id": slot.branch_id,
            "week_ordinal": slot.week.ordinal,
            "decision_slot_ordinal": slot.decision_slot_ordinal,
            "source_slot_fingerprint": slot_fingerprint or slot.fingerprint,
            "event_id": decision.event_id,
            "player_id": decision.player_id,
            "source_decision_fingerprint": decision.source_decision_fingerprint,
        }
    )


def _require_distinct_actions(actions):
    error = "Missing or duplicate historical Entry decisions"
    if not actions:
        raise ValueError(error)
    if len({(a.event_id, a.player_id) for a in actions}) != len(actions):
        raise ValueError(error)
    if len({a.source_fingerprint for a in actions}) != len(actions):
        raise ValueError(error)


def _historical_actions(packages, week, ordinal):
    # The entire matching set is frozen in one hash-verified Saved revision.
    # An API client cannot select, omit or reschedule individual decisions.
    actions = sorted(
        (
            r
            for r in participation_index(packages).values()
            if r.action != "definitive_wc"
            and r.effective == week
            and r.decision_slot_ordinal == ordinal
        ),
        key=lambda r: (r.event_id, r.player_id),
    )
    _require_distinct_actions(actions)
    return actions


def _historical_slot(packages, lifecycle, week, ordinal):
    actions = _historical_actions(packages, week, ordinal)
    decisions = tuple(
        EntryDecisionEvidence(
            event_id=r.event_id,
            player_id=r.player_id,
            target=r.action.upper(),
            source_decision_fingerprint=r.source_fingerprint,
        )
        for r in actions
    )
    slot = RunEntryDecisionSlotAuthority(
        schema_version="run_entry_decision_slot_authority.v2",
        run_id=packages.run_id,
        branch_id=packages.branch_id,
        week=week,
        decision_slot_ordinal=ordinal,
        source_entry_batch_fingerprint=canonical_hash([a.fingerprint for a in actions]),
        source_application_decisions_fingerprint=fingerprint(
            [d.model_dump(mode="json") for d in decisions]
        ),
        source_active_players_fingerprint=lifecycle.fingerprint,
        decisions=decisions,
    )
    return slot, {(r.event_id, r.player_id): r for r in actions}


def _owned_event(packages, event_id):
    matches = [
        e for e in packages.entities
        if e.entity_kind == "calendar.event.v1" and e.source_entity_id == event_id
    ]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous Run-owned Edition")
    entity, = matches
    if entity.payload["event_id"] != event_id:
        raise ValueError("Entry decision differs from Edition identity")
    return entity


def _edition_position(payload, clock):
    year, following = map(int, str(payload["season"]).split("/"))
    if following != year + 1:
        raise ValueError("Invalid Entry season")
    return RunWeekPosition(
        calendar=clock,
        season_index=year - clock.start_year,
        week=payload["start_season_week"],
    )


def _edition(packages, event_id, clock):
    entity = _owned_event(packages, event_id)
    return entity, _edition_position(entity.payload, clock)


def current_context(slot, packages, lifecycle):
    event_ids = {d.event_id for d in slot.decisions}
    return canonical_hash(
        {
            "lifecycle": lifecycle.fingerprint,
            "editions": sorted(
                (e.source_entity_id, e.content_fingerprint)
                for e in packages.entities
                if e.entity_kind == "calendar.event.v1"
                and e.source_entity_id in event_ids
            ),
        }
    )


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


def _archived_source(packages, entity, play, life):
    from beta_engine.application.fax_opening_history import archived_main_binding

    source = archived_main_binding(packages, entity, play, life)
    if source is None:
        source = confirmed_binding(packages, entity, play)
    plan = planned_opening(packages, entity, play)
    if plan is not None and source.timing != plan:
        raise ValueError(
            "Frozen historical Entry differs from the reviewed schedule"
        )
    return source


def _current_source(entity, play, clock):
    timing = parse_entry_timing(
        entity.payload["event_level_overrides"]["entry_timing"]
    )
    if isinstance(timing, PrestartEntryTiming):
        raise ValueError("Historical windows require historical decisions")
    source = resolve_entry_timing(timing, play)
    notice = entity.payload["event_level_overrides"].get(
        "native_announcement_week"
    )
    if not notice:
        raise ValueError("Automatic Entry requires historical notice")
    announcement = RunWeekPosition.model_validate_json(json.dumps(notice))
    if (
        announcement.calendar != clock
        or announcement.ordinal + 1 > timing.main_open.ordinal
    ):
        raise ValueError(
            "Automatic Entry requires a full week of public notice"
        )
    return source


@dataclass(frozen=True)
class _HistoricalAuthority:
    slot: RunEntryDecisionSlotAuthority
    life: object
    actions: dict
    pros: dict
    prestart = True

    def edition(self, packages, event_id, clock):
        entity, play = _edition(packages, event_id, clock)
        source = _archived_source(packages, entity, play, self.life)
        return entity.content_fingerprint, HistoricalEntryReview(source, play, self.life)

    def check_window(self, d, review, evidence):
        action = self.actions[(d.event_id, d.player_id)]
        professional = self.pros.get(d.player_id)
        try:
            review.verify(action, professional)
        except OutsideEntryWindow:
            valid = False
        else:
            valid = True
        evidence.update(action=action.fingerprint, turn_pro=professional.fingerprint)
        return valid


@dataclass(frozen=True)
class _CurrentAuthority:
    slot: RunEntryDecisionSlotAuthority
    life: object
    current: RunWeekPosition
    prestart = False

    def edition(self, packages, event_id, clock):
        entity, play = _edition(packages, event_id, clock)
        source = _current_source(entity, play, clock)
        return entity.content_fingerprint, entry_window_at(source, self.current)

    def check_window(self, d, window, evidence):
        return d.target.lower() == window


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
    slot, actions = _historical_slot(
        packages, life, week, command.decision_slot_ordinal
    )
    pros = historical_professionals(packages)
    return _HistoricalAuthority(slot, life, actions, pros)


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


@dataclass(frozen=True)
class _ValidationBatch:
    authority: _HistoricalAuthority | _CurrentAuthority
    scope: dict
    week: PrestartWeek | RankingWeek
    slot_fp: str
    life_fp: str
    policy: str

    def validate(self, d, player, edition):
        edition_fp, source = edition
        window = "main" if d.target == "MAIN" else "qualification"
        reasons = []
        evidence = {"policy": self.policy, "lifecycle": self.life_fp, "edition": edition_fp}
        if not self.authority.check_window(d, source, evidence):
            reasons.append("outside_entry_window")
        if player.status != "active":
            reasons.append("player_inactive")
        slot = self.authority.slot
        stable = stable_application_identity(slot, d, slot_fingerprint=self.slot_fp)
        return TournamentApplicationValidationAuthority(
            schema_version="tournament_application_validation_authority.v2"
            if self.authority.prestart
            else "tournament_application_validation_authority.v1",
            validation_id=f"automatic:{stable}",
            application_id=f"application:{stable}",
            **self.scope,
            week=self.week,
            decision_slot_ordinal=slot.decision_slot_ordinal,
            source_slot_fingerprint=self.slot_fp,
            event_id=d.event_id,
            player_id=d.player_id,
            entry_window=window,
            source_decision_fingerprint=d.source_decision_fingerprint,
            outcome="invalid" if reasons else "valid",
            nr_tie_break_token=None if reasons else player.tie_break_token,
            validation_policy_id=POLICY,
            validation_policy_fingerprint=self.policy,
            reasons=tuple(sorted(reasons)),
            provenance=f"{POLICY} evidence={canonical_hash(evidence)}",
        )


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
    slot, life = authority.slot, authority.life
    identities = {p.player_id: p for p in life.players}
    policy = canonical_hash(
        {"validator": POLICY, "policy": life.policy.model_dump(mode="json")}
    )
    batch = _ValidationBatch(authority, scope, week, slot.fingerprint, life.fingerprint, policy)
    validations = []
    editions = {}
    for d in slot.decisions:
        player = identities.get(d.player_id)
        if player is None:
            raise ValueError("Frozen application has no matching lifecycle identity")
        if d.event_id not in editions:
            editions[d.event_id] = authority.edition(packages, d.event_id, clock)
        validations.append(batch.validate(d, player, editions[d.event_id]))
    return ResolvedApplicationValidationSlot(
        slot=slot, validations=tuple(validations)
    ), packages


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


def stage_audit(session, service, saved, draft, resolved):
    """Stage historical validation provenance so ordinary Working Draft Save captures its authorities."""
    event = resolved.slot.decisions[0].event_id
    row = _calendar_metadata(saved, event)
    audit = row.payload.get("prestart_validations", {})
    if not isinstance(audit, dict) or resolved.slot.fingerprint in audit:
        raise ValueError("Inconsistent historical slot audit")
    service._edit_entity_in_session(
        session,
        run_id=saved.run_id,
        branch_id=saved.branch_id,
        run_local_id=row.run_local_id,
        expected_state_fingerprint=saved.fingerprint,
        expected_draft_version=draft.draft_version,
        payload={
            **row.payload,
            "prestart_validations": {
                **audit,
                resolved.slot.fingerprint: resolved.fingerprint,
            },
        },
    )
