"""Synthetic L5 opening, derived only from this immutable world and its dated template.

An explicit test allocation takes the first N eligible IDs per historical
slot, in order without replacement. No player or ranking is imported from
another career. The v87 simulation must independently prove an earlier date.
"""
from beta_engine.application.automatic_entry_plan import plan_reviewed_main_slot
from beta_engine.application.calendar_initial_world import derive_calendar_bootstrap_lifecycle
from beta_engine.application.fax_preseason import PreseasonSource, preseason_decisions
from beta_engine.application.native_entry_portfolio_slot import origin_submissions
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.players.prestart_turn_pro import TURN_PRO, PrestartTurnPro
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_validation_authority import ResolvedApplicationValidationSlot
from beta_engine.domain.tournaments.entry_portfolio import PortfolioApplication
from beta_engine.domain.tournaments.prestart_participation import (
    PARTICIPATION, HistoricalEntryReview, PrestartParticipation,
)


class ArchivedMain(FrozenInput):
    resolutions: tuple[ResolvedApplicationValidationSlot, ...]

    def origins(self):
        return {r.slot.decision_position: origin_submissions(r.slot.decision_position, r)
                for r in self.resolutions}

    def applications(self):
        rows = [PortfolioApplication(
            edition_id=s.event_id, player_id=s.player_id, origin="main", priority=1,
            application_id=s.application_id, origin_position=s.decision_position,
        ) for group in self.origins().values() for s in group.values()]
        return tuple(sorted(rows, key=lambda a: a.key))

    @property
    def fingerprint(self):
        return canonical_hash([r.fingerprint for r in self.resolutions])


def archived_spec(pilot):
    # EntryPortfolio rejects prestart priorities across multiple Editions.
    if len(pilot.editions) != 1:
        return None
    spec, = pilot.editions
    notice = getattr(spec, "opening_notice", None)
    return spec if notice is not None and notice.archived_main else None


def _dated_professionals(world, life, before, count):
    evidence = world.initial_turn_pro
    if not evidence or not evidence.sporting_bootstrap_policy:
        raise ValueError("OPENING_DATED_TURN_PRO_REQUIRED")
    active = {p.player_id: p for p in life.players
              if p.status == "active" and getattr(p, "tour_entry_week", None) == life.week}
    source = PreseasonSource(world.run_id, world.branch_id, world.run_calendar, evidence.seed)
    records = {}
    for player in sorted(world.players, key=lambda p: p.player_id):
        pid = player.player_id
        if pid not in active:
            continue
        decisions = preseason_decisions(
            source, players=(player,), model=evidence.model, bootstrap=evidence.sporting_bootstrap_policy,
        )
        if not decisions or decisions[0].effective_week.ordinal >= before:
            continue
        decision, = decisions
        records[pid] = PrestartTurnPro(
            schema_version=TURN_PRO, run_id=world.run_id, branch_id=world.branch_id,
            record_id="pro-" + pid, effective=decision.effective_week,
            provenance="Synthetic dated v87 decision on the original Run clock",
            source_fingerprint=decision.fingerprint, decision=decision,
            generation_fingerprint=active[pid].source_generation_fingerprint,
            lifecycle_policy=life.policy, model=evidence.model, seed=evidence.seed,
        )
        if len(records) == count:
            return records
    raise ValueError("OPENING_DATED_PROFESSIONALS_INSUFFICIENT")


def _application(review, pro, group):
    notice = review.binding.announcement
    pid = pro.decision.player_id
    return PrestartParticipation(
        schema_version=PARTICIPATION, run_id=notice.run_id, branch_id=notice.branch_id,
        event_id=notice.event_id, player_id=pid, action="main", record_id="main-" + pid,
        effective=entry_position(review.play.calendar, group.week_ordinal),
        decision_slot_ordinal=group.slot, provenance="Synthetic reviewed Main application",
        source_fingerprint=canonical_hash([notice.fingerprint, group.model_dump(mode="json"), pid]),
        announcement_fingerprint=notice.fingerprint, known_publication_fingerprint=None,
        generation_fingerprint=pro.generation_fingerprint,
        policy_fingerprint=canonical_hash(review.lifecycle.policy.model_dump(mode="json")),
    )


def reconstruct_main(world, spec):
    life = derive_calendar_bootstrap_lifecycle(world)
    review = HistoricalEntryReview(spec.bound_notice(life), spec.first_play, life)
    groups = spec.opening_notice.archived_main
    pros = _dated_professionals(world, life, groups[0].week_ordinal, sum(g.count for g in groups))
    roster = iter(pros.values())
    resolutions = []
    for group in groups:
        actions = tuple(_application(review, next(roster), group) for _ in range(group.count))
        resolved = plan_reviewed_main_slot(review, actions, pros)
        if any(v.outcome != "valid" for v in resolved.validations):
            raise ValueError("OPENING_INVALID_SUBMISSION")
        resolutions.append(resolved)
    return ArchivedMain(resolutions=tuple(resolutions))
