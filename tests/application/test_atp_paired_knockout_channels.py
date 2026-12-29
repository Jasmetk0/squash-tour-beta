"""Synthetic M32/Q32 component check. All three Q losses and both test tariffs are explicit."""
from collections import Counter

import pytest

from beta_engine.application.atp_knockout_award_preview import review_saved_atp_awards
from beta_engine.application.atp_saved_draw_template import compare_initial_draw_template
from beta_engine.application.canonical_tournament_points import build_knockout_player_point_awards
from beta_engine.application.scheduled_knockout_results import (
    scheduled_knockout_ranking_results, scheduled_knockout_ranking_rows,
)
from beta_engine.application.season_point_awards_service import FrozenPointAwardAuthority
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.application.test_atp_knockout_award_preview import _synthetic
from tests.application.test_run_owned_tournament_points import _authorities
from beta_engine.domain.tournaments.knockout_run_schedule import plan_knockout_run_matches
from tests.support.atp_scheduled_results import MAIN_LOSSES, _check_routes, _publication
from tests.support.scheduled_knockout import play_scheduled, scheduled_plan, synthetic_phase10c_source

pytestmark = pytest.mark.smoke
MAIN = ("champion", *reversed(MAIN_LOSSES))
TARIFFS = (
    ((103, 63, 39, 23, 12, 4), (13, 9, 6, 2)),
    ((71, 31, 18, 12, 9, 3), (10, 7, 5, 1)),
)
CLOCK = RunCalendar.earth_default(start_year=2030, season_count=2)


def _plan(index):
    main, qualification = TARIFFS[index]
    raw = _synthetic(*qualification)
    raw.update(main_entrants=32, qualification_entrants=32, qualifier_spots=4,
               seeds_count=8, wild_cards=3, main_points=dict(zip(MAIN, main, strict=True)))
    original, = synthetic_phase10c_source().entities
    entity = original.model_copy(update={"source_entity_id": raw["occurrence_id"], "payload": raw})
    return scheduled_plan(entity, clock=CLOCK, season=0, q_week=27, main_week=28)


def _table(plan, rate):
    review = review_saved_atp_awards(plan.profile, plan.source_profile_fingerprint)
    assert review["comparison"] == "exact" and not review["blockers"]
    assert not review["sporting_execution_ready"] and not review["run_mutated"]
    actual = {row["stage"]: row["points"] for row in review["projection"]["canonical_point_distribution"]}
    main, qualification = TARIFFS[rate]
    expected = dict(zip(MAIN, main, strict=True))
    expected.update(dict(zip(("qualification_winner", "qualification_final", "qualification_semifinal",
                              "qualification_round"), qualification, strict=True)))
    assert actual == expected
    return FrozenPointAwardAuthority(ranking_status="ranked", point_distribution=actual,
                                      point_distribution_source="synthetic.ordinary_projection")


def _compare(result, seed, batches, rate, authority):
    # Reconstruct the two components for every entrant from actual wins
    # and losses, independently of the stage composition in the engine.
    main, qualification = TARIFFS[rate]
    scores = {p.player_id: [0, 0] for p in result.players}
    for i, (_, matches) in enumerate(batches):
        for match in matches:
            loser = match.result.loser_player_id
            if i < 3:
                scores[loser][1] = qualification[3 - i]
            else:
                scores[loser][0] = main[8 - i]
    scores[result.champion_player_id][0] = main[0]
    assert set(result.qualification_winner_ids) == {m.result.winner_player_id for m in batches[2][1]}
    for player in result.qualification_winner_ids:
        scores[player][1] = qualification[0]
    assert Counter(q for _, q in scores.values()) == dict(zip((0, *qualification), (28, 4, 4, 8, 16), strict=True))
    assert Counter(m for m, _ in scores.values()) == dict(zip((0, *main), (28, 1, 1, 2, 4, 8, 16), strict=True))
    awards = build_knockout_player_point_awards(result=result, point_authority=authority, seed=seed)
    assert len(awards) == len(scores) == 60
    assert {a.player_id: (a.ranking_points_awarded, a.race_points_awarded) for a in awards} == {
        pid: (m + q, m + q) for pid, (m, q) in scores.items()
    }
    projected = scheduled_knockout_ranking_rows(result=result, clock=CLOCK, draw_seed=seed, point_authority=authority)
    assert {r.player_id: [r.main_points, r.qualification_points] for r in projected} == scores
    return projected


def test_two_complete_award_tables_fit_the_same_structure_but_each_uses_a_single_tariff():
    first, second = _plan(0), _plan(1)
    assert first.fingerprint != second.fingerprint and first.draw == second.draw
    fmt = compare_initial_draw_template(first)
    assert fmt == compare_initial_draw_template(second)
    assert fmt.qualification_physical_capacities == (8, 8, 8, 8)
    assert fmt.main_master_seed_count == fmt.qualification_master_seed_count == 8
    assert fmt.main_physical_capacity == 32 and fmt.nominal_played_match_count == 59
    assert all(len(set(s.player_id for s in b.slots)) == 8 for b in first.draw.qualification_brackets)
    assert len(first.draw_input.direct_main_player_ids) == 25 and len(first.draw_input.wild_card_player_ids) == 3
    assert not first.draw_input.qualification_wild_card_slot_count
    plan, matches, positions, batches = play_scheduled(first)
    assert plan == first and [len(group) for _, group in batches] == [16, 8, 4, 16, 8, 4, 2, 1]
    projection = plan_knockout_run_matches(draw=plan.draw, schedule=plan.schedule)
    _check_routes(plan, projection, matches, positions)
    result, stored = scheduled_knockout_ranking_results(plan=plan, matches=matches, positions=positions)
    assert len(matches) == len(result.matches) == 59 and len(stored) == 60
    seed = first.draw_input.draw_seed
    # The second table is an isolated what-if applied to the same sporting
    # facts. Only the first is attached to the played plan.
    actual = _compare(result, seed, batches, 0, _table(first, 0))
    alternative = _compare(result, seed, batches, 1, _table(second, 1))
    first_scores = {r.player_id: (r.main_points, r.qualification_points) for r in actual}
    assert first_scores == {r.player_id: (r.main_points, r.qualification_points) for r in stored}
    assert all(first_scores[r.player_id] != (r.main_points, r.qualification_points) for r in alternative)
    _publication(first, stored)
    totals = [sum(r.main_points + r.qualification_points for r in case) for case in (stored, alternative)]
    assert totals == [664, 430]
    print("Synthetic M32/Q32 matches 59 results 60 rallies", sum(len(m.result.rally_log.events) for m in matches),
          "separate scalar checks", totals)


def test_existing_canonical_point_authority_rejects_an_independent_race_amount():
    # Separate legacy authority. The aggregate must reject a second rate
    # even with the scalar total adjusted to the changed row.
    _, _, original, _, _ = _authorities()
    raw = original.model_dump(mode="python")
    raw["awards"][0]["race_points_awarded"] += 1
    raw["total_race_points"] += 1
    with pytest.raises(ValueError, match="amount differs from frozen distribution"):
        type(original).model_validate(raw)
