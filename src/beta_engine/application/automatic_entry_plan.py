"""Plan an automatic Entry slot from already authenticated immutable inputs."""

import json
from dataclasses import dataclass
from typing import ClassVar

from beta_engine.application.prestart_entry_timing import planned_opening
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.rankings.official import RankingWeek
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
    require_distinct_slot_actions,
)
from beta_engine.domain.tournaments.run_entry_decision_slot import (
    EntryDecisionEvidence,
    RunEntryDecisionSlotAuthority,
)


POLICY = "automatic_entry_validation.v1"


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
    require_distinct_slot_actions(actions)
    return actions


def _historical_slot(packages, lifecycle, week, ordinal):
    actions = _historical_actions(packages, week, ordinal)
    return _slot_for_actions(packages, lifecycle, week, ordinal, actions)


def _slot_for_actions(owner, lifecycle, week, ordinal, actions):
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
        run_id=owner.run_id,
        branch_id=owner.branch_id,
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


def _archived_source(packages, entity, play, life, *, opening=None):
    from beta_engine.application.fax_opening_history import archived_main_binding

    source = archived_main_binding(packages, entity, play, life)
    plan = planned_opening(packages, entity, play)
    if opening is not None:
        if source is not None or plan is not None or opening.play != play:
            raise ValueError("OPENING_COMPETING_TIMING")
        return opening.binding
    if source is None:
        source = confirmed_binding(packages, entity, play)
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
    opening_reviews: dict[str, HistoricalEntryReview] | None = None
    prestart: ClassVar[bool] = True

    def edition(self, packages, event_id, clock):
        entity, play = _edition(packages, event_id, clock)
        review = self.opening_reviews.get(event_id) if self.opening_reviews else None
        source = _archived_source(packages, entity, play, self.life, opening=review)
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
    prestart: ClassVar[bool] = False

    def edition(self, packages, event_id, clock):
        entity, play = _edition(packages, event_id, clock)
        source = _current_source(entity, play, clock)
        return entity.content_fingerprint, entry_window_at(source, self.current)

    def check_window(self, d, window, evidence):
        return d.target.lower() == window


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


def _build_historical_authority(packages, life, week, ordinal):
    from beta_engine.domain.tournaments.opening_template_package import opening_reviews_for_slot

    slot, actions = _historical_slot(packages, life, week, ordinal)
    pros = historical_professionals(packages)
    reviews = opening_reviews_for_slot(packages, life, actions.values())
    return _HistoricalAuthority(slot, life, actions, pros, reviews)


def plan_historical_entry_slot(
    packages,
    lifecycle,
    *,
    run_id: str,
    branch_id: str,
    week: PrestartWeek,
    decision_slot_ordinal: int,
    clock,
) -> ResolvedApplicationValidationSlot:
    """Reconstruct evidence from authenticated Package and opening lifecycle.

    This accepts no Saved envelope, grants no authority, and does not commit.
    Use the original commit adapter for Saved/Live equality and revision CAS.
    Submissions derive through the existing validated slot contract.
    """
    if (packages.run_id, packages.branch_id) != (run_id, branch_id) or (
        lifecycle.run_id, lifecycle.branch_id
    ) != (run_id, branch_id):
        raise ValueError("Historical Entry authority scope mismatch")
    if (
        not isinstance(week, PrestartWeek)
        or week.calendar != clock
        or lifecycle.week.calendar != clock
        or lifecycle.week.ordinal != 0
        or not lifecycle.policy.requires_turn_pro
    ):
        raise ValueError("Historical Entry requires the exact native v87 clock and policy")
    authority = _build_historical_authority(
        packages, lifecycle, week, decision_slot_ordinal
    )
    scope = {"run_id": run_id, "branch_id": branch_id}
    return _resolve_slot(authority, packages, clock, scope, week)


def _resolve_slot(authority, packages, clock, scope, week):
    return _validate_slot(authority, scope, week, lambda eid: authority.edition(packages, eid, clock))


def plan_reviewed_main_slot(reviews, actions, professionals):
    """Retain the Main-only contract for existing package callers."""
    if any(row.action != "main" for row in actions):
        raise ValueError("OPENING_HISTORICAL_SLOT_MISMATCH")
    return plan_reviewed_entry_slot(reviews, actions, professionals)


def plan_reviewed_entry_slot(reviews, actions, professionals):
    """Validate an original slot against each Edition's own historical window."""
    require_distinct_slot_actions(actions)
    actions = sorted(actions, key=lambda a: (a.event_id, a.player_id))
    if {a.event_id for a in actions} != set(reviews):
        raise ValueError("OPENING_HISTORICAL_EDITION_MISMATCH")
    life = reviews[actions[0].event_id].lifecycle
    week, ordinal = actions[0].effective, actions[0].decision_slot_ordinal
    if life.week.ordinal != 0 or any(
        (row.effective, row.decision_slot_ordinal) != (week, ordinal) or row.action not in ("main", "qualification")
        for row in actions
    ):
        raise ValueError("OPENING_HISTORICAL_SLOT_MISMATCH")
    editions = {}
    for eid, review in reviews.items():
        notice = review.binding.announcement
        if review.lifecycle is not life or notice.event_id != eid:
            raise ValueError("OPENING_HISTORICAL_EDITION_MISMATCH")
        editions[eid] = (notice.edition_version, review)
    slot, records = _slot_for_actions(life, life, week, ordinal, actions)
    authority = _HistoricalAuthority(slot, life, records, professionals)
    scope = {"run_id": life.run_id, "branch_id": life.branch_id}
    return _validate_slot(authority, scope, week, editions.__getitem__)


def _validate_slot(authority, scope, week, edition_for):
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
            editions[d.event_id] = edition_for(d.event_id)
        validations.append(batch.validate(d, player, editions[d.event_id]))
    return ResolvedApplicationValidationSlot(
        slot=slot, validations=tuple(validations)
    )
