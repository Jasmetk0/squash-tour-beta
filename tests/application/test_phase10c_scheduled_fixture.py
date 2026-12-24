"""Small synthetic Q/Main component evidence; never published as ATP source data."""

import pytest

from beta_engine.application.scheduled_knockout_results import scheduled_knockout_ranking_results
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.scheduled_knockout_feeders import scheduled_knockout_progress
from tests.support.scheduled_knockout import play_scheduled, scheduled_plan, synthetic_phase10c_source


@pytest.mark.pr_critical
def test_small_synthetic_qualification_feeds_main_and_rollover_ranking():
    reviewed = synthetic_phase10c_source()
    copied = CanonicalPackageDocument.model_validate_json(reviewed.model_dump_json())
    assert copied.source_fingerprint == reviewed.source_fingerprint

    clock = RunCalendar(4, 2, 2030, 3)
    plan = scheduled_plan(copied.entities[0], clock=clock, season=0, q_week=3, main_week=4)
    assert plan.source_profile_fingerprint == copied.entities[0].fingerprint
    with pytest.raises(ValueError, match="earlier knockout round"):
        scheduled_knockout_progress(plan=plan, matches=(), positions={}, current=plan.schedule.main[0])

    plan, matches, positions, batches = play_scheduled(plan)
    assert [len(rows) for _, rows in batches] == [2, 4, 2, 1]
    assert len({match.match_id for match in matches}) == 9
    assert all(match.result.rally_log.events for match in matches)
    progress, due = scheduled_knockout_progress(
        plan=plan, matches=tuple(reversed(matches)), positions=positions, current=plan.schedule.main[-1],
    )
    assert not due
    qualification = batches[0][1]
    q_winners = {match.result.winner_player_id for match in qualification}
    q_losers = {match.result.loser_player_id for match in qualification}
    assert len(q_winners) == len(q_losers) == 2
    assert q_winners == {pid for _, pid in progress.qualification_winners}
    main = {pid for match in batches[1][1] for pid in (match.result.player_a_id, match.result.player_b_id)}
    assert main == {*plan.draw_input.direct_main_player_ids, *plan.draw_input.wild_card_player_ids, *q_winners}
    assert len(main) == 8 and not (main & q_losers)

    completed, candidates = scheduled_knockout_ranking_results(plan=plan, matches=matches, positions=positions)
    assert completed.champion_player_id == matches[-1].result.winner_player_id == progress.champion_player_id
    by_id = {row.player_id: row for row in candidates}
    assert len(candidates) == len(by_id) == 10 and set(by_id) == main | q_losers
    assert all(by_id[pid].qualification_points == 7 for pid in q_winners)
    assert all(by_id[pid].main_points == 0 and by_id[pid].qualification_points == 2 for pid in q_losers)
    assert by_id[completed.champion_player_id].main_points == 100
    assert all(r.first_publication_week == CalendarRankingWeek(season_index=1, week=1)
               and r.validity_weeks == 4 for r in candidates)

    def ranking(season, week):
        return calculate_calendar_official_ranking(
            run_id=plan.draw.run_id, branch_id=plan.draw.branch_id, run_calendar=clock,
            policy=OfficialRankingPolicy(policy_id="synthetic-10c"),
            week=CalendarRankingWeek(season_index=season, week=week), results=candidates,
            players=tuple(CalendarRankingPlayer(
                player_id=pid, tie_break_token=pid, tour_entry_week=CalendarRankingWeek(season_index=0, week=1),
            ) for pid in sorted(by_id)),
        )

    with pytest.raises(ValueError, match="future leakage"):
        ranking(0, 4)
    assert {row.player_id: row.points for row in ranking(1, 1).rows} == {
        pid: row.main_points + row.qualification_points for pid, row in by_id.items()
    }
    assert all(row.points == 0 for row in ranking(2, 1).rows)
