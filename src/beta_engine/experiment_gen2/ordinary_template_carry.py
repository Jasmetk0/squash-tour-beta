"""Synthetic L5 opening, derived only from this immutable world and its dated template.

Legacy allocations take the first eligible IDs without replacement. A v8
notice supplies the exact synthetic applicants per archived slot. No player or ranking is imported from
another career. The v87 simulation must independently prove an earlier date.
"""
from collections import defaultdict

from beta_engine.application.automatic_entry_plan import plan_reviewed_entry_slot
from beta_engine.application.calendar_initial_world import derive_calendar_bootstrap_lifecycle
from beta_engine.application.fax_preseason import PreseasonSource, preseason_decisions
from beta_engine.application.native_entry_portfolio_slot import origin_submissions
from beta_engine.domain.calendar.prestart_week import PrestartWeek, entry_position
from beta_engine.domain.players.prestart_turn_pro import TURN_PRO, PrestartTurnPro
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_validation_authority import ResolvedApplicationValidationSlot
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryOpening, EntryPortfolioResult, EntryPreference, FrozenEntryPortfolio, PortfolioApplication,
    resolve_entry_portfolio,
)
from beta_engine.domain.tournaments.prestart_participation import (
    PARTICIPATION, HistoricalEntryReview, PrestartParticipation,
)


class _HistoricalPortfolio(FrozenEntryPortfolio):
    """Same decision contract on an original week outside the live clock."""

    week: PrestartWeek


class ArchivedMain(FrozenInput):
    resolutions: tuple[ResolvedApplicationValidationSlot, ...]
    commitments: tuple[EntryPortfolioResult, ...] = ()

    def origins(self):
        return {r.slot.decision_position: origin_submissions(r.slot.decision_position, r)
                for r in self.resolutions}

    def applications(self):
        statuses = {a.application_id: a.status for result in self.commitments for a in result.applications}
        # Technical labels only, in original slot order with a canonical tie break.
        # The live portfolio re-evaluates preferences at the first W1 decision.
        priorities = defaultdict(int)
        rows = []
        for _, group in sorted(self.origins().items()):
            for key in sorted(group):
                submission = group[key]
                pid = submission.player_id
                priorities[pid] += 1
                rows.append(PortfolioApplication(
                    edition_id=submission.event_id, player_id=pid, origin=submission.entry_window, priority=priorities[pid],
                    application_id=submission.application_id, origin_position=submission.decision_position,
                    status=statuses.get(submission.application_id, "provisional"),
                ))
        return tuple(sorted(rows, key=lambda a: a.key))

    @property
    def fingerprint(self):
        slots = [r.fingerprint for r in self.resolutions]
        if self.commitments:
            return canonical_hash({
                "schema": "archived_final_commitment.v1", "slots": slots,
                "results": [r.model_dump(mode="json") for r in self.commitments],
                "priorities": [[a.application_id, a.priority] for a in self.applications()],
            })
        if len({v.event_id for r in self.resolutions for v in r.validations}) == 1:
            return canonical_hash(slots)  # Existing single-Edition roots.
        return canonical_hash({
            "schema": "joint_archived_main.v1", "slots": slots,
            "priorities": [[a.application_id, a.priority] for a in self.applications()],
        })


def has_archived_main(spec):
    notice = getattr(spec, "opening_notice", None)
    return bool(notice and notice.archived_main)


def archived_specs(pilot):
    return tuple(spec for spec in pilot.editions if has_archived_main(spec))


def _dated_record(world, life, source, player, active_player, before):
    evidence = world.initial_turn_pro
    decisions = preseason_decisions(
        source, players=(player,), model=evidence.model, bootstrap=evidence.sporting_bootstrap_policy,
    )
    if not decisions or decisions[0].effective_week.ordinal >= before:
        return None
    decision, = decisions
    return PrestartTurnPro(
        schema_version=TURN_PRO, run_id=world.run_id, branch_id=world.branch_id,
        record_id="pro-" + player.player_id, effective=decision.effective_week,
        provenance="Synthetic dated v87 decision on the original Run clock",
        source_fingerprint=decision.fingerprint, decision=decision,
        generation_fingerprint=active_player.source_generation_fingerprint,
        lifecycle_policy=life.policy, model=evidence.model, seed=evidence.seed,
    )


