"""Bounded component checks on one archived FAX v5 W3. No new sporting decisions are installed."""

from dataclasses import replace

from beta_engine.application.fax_opening_history import window_choices
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.core import DeterministicRng
from beta_engine.domain.entries import EntryEngine, EntryTarget, EntryTuningConfig
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.players.calendar_native_health_transition import advance_native_health_week
from beta_engine.domain.players.prospect_sporting_profile import materialize_prospect_sporting_profile
from beta_engine.domain.players.turn_pro import opening_turn_pro_tie_break_token, turn_pro_tie_break_token
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.experiment_gen2.fax_regular_sources import active_roster, reviewed_week, sources
from beta_engine.experiment_gen2.fax_week_two import HISTORY
from tools.gen2_identity_witness import points, score
from tools.phase5_seed_contract import digest, experiment_ids, model


def reject(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError("Invalid input accepted")


def entry_probe(rt):
    life, _ = rt._native_inputs()
    packages, entities, plans = sources(rt)
    events = [entities[eid][1] for eid in reviewed_week(plans, life.week)["main_open"]]
    roster = active_roster(rt, packages, life)
    version, = [v for v in packages.package_versions if v.package_id == HISTORY]
    tuning = EntryTuningConfig.model_validate(version.provenance["tuning"])
    countries = WorldPackageRunAdapter.project_countries(
        packages, package_id=rt.world.world_package_id
    ).countries

    def choose(seed, order):
        engine = EntryEngine(DeterministicRng(seed), tuning)
        rows = window_choices(
            rt.world, life, roster, {c.code: c for c in countries}, order, engine, life.week,
            EntryTarget.MAIN, set(), check_retirement=True,
        )
        return {p.player_id: pick.event_id for p, pick, _ in rows}

    seed = rt.world.bootstrap_seed
    first = choose(seed, events)
    assert first and first == choose(seed, list(reversed(events)))
    other = choose(seed + 1, events)
    different = sum(first.get(pid) != other.get(pid) for pid in first.keys() | other.keys())
    assert different > 0
    return dict(events=len(events), decisions=len(first), reversed_events_equal=True,
                seed_change_different_choices=different, selection=digest(first))


def ranking_probe(side, scopes, scenario):
    # A deliberately tied cohort, NOT the published FAX order.
    current = side.life.week
    ids = [p.player_id for p in side.life.players if p.tour_entry_week is not None][:32]
    assert len(ids) == 32

    def tied(scope, candidate, opening):
        run, branch = experiment_ids(scope, scenario, candidate)

        def token(pid):
            if opening:
                return opening_turn_pro_tie_break_token(run_id=run, player_id=pid)
            return turn_pro_tie_break_token(run_id=run, branch_id=branch, player_id=pid)

        players = tuple(CalendarRankingPlayer(
            player_id=pid, tie_break_token=token(pid),
            tour_entry_week=CalendarRankingWeek(season_index=0, week=1),
        ) for pid in ids)
        ranking = calculate_calendar_official_ranking(
            run_id=scope.run, branch_id=scope.branch, run_calendar=current.calendar,
            week=CalendarRankingWeek(season_index=0, week=current.week),
            policy=OfficialRankingPolicy(policy_id="diagnostic-tie"), players=players, results=(),
        )
        assert len(ranking.rows) == 32 and not any(row.points for row in ranking.rows)
        return [r.player_id for r in ranking.rows]

    def count(candidate, opening):
        baseline = tied(scopes["reference"], candidate, opening)
        return {name: sum(x != y for x, y in zip(baseline, tied(scope, candidate, opening), strict=True))
                for name, scope in scopes.items()}

    result = {
        "legacy_opening": count(False, True), "legacy_weekly": count(False, False),
        "candidate_opening": count(True, True), "candidate_weekly": count(True, False),
    }
    assert not result["legacy_opening"]["fork"] and result["legacy_opening"]["other_run"]
    assert result["legacy_weekly"]["fork"] and result["legacy_weekly"]["other_run"]
    assert not any(result["candidate_weekly"].values()) and not any(result["candidate_opening"].values())
    return result


def draw_probe(side):
    edition, = side.slots[0].authorities
    draw = edition.draw
    facts = edition.canonical_binding.draw_input

    def rebuild(seed=None):
        return TournamentDrawAuthorityBuilder.build(
            draw_input=facts, command_id="phase5-different-command",
            algorithm_version=draw.algorithm_version, draw_seed_override=seed,
        )

    def slots(value):
        return [value.main, value.qualification, *value.qualification_sections]

    other = rebuild()
    assert slots(draw) == slots(other) and draw.fingerprint != other.fingerprint
    assert slots(draw) != slots(rebuild(facts.draw_seed + 1))
    return dict(command_only_same_brackets=True, changed_seed_different_brackets=True)


def match_probe(side):
    match = side.slots[0].accepted[0]
    healthy = match.effective_health

    def play(seed, anchor, health):
        return MatchEngine(DeterministicRng(seed)).simulate(
            match.input_context, log_anchor_hash=anchor, effective_match_health=health,
        )

    base = play(match.seed, match.log_anchor_hash, healthy)
    assert model(base) == model(match.result)
    anchor = play(match.seed, digest("different-log-origin"), healthy)
    assert score(base) == score(anchor) and points(base) == points(anchor)
    assert digest(model(base)) != digest(model(anchor))
    reroll = play(match.seed + 1, match.log_anchor_hash, healthy)
    assert points(base) != points(reroll)
    swapped = EffectiveMatchHealthSnapshot(player_profiles=tuple(reversed(healthy.player_profiles)))
    reject(lambda: play(match.seed, match.log_anchor_hash, swapped))
    assert not healthy.numeric_effect_applied
    return dict(exact_replay=True, changed_anchor_equal_points=True, changed_anchor_different_log=True,
                changed_seed_different_points=True, health_order_rejected=True, numeric_health=False,
                rally_counts=[len(points(base)), len(points(reroll))])


def health_probe(side):
    def carry(next_life):
        return advance_native_health_week(
            previous_health=side.old_health, previous_lifecycle=side.life, next_lifecycle=next_life,
        )

    actual = carry(side.next_life)
    assert actual == side.new_health
    reject(lambda: carry(side.next_life.model_copy(update={"branch_id": "wrong-branch"})))
    reject(lambda: carry(side.next_life.model_copy(update={"predecessor_fingerprint": "0"*64})))
    return dict(exact_carry=True, players=len(actual.players), foreign_owner_rejected=True,
                stale_predecessor_rejected=True)


def arrival_probe(scenario):
    # One independent profile generator check, not an admission to the FAX cohort.
    def profile(plan, pid):
        return materialize_prospect_sporting_profile(
            player_id=pid, profile_seed=plan.address("arrival", "profile"),
            development_seed=plan.address("arrival", "development"),
            potential_seed=plan.address("arrival", "potential"),
        )

    mark = profile(scenario, "stable-athlete")
    assert mark == profile(replace(scenario, command_seed=scenario.command_seed + 1), "stable-athlete")
    changed = replace(scenario, family_seed=scenario.family_seed + 1)
    assert mark.attributes != profile(changed, "stable-athlete").attributes
    assert mark.attributes != profile(scenario, "other-athlete").attributes
    return dict(weekly_seed_does_not_reroll=True, family_seed_changes_profile=True,
                athlete_key_changes_profile=True)
