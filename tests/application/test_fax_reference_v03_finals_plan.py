"""Reviewed Finals component evidence; synthetic Race inputs, real MatchEngine games."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.application.fax_reference_v03_finals_plan import build_fax_v03_finals_plan
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.finals import (
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    WorldTourFinalsRaceResult,
    calculate_world_tour_finals_race,
)
from beta_engine.domain.matches import MatchContext, MatchEngine, MatchParticipantContext, RetirementRule
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_groups import NativeGroupDraw
from beta_engine.domain.tournaments.format_authority import TournamentGroupRulesPolicy, TournamentGroupSeedPlacement
from beta_engine.domain.tournaments.walkover_authority import TournamentWalkoverResult
from tests.domain.test_match_engine import _player

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]
DESIGN = json.loads(
    (Path(__file__).resolve().parents[1] / "support" / "fax_reference_season_v03.json").read_text(
        encoding="utf-8"
    )
)
CLOCK = RunCalendar.fax_default(start_year=1999, season_count=3)
ROSTER = tuple(f"P{i:02d}" for i in range(1, 13))
SEEDS = tuple(TournamentGroupSeedPlacement(seed_number=i, group_index=group, slot_index=slot)
              for i, group, slot in ((1, 1, 1), (2, 2, 1), (3, 1, 2), (4, 2, 2)))


def fp(value):
    return canonical_hash(value)


def at(week):
    return RankingWeek(season_index=1, week=week)


@pytest.fixture(scope="module")
def plan():
    return build_fax_v03_finals_plan(design=DESIGN, calendar=CLOCK, target_season_index=1)


@pytest.fixture(scope="module")
def race_evidence(plan):
    command = plan.race_command(run_id="run", branch_id="branch", command_id="race")
    config = WorldTourFinalsRaceConfiguration(
        run_id=command.run_id, branch_id=command.branch_id, finals_event_id=command.finals_event_id,
        target_season_index=command.target_season_index, best_n=command.best_n,
        eligible_categories=command.eligible_categories, cutoff_week=command.cutoff_week,
        cutoff_official_ranking_fingerprint=fp("synthetic-publication"),
        cutoff_transition_fingerprint=fp("synthetic-transition"),
        calendar_content_fingerprint=fp("synthetic-calendar"),
        adopted_by_command_id=command.command_id,
    )
    players = tuple(WorldTourFinalsRacePlayer(player_id=p, tie_break_token=f"tie-{p}") for p in ROSTER)
    regular = [(event, week) for event, week in plan.ordinary_terminal_weeks
               if event not in plan.direct_entry_event_ids][:16]
    results = []
    def award(event, week, player, points):
        return WorldTourFinalsRaceResult(
            run_id="run", branch_id="branch", edition_id=event, event_id=event,
            player_id=player, completed_week=at(week), race_points=points,
            source_award_fingerprint=fp((event, player)),
        )
    for event, week in regular:
        for i, player in enumerate(ROSTER[:10]):
            results.append(award(event, week, player, 1000 - i * 35))

    direct_winners = ("P12", "P12", "P04", "P11")
    sources = []
    # Deliberately synthetic upstream evidence at the canonical resolver boundary.
    # No claim of an authenticated Saved career or earned reference-season points.
    for event, winner in zip(plan.direct_entry_event_ids, direct_winners, strict=True):
        week = dict(plan.ordinary_terminal_weeks)[event]
        points = 5000 if event.endswith("-WC") else 4000
        results.append(award(event, week, winner, points))
        result = SimpleNamespace(
            run_id="run", branch_id="branch", event_id=event, completed_week=at(week),
            fingerprint=fp((event, winner, "result")), champion_player_id=winner,
        )
        sources.append(SimpleNamespace(
            binding=SimpleNamespace(
                run_id="run", branch_id="branch", event_id=event, completed_week=at(week),
                first_publication_week=at(week+1), expected_result_fingerprint=result.fingerprint,
            ),
            canonical_result=result,
        ))
    snapshot = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id="run", branch_id="branch", target_season_index=1, cutoff_week=config.cutoff_week,
        cutoff_official_ranking_fingerprint=config.cutoff_official_ranking_fingerprint,
        eligibility_fingerprint=config.eligibility_fingerprint, policy_id=config.policy_id,
        best_n=config.best_n, players=players, eligible_results=tuple(results),
    ))
    return config, snapshot, tuple(sources)


@pytest.fixture(scope="module")
def initial(plan, race_evidence):
    config, snapshot, sources = race_evidence
    selected = plan.select_initial_field(
        configuration=config, race=snapshot, sources=sources, command_id="select",
    )
    rules = TournamentGroupRulesPolicy(
        run_id="run", branch_id="branch", effective_from_season_index=0,
        default_match_best_of=5, adopted_by_command_id="season-rules",
    )
    return plan.prepare_initial_draw(
        selection=selected, rules=rules, seed_placements=SEEDS, command_id="draw", topology_seed=180,
    )


def test_reviewed_race_deduplicates_winners_and_seeds_only_by_race(plan, race_evidence, initial):
    config, snapshot, _ = race_evidence
    assert config.cutoff_week == at(55) and config.best_n == 15
    assert config.eligible_categories == (
        "BRONZE", "DIAMOND", "EMERALD", "GOLD", "PLATINUM", "SILVER", "WORLD_CHAMPIONSHIP"
    )
    assert plan.selection_command(run_id="run", branch_id="branch", command_id="select").direct_entry_event_ids == (
        "FAX-V03-D01", "FAX-V03-D02", "FAX-V03-D03", "FAX-V03-WC",
    )
    assert len(snapshot.rows[0].counted_results) == 15
    assert len(initial.selection.participants) == 8
    selected = initial.selection.participants
    # P04's actual synthetic D03 award lifts his Race total above P01;
    # selection must not restore the pre-award ordering.
    assert snapshot.rows[0].player_id == "P04"
    assert [p.player_id for p in selected] == ["P04", "P01", "P02", "P03", "P05", "P06", "P12", "P11"]
    assert [p.seed for p in selected] == list(range(1, 9))
    assert [p.race_rank for p in selected] == sorted(p.race_rank for p in selected)
    assert next(p for p in selected if p.player_id == "P12").direct_entry_event_ids == (
        "FAX-V03-D01", "FAX-V03-D02"
    )
    assert initial.field.seed_order_player_ids == tuple(p.player_id for p in selected)
    assert initial.field.source_kind == "finals_participant_selection"
    assert initial.field.capacity.qualification_draw_size == 0
    assert initial.field.finals_race_snapshot_fingerprint == snapshot.fingerprint


def test_exact_groups_seed_order_days_and_formats(initial):
    assert NativeGroupDraw.model_validate_json(initial.draw.model_dump_json()) == initial.draw
    assert initial.config.groups.rules_source_kind == "edition_override"
    assert initial.config.groups.match_best_of == 3 and initial.config.knockout_best_of == 5
    assert Counter(s.group_index for s in initial.draw.topology.group_slots) == {1: 4, 2: 4}
    for slot in initial.draw.topology.group_slots:
        if slot.seed_number:
            assert slot.player_id == initial.field.seed_order_player_ids[slot.seed_number - 1]
    assert Counter(p.day.season_day for p in initial.group_positions) == {379: 4, 380: 4, 381: 4}
    assert {p.best_of for p in initial.group_positions} == {3}
    for day in (1, 2, 3):
        matches = [m for m in initial.draw.schedule.matches if m.match_day_ordinal == day]
        assert len({p for m in matches for p in (m.top_player_id, m.bottom_player_id)}) == 8


def simulate(mid, pa, pb, best_of):
    players = [_player(player_id=p, base=max(40, 98-int(p[1:])*4)) for p in (pa, pb)]
    context = MatchContext(
        match_id=mid, player_a=MatchParticipantContext(player=players[0]),
        player_b=MatchParticipantContext(player=players[1]), best_of=best_of,
    )
    result = MatchEngine(rng=DeterministicRng(int(fp(mid)[:8], 16))).simulate(context)
    assert result.rally_log.events
    return result


@pytest.fixture(scope="module")
def played(initial):
    group = tuple(simulate(m.match_id, m.top_player_id, m.bottom_player_id, 3)
                  for m in initial.draw.schedule.matches)
    advance = initial.advance_from_group_results(results=group, command_id="advance")
    accepted = {}
    for match in advance.bracket.matches:
        ids = tuple(s.removeprefix("player:") if s.startswith("player:") else
                    accepted[s.removeprefix("winner:")].winner_player_id
                    for s in match.participant_sources)
        accepted[match.match_id] = simulate(match.match_id, *ids, 5)
    return group, advance, tuple(accepted.values())


def test_fifteen_real_matches_and_exact_single_edition_awards(initial, played):
    group, advance, knockout = played
    assert len(group) == 12 and len(knockout) == 3
    assert all(r.best_of == 3 for r in group) and all(r.best_of == 5 for r in knockout)
    assert Counter(p.day.season_day for p in advance.positions) == {383: 2, 385: 1}
    rows = {g.group_index: {r.position:r.player_id for r in g.rows} for g in advance.standings.groups}
    assert [m.participant_sources for m in advance.bracket.matches[:2]] == [
        (f"player:{rows[1][1]}", f"player:{rows[2][2]}"),
        (f"player:{rows[2][1]}", f"player:{rows[1][2]}"),
    ]
    assert initial.advance_from_group_results(results=tuple(reversed(group)), command_id="advance") == advance
    components = dict(initial.preview_normal_point_components(advancement=advance, knockout_results=knockout))
    assert len(components) == 8
    assert sum(c.points_awarded for cs in components.values() for c in cs) == 10100
    assert sum(cs[0].points_awarded for cs in components.values()) == 12*350
    assert sorted(cs[1].points_awarded for cs in components.values() if len(cs) == 2) == [900, 900, 1650, 2450]
    assert sum(len(cs) == 1 for cs in components.values()) == 4
    champion = knockout[-1].winner_player_id
    assert sum(c.points_awarded for c in components[champion]) == 2450 + 350*sum(
        m.winner_player_id == champion for m in group
    )
    assert initial.preview_normal_point_components(advancement=advance, knockout_results=tuple(reversed(knockout))) == tuple(
        (p.player_id, components[p.player_id]) for p in initial.selection.participants
    )


@pytest.mark.parametrize("damage", ["cutoff", "best_n", "category", "missing", "late", "foreign_race", "finals_in_race"])
def test_reference_selection_rejects_mismatched_frozen_evidence(plan, race_evidence, damage):
    config, snapshot, sources = race_evidence
    if damage == "cutoff":
        config = config.model_copy(update={"cutoff_week": at(54)})
    elif damage == "best_n":
        config = config.model_copy(update={"best_n": 14})
    elif damage == "category":
        config = config.model_copy(update={"eligible_categories": ("DIAMOND",)})
    elif damage == "missing":
        sources = sources[:-1]
    elif damage == "late":
        original = sources[-1]
        sources = (*sources[:-1], SimpleNamespace(
            binding=SimpleNamespace(**{**vars(original.binding), "first_publication_week": at(56)}),
            canonical_result=original.canonical_result,
        ))
    elif damage == "finals_in_race":
        first = snapshot.rows[0]
        bad = first.counted_results[0].model_copy(update={"event_id": plan.reservation.event_id})
        first = first.model_copy(update={"counted_results": (bad, *first.counted_results[1:])})
        snapshot = snapshot.model_copy(update={"rows": (first, *snapshot.rows[1:])})
    else:
        snapshot = snapshot.model_copy(update={"branch_id": "foreign"})
    with pytest.raises(ValueError):
        plan.select_initial_field(configuration=config, race=snapshot, sources=sources, command_id="select")


def test_no_implicit_seed_placement(plan, initial):
    with pytest.raises(ValueError, match="seed placement count"):
        plan.prepare_initial_draw(
            selection=initial.selection, rules=initial.config.rules, seed_placements=(),
            command_id="draw", topology_seed=180,
        )


def test_unresolved_abnormal_ranking_is_not_silently_awarded(initial, played):
    group, _, knockout = played
    first = group[0]
    wo = TournamentWalkoverResult(
        match_id=first.match_id, winner_player_id=first.winner_player_id, loser_player_id=first.loser_player_id,
    )
    advance = initial.advance_from_group_results(results=(wo, *group[1:]), command_id="wo-advance")
    assert any(r.result_kind == "walkover" for r in advance.standings.source_results)
    with pytest.raises(ValueError, match="abnormal group ranking"):
        initial.preview_normal_point_components(advancement=advance, knockout_results=knockout)


def test_wrong_or_incomplete_match_evidence_is_rejected(initial, played):
    group, advance, knockout = played
    stale = replace(advance, standings=advance.standings.model_copy(
        update={"group_match_schedule_fingerprint": fp("another schedule")},
    ))
    with pytest.raises(ValueError, match="exact frozen group schedule"):
        initial.preview_normal_point_components(advancement=stale, knockout_results=knockout)
    with pytest.raises(ValueError, match="one result per frozen group"):
        initial.advance_from_group_results(results=group[:-1], command_id="advance")
    with pytest.raises(ValueError, match="genuine played evidence"):
        initial.advance_from_group_results(
            results=(group[0].model_copy(update={"rally_log":None}), *group[1:]), command_id="advance",
        )
    with pytest.raises(ValueError, match="one result per frozen knockout"):
        initial.preview_normal_point_components(advancement=advance, knockout_results=knockout[:-1])
    with pytest.raises(ValueError, match="normal frozen match"):
        initial.preview_normal_point_components(advancement=advance, knockout_results=(
            *knockout[:-1], knockout[-1].model_copy(update={"best_of":3}),
        ))

def test_played_retirement_preserves_table_but_blocks_reference_ranking(initial, played):
    group, _, knockout = played
    first = group[0]
    players = [_player(player_id=p, base=max(40, 98-int(p[1:])*4))
               for p in (first.player_a_id, first.player_b_id)]
    context = MatchContext(
        match_id=first.match_id, player_a=MatchParticipantContext(player=players[0]),
        player_b=MatchParticipantContext(player=players[1]), best_of=3,
        retirement_rule=RetirementRule(
            enabled=True, retired_player_id=first.loser_player_id,
            trigger="EXPLICIT_SET_START", set_number=2,
        ),
    )
    retired = MatchEngine(rng=DeterministicRng(int(fp(first.match_id)[:8], 16))).simulate(context)
    assert retired.rally_log.events and retired.winner_player_id == first.winner_player_id
    advance = initial.advance_from_group_results(results=(retired, *group[1:]), command_id="ret-advance")
    receipt = next(r for r in advance.standings.source_results if r.match_id == first.match_id)
    assert receipt.result_kind == "retirement" and not receipt.games
    with pytest.raises(ValueError, match="abnormal group ranking"):
        initial.preview_normal_point_components(advancement=advance, knockout_results=knockout)