def _preseason_source(world, life):
    evidence = world.initial_turn_pro
    if not evidence or not evidence.sporting_bootstrap_policy:
        raise ValueError("OPENING_DATED_TURN_PRO_REQUIRED")
    # Use the signed lifecycle stream. Older worlds keep the original call.
    stream = getattr(life, "sport_rng", None)
    options = {} if stream is None else {"sport_rng": stream}
    return PreseasonSource(world.run_id, world.branch_id, world.run_calendar, evidence.seed, **options)


def _active_roster(life, ranked, applicants):
    active = {p.player_id: p for p in life.players
              if p.status == "active" and getattr(p, "tour_entry_week", None) == life.week}
    if not ranked.issubset(active):
        raise ValueError("OPENING_HISTORICAL_RANKING_ROSTER")
    if not applicants.issubset(active):
        raise ValueError("OPENING_SLOT_ROSTER_INELIGIBLE")
    return active


def _missing_records(remaining, applicants):
    if remaining.intersection(applicants):
        raise ValueError("OPENING_SLOT_ROSTER_INELIGIBLE")
    if remaining:
        raise ValueError("OPENING_HISTORICAL_RANKING_ROSTER")
    raise ValueError("OPENING_DATED_PROFESSIONALS_INSUFFICIENT")


def _dated_professionals(world, life, before, count, *, ranked=(), applicants=()):
    source = _preseason_source(world, life)
    ranked, applicants = set(ranked), set(applicants)
    active = _active_roster(life, ranked, applicants)
    remaining = ranked | applicants
    records = {}
    # Fill the original ordered prefix first. Afterwards reconstruct only
    # identities demanded by a prior publication or a named application.
    candidates = (p for p in world.players if p.player_id in active)
    for player in sorted(candidates, key=lambda p: p.player_id):
        pid = player.player_id
        if len(records) >= count and pid not in remaining:
            continue
        record = _dated_record(world, life, source, player, active[pid], before)
        if record is None:
            continue
        records[pid] = record
        remaining.discard(pid)
        if len(records) >= count and not remaining:
            return records
    _missing_records(remaining, applicants)


def _application(review, pro, group, *, joint, window):
    notice = review.binding.announcement
    pid = pro.decision.player_id
    effective = entry_position(review.play.calendar, group.week_ordinal)
    known = review.binding.public_at(effective, play=review.play)["ranking"]
    identity = canonical_hash([notice.event_id, pid]) if joint else pid
    label = "Main" if window == "main" else "Qualification"
    return PrestartParticipation(
        schema_version=PARTICIPATION, run_id=notice.run_id, branch_id=notice.branch_id,
        event_id=notice.event_id, player_id=pid, action=window, record_id=f"{window}-{identity}",
        effective=effective,
        decision_slot_ordinal=group.slot, provenance=f"Synthetic reviewed {label} application",
        source_fingerprint=canonical_hash([notice.fingerprint, group.model_dump(mode="json"), pid]),
        announcement_fingerprint=notice.fingerprint,
        known_publication_fingerprint=canonical_hash(known) if known is not None else None,
        generation_fingerprint=pro.generation_fingerprint,
        policy_fingerprint=canonical_hash(review.lifecycle.policy.model_dump(mode="json")),
    )


def _slot_players(group, roster, pros):
    if group.player_ids is None:
        return (next(roster) for _ in range(group.count))
    return (pros[pid] for pid in group.player_ids)


