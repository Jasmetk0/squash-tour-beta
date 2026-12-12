"""Component checks on restored Finals Draws. Never publish Lab output into a Run."""

import pytest

from beta_engine.application.canonical_tournament_points import build_knockout_player_point_awards
from beta_engine.application.season_point_awards_service import FrozenPointAwardAuthority
from beta_engine.application.tournament_test_lab_service import (
    TournamentLabScenario,
    TournamentTestLabService,
    _lab_participant,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer,
    CalendarRankingResult,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.result_authority import (
    KnockoutResultFacts,
    TournamentMatchResultAuthority,
    assemble_knockout_result_facts,
)
from tests.support.fax_finals_acceptance import check_counted, finishing_stages


class _LabFacts(KnockoutResultFacts):
    """Tie point calculations to the Lab run without claiming a native or legacy package."""

    event_id: str
    fingerprint: str


def play_restored_draw(source, draw, bracket):
    scenario = TournamentLabScenario(
        scenario_id=draw.event_id, display_name="Isolated FAX Finals", format_kind="knockout",
        participants=tuple(_lab_participant(pid, 80 - int(pid[1:])) for pid in source.direct_main_player_ids),
        main_draw_size=8, seed_order_player_ids=source.main_seed_player_ids,
        draw_seed=source.draw_seed, match_seed=404,
    )
    # The high-level Lab run would create a new Draw. Pass the original SQLite
    # authority to its MatchEngine consumer without rebuilding or reseeding it.
    played = TournamentTestLabService()._execute_draw(scenario, draw, match_seed=scenario.match_seed)
    assert played.tournament_complete and played.completed_rounds == 3
    assert played.played_match_count == 7 and not played.bye_advance_count
    assert not played.qualification_results and not played.group_stage
    records = played.match_results
    assert all(m.status == "played" and m.set_scores and m.result_fingerprint for m in records)
    assert len({m.result_fingerprint for m in records}) == 7
    assert all({m.player_a_id, m.player_b_id} == {m.winner_player_id, m.loser_player_id} for m in records)
    stages = finishing_stages(
        bracket, [m.model_dump(mode="json") for m in records], id_key="node_id", order_key="round_number",
    )
    assert stages[played.champion_player_id] == "champion"

    def winner_score(match):
        if match.winner_player_id == match.player_a_id:
            return " ".join(match.set_scores)
        return " ".join("-".join(reversed(score.split("-"))) for score in match.set_scores)

    matches = tuple(
        TournamentMatchResultAuthority(
            match_id=m.node_id, draw_type="main", round_number=m.round_number, bracket_position=m.round_sequence,
            winner_player_id=m.winner_player_id, loser_player_id=m.loser_player_id,
            scoreline=winner_score(m), result_fingerprint=m.result_fingerprint,
        )
        for m in records
    )
    facts = assemble_knockout_result_facts(draw=draw, matches=matches)
    assert facts.champion_player_id == played.champion_player_id
    assert stages[facts.finalist_player_id] == "finalist"
    assert not facts.qualification_winner_ids
    assert {p.player_id: p.reached_stage for p in facts.players} == stages
    awards = build_knockout_player_point_awards(
        result=_LabFacts(**facts.model_dump(), event_id=draw.event_id, fingerprint=played.run_fingerprint),
        point_authority=FrozenPointAwardAuthority(
            ranking_status="ranked", point_distribution=bracket.table, point_distribution_source="fax_finals_lab",
        ),
        seed=source.draw_seed,
    )
    assert len(awards) == len({a.award_fingerprint for a in awards}) == 8
    assert all(not a.qualifier and a.qualification_points_awarded is None for a in awards)
    assert {a.player_id: a.ranking_points_awarded for a in awards} == {
        pid: bracket.table[stage] for pid, stage in stages.items()
    }
    assert sorted(a.ranking_points_awarded for a in awards) == [350] * 4 + [650] * 2 + [1100, 1800]
    return played, awards


def check_best_15(bracket, awards, *, roster):
    """Real ranking calculator with synthetic prior results, independent of the Race."""
    clock = RunCalendar.fax_default()
    successor = clock.advance_weeks(0, bracket.width, 1)
    assert (successor.season_index, successor.season_week) == (1, 1)

    def week(season, number):
        return CalendarRankingWeek(season_index=season, week=number)

    players = tuple(CalendarRankingPlayer(
        player_id=pid, tie_break_token=pid, tour_entry_week=week(0, 1),
    ) for pid in roster)
    policy = OfficialRankingPolicy(policy_id="fax-finals-test-best15", best_n=15)
    prior = tuple(
        CalendarRankingResult(
            edition_id=f"control-{n}", player_id=pid, source_fingerprint=f"control-{pid}-{n}",
            completed_week=week(0, n), first_publication_week=week(0, n + 1),
            main_points=n, validity_weeks=clock.weeks_per_year,
        )
        for pid in roster for n in range(10, 25)
    )
    finals = tuple(
        CalendarRankingResult(
            edition_id=bracket.event, player_id=a.player_id, source_fingerprint=a.award_fingerprint,
            completed_week=week(0, bracket.width), first_publication_week=week(1, 1),
            main_points=a.ranking_points_awarded, validity_weeks=clock.weeks_per_year,
        )
        for a in awards
    )
    expected = {r.player_id: r.model_dump(mode="json") for r in finals}
    assert set(expected) == set(bracket.players)

    def calculate(target, results, previous=None):
        return calculate_calendar_official_ranking(
            run_id="run", branch_id="branch", run_calendar=clock, week=target, policy=policy,
            players=players, results=results, previous=previous,
        )

    closing = calculate(week(0, 61), prior)
    check_counted(closing.model_dump(mode="json"), bracket, {})
    assert all(r.points == sum(range(10, 25)) for r in closing.rows)
    with pytest.raises(ValueError, match="future leakage"):
        calculate(week(0, 61), prior + finals)
    with pytest.raises(ValueError, match="One resolved result"):
        calculate(week(1, 1), prior + finals + finals[:1], closing)

    published = calculate(week(1, 1), prior + finals, closing)
    assert published == calculate(week(1, 1), tuple(reversed(prior + finals)), closing)
    follow_up = calculate(week(1, 2), prior + finals, published)
    for snapshot in (published, follow_up):
        check_counted(snapshot.model_dump(mode="json"), bracket, expected)
        assert {r.player_id for r in snapshot.rows} == set(roster)
        for row in snapshot.rows:
            # One Finals finish replaces only the weakest of 15 existing results.
            pid = row.player_id
            retained = {r for r in prior if r.player_id == pid and (pid not in expected or r.main_points > 10)}
            assert {r for r in row.counted_results if r.edition_id != bracket.event} == retained
            assert len(row.counted_results) == 15
            assert row.points == sum(r.points for r in retained) + expected.get(pid, {}).get("main_points", 0)
    assert published.rows == follow_up.rows