def _joint_actions(specs, reviews, pros):
    slots = defaultdict(list)
    for spec in specs:
        # The same eligible player may apply to several events, once per event.
        roster = iter(pros.values())
        review = reviews[spec.edition_id]
        notice = spec.opening_notice
        for window, groups in (("main", notice.archived_main), ("qualification", notice.archived_qualification)):
            for group in groups:
                batch = slots[group.week_ordinal, group.slot]
                batch.extend(_application(review, player, group, joint=len(specs) > 1, window=window)
                             for player in _slot_players(group, roster, pros))
    return slots


def _require_ranked_professionals(specs, pros):
    for spec in specs:
        prior = spec.opening_notice.prior
        if prior and any(row.player_id not in pros or pros[row.player_id].effective.ordinal > prior.completed_through.ordinal
                         for row in prior.rows):
            raise ValueError("OPENING_HISTORICAL_RANKING_ROSTER")


def _resolve_archived_slots(slots, reviews, pros):
    resolutions = []
    for position in sorted(slots):
        actions = slots[position]
        owners = {action.event_id: reviews[action.event_id] for action in actions}
        resolved = plan_reviewed_entry_slot(owners, actions, pros)
        if any(v.outcome != "valid" for v in resolved.validations):
            raise ValueError("OPENING_INVALID_SUBMISSION")
        resolutions.append(resolved)
    return ArchivedMain(resolutions=tuple(resolutions))


def _archive_roster(world, life, specs):
    groups = [s.opening_notice.archived_slots for s in specs]
    before = min(rows[0].week_ordinal for rows in groups)
    count = max(sum(g.count for g in rows) for rows in groups)
    # The publication may also rank players who never applied to Main.
    # Appending additional professionals leaves the allocation prefix unchanged.
    ranked = {r.player_id for s in specs if s.opening_notice.prior for r in s.opening_notice.prior.rows}
    applicants = {pid for rows in groups for slot in rows for pid in slot.player_ids or ()}
    return _dated_professionals(world, life, before, count, ranked=ranked, applicants=applicants)


def reconstruct_main(world, specs):
    life = derive_calendar_bootstrap_lifecycle(world)
    reviews = {spec.edition_id: HistoricalEntryReview(spec.bound_notice(life), spec.first_play, life)
               for spec in specs}
    pros = _archive_roster(world, life, specs)
    _require_ranked_professionals(specs, pros)
    slots = _joint_actions(specs, reviews, pros)
    archive = _resolve_archived_slots(slots, reviews, pros)
    closing = sorted((s for s in specs if s.opening_notice.commitment), key=lambda s: s.edition_id)
    if not closing:
        return archive
    applications = archive.applications()
    results = tuple(_resolve_commitment(life, s, applications) for s in closing)
    return archive.model_copy(update={"commitments": results})


def _resolve_commitment(life, spec, applications):
    # Reuse the same portfolio resolver as a live slot. Only already validated
    # applications for this Edition can be retained or withdrawn at the cut.
    source = spec.opening_notice.commitment
    eid = spec.edition_id
    rows = tuple(a for a in applications if a.edition_id == eid)
    ordered = sorted(rows, key=lambda a: (a.origin_position, a.player_id))
    frozen = _HistoricalPortfolio(
        run_id=life.run_id, branch_id=life.branch_id, week=source.effective, slot=source.slot,
        openings=(EntryOpening(edition_id=eid, window="qualification", final_commitment=True,
                               source_fingerprint=spec.fingerprint),),
        eligible=tuple(a.key for a in rows), applications=rows,
    )
    choices = tuple(EntryPreference(
        player_id=a.player_id, edition_id=eid, interested=decision == "retain", score=0.0,
        evidence=canonical_hash([source.source_fingerprint, frozen.position, a.application_id, decision]),
    ) for a, decision in zip(ordered, source.decisions, strict=True))
    result = resolve_entry_portfolio(frozen, choices)
    if any(a.status == "provisional" for a in result.applications):
        raise ValueError("OPENING_COMMITMENT_INCOMPLETE")
    return result
