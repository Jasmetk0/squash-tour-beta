from __future__ import annotations

import pytest

from beta_engine.domain.rankings import (
    CompletedTournamentPointsInput,
    RankingRaceEngine,
)
from beta_engine.infrastructure.points_config import load_points_config


@pytest.mark.parametrize("inline", [False, True])
@pytest.mark.parametrize("legacy", [False, True])
def test_authored_stage_names_have_identical_awards_without_mutating_inputs(inline: bool, legacy: bool) -> None:
    table = ({"winner": 100, "semifinalist": 30, "quarterfinalist": 0} if legacy
             else {"champion": 100, "semifinal": 30, "quarterfinal": 0})
    original = dict(table)
    engine = RankingRaceEngine(point_distributions_by_ref={"test": table})
    tournament = _tournament(
        event_id="event", season=2027, week=1,
        point_distribution_ref=None if inline else "test",
        point_distribution=table if inline else None,
        placements=[{"player_id": player, "finish": finish} for player, finish in
                    [("p1", "CHAMPION"), ("p2", "SEMIFINALIST"), ("p3", "QUARTERFINALIST")]],
    )
    awards = engine.resolve_point_awards(completed_tournaments=[tournament])
    assert {award.player_id: award.points_awarded for award in awards} == {"p1": 100, "p2": 30, "p3": 0}
    assert table == original
    if inline:
        assert tournament.point_distribution == original


@pytest.mark.parametrize("inline", [False, True])
def test_ambiguous_legacy_and_canonical_stages_are_rejected(inline: bool) -> None:
    table = {"winner": 100, "champion": 200}
    engine = RankingRaceEngine(point_distributions_by_ref={"test": table})
    tournament = _tournament(
        event_id="event", season=2027, week=1,
        point_distribution_ref=None if inline else "test",
        point_distribution=table if inline else None,
        placements=[{"player_id": "p1", "finish": "CHAMPION"}],
    )
    with pytest.raises(ValueError, match="authored more than once"):
        engine.resolve_point_awards(completed_tournaments=[tournament])


def _tournament(
    *,
    event_id: str,
    season: int,
    week: int,
    template_id: str = "wt_platinum_32",
    point_distribution_ref: str | None = "world_tour_platinum",
    point_distribution: dict[str, int] | None = None,
    placements: list[dict[str, str]] | None = None,
    rounds: list[dict] | None = None,
) -> CompletedTournamentPointsInput:
    return CompletedTournamentPointsInput(
        event_id=event_id,
        season=season,
        week=week,
        template_id=template_id,
        point_distribution_ref=point_distribution_ref,
        point_distribution=point_distribution,
        placements=placements or [],
        rounds=rounds or [],
    )


def test_ranking_race_report_is_deterministic_for_same_inputs() -> None:
    engine = RankingRaceEngine(point_distributions_by_ref=load_points_config())
    tournaments = [
        _tournament(
            event_id="ev_2027_w01_a",
            season=2027,
            week=1,
            placements=[
                {"player_id": "p1", "finish": "CHAMPION"},
                {"player_id": "p2", "finish": "FINALIST"},
            ],
        ),
        _tournament(
            event_id="ev_2027_w03_b",
            season=2027,
            week=3,
            placements=[
                {"player_id": "p2", "finish": "CHAMPION"},
                {"player_id": "p1", "finish": "FINALIST"},
            ],
        ),
    ]

    report_a = engine.build_report(
        completed_tournaments=tournaments,
        as_of_season=2027,
        as_of_week=3,
        target_season=2027,
    )
    report_b = engine.build_report(
        completed_tournaments=tournaments,
        as_of_season=2027,
        as_of_week=3,
        target_season=2027,
    )

    assert report_a.model_dump() == report_b.model_dump()


def test_official_ranking_respects_rolling_61_week_window() -> None:
    engine = RankingRaceEngine(point_distributions_by_ref=load_points_config())

    tournaments = [
        _tournament(
            event_id="ev_2025_w01_old",
            season=2025,
            week=1,
            placements=[{"player_id": "p1", "finish": "CHAMPION"}],
        ),
        _tournament(
            event_id="ev_2026_w02_active",
            season=2026,
            week=2,
            placements=[{"player_id": "p1", "finish": "FINALIST"}],
        ),
        _tournament(
            event_id="ev_2027_w01_active",
            season=2027,
            week=1,
            placements=[{"player_id": "p1", "finish": "SEMIFINALIST"}],
        ),
    ]

    report = engine.build_report(
        completed_tournaments=tournaments,
        as_of_season=2027,
        as_of_week=1,
        target_season=2027,
    )

    ranking_entry = report.ranking.standings[0]
    assert ranking_entry.player_id == "p1"
    assert ranking_entry.ranking_points == 1650 + 1000
    assert len(ranking_entry.contributions) == 2
    assert {contribution.event_id for contribution in ranking_entry.contributions} == {
        "ev_2026_w02_active",
        "ev_2027_w01_active",
    }


def test_official_ranking_counts_only_best_12_results() -> None:
    engine = RankingRaceEngine(point_distributions_by_ref=load_points_config())

    tournaments = [
        _tournament(
            event_id=f"ev_2027_w{week:02d}",
            season=2027,
            week=week,
            placements=[{"player_id": "p1", "finish": "ROUND_OF_32"}],
        )
        for week in range(1, 14)
    ]

    report = engine.build_report(
        completed_tournaments=tournaments,
        as_of_season=2027,
        as_of_week=13,
        target_season=2027,
    )

    ranking_entry = report.ranking.standings[0]
    assert ranking_entry.counted_results == 12
    assert ranking_entry.ranking_points == 12 * 140
    counted = [c for c in ranking_entry.contributions if c.counted_in_best_12]
    not_counted = [c for c in ranking_entry.contributions if not c.counted_in_best_12]
    assert len(counted) == 12
    assert len(not_counted) == 1


def test_race_counts_only_target_season_results() -> None:
    engine = RankingRaceEngine(point_distributions_by_ref=load_points_config())

    tournaments = [
        _tournament(
            event_id="ev_2026_w08",
            season=2026,
            week=8,
            placements=[{"player_id": "p1", "finish": "CHAMPION"}],
        ),
        _tournament(
            event_id="ev_2027_w01",
            season=2027,
            week=1,
            placements=[{"player_id": "p1", "finish": "FINALIST"}],
        ),
        _tournament(
            event_id="ev_2027_w02",
            season=2027,
            week=2,
            placements=[{"player_id": "p1", "finish": "SEMIFINALIST"}],
        ),
    ]

    report = engine.build_report(
        completed_tournaments=tournaments,
        as_of_season=2027,
        as_of_week=2,
        target_season=2027,
    )

    race_entry = report.race.standings[0]
    assert race_entry.player_id == "p1"
    assert race_entry.race_points == 1650 + 1000
    assert all(contribution.season == 2027 for contribution in race_entry.contributions)


def test_point_awards_resolve_from_distribution_ref_and_inline_distribution() -> None:
    engine = RankingRaceEngine(point_distributions_by_ref=load_points_config())
    tournaments = [
        _tournament(
            event_id="ev_2027_w01_ref",
            season=2027,
            week=1,
            point_distribution_ref="world_tour_gold",
            placements=[
                {"player_id": "p1", "finish": "CHAMPION"},
                {"player_id": "p2", "finish": "FINALIST"},
            ],
        ),
        _tournament(
            event_id="ev_2027_w02_inline",
            season=2027,
            week=2,
            point_distribution_ref=None,
            point_distribution={
                "winner": 100,
                "finalist": 60,
                "semifinalist": 30,
                "quarterfinalist": 15,
                "round_of_16": 8,
                "round_of_32": 4,
            },
            placements=[
                {"player_id": "p1", "finish": "CHAMPION"},
                {"player_id": "p3", "finish": "FINALIST"},
            ],
        ),
    ]

    awards = engine.resolve_point_awards(completed_tournaments=tournaments)
    award_lookup = {(award.event_id, award.player_id): award.points_awarded for award in awards}

    assert award_lookup[("ev_2027_w01_ref", "p1")] == 1400
    assert award_lookup[("ev_2027_w01_ref", "p2")] == 920
    assert award_lookup[("ev_2027_w02_inline", "p1")] == 100
    assert award_lookup[("ev_2027_w02_inline", "p3")] == 60


def test_point_awards_infer_round_based_finishes_when_rounds_are_provided() -> None:
    engine = RankingRaceEngine(point_distributions_by_ref=load_points_config())

    tournament = _tournament(
        event_id="ev_2027_w04_rounds",
        season=2027,
        week=4,
        placements=[
            {"player_id": "p1", "finish": "CHAMPION"},
            {"player_id": "p2", "finish": "FINALIST"},
        ],
        rounds=[
            {
                "round_number": 1,
                "matches": [
                    {"loser_player_id": "p16"},
                    {"loser_player_id": "p15"},
                ],
            },
            {
                "round_number": 2,
                "matches": [
                    {"loser_player_id": "p8"},
                ],
            },
            {
                "round_number": 3,
                "matches": [
                    {"loser_player_id": "p4"},
                ],
            },
            {
                "round_number": 4,
                "matches": [
                    {"loser_player_id": "p2"},
                ],
            },
        ],
    )

    awards = engine.resolve_point_awards(completed_tournaments=[tournament])
    finishes = {(award.player_id, award.finish): award.points_awarded for award in awards}

    assert finishes[("p4", "SEMIFINALIST")] == 1000
    assert finishes[("p8", "QUARTERFINALIST")] == 520
    assert finishes[("p16", "ROUND_OF_16")] == 270
    assert finishes[("p15", "ROUND_OF_16")] == 270


def _season_with_one_final_loss() -> list[CompletedTournamentPointsInput]:
    return [
        _tournament(
            event_id=f"cup-{week}", season=2027, week=week, point_distribution_ref="cup",
            placements=[
                {"player_id": "p1", "finish": "FINALIST" if week == 7 else "CHAMPION"},
            ],
        )
        for week in range(1, 14)
    ]


@pytest.mark.pr_critical
def test_legacy_report_counts_the_best_twelve_and_keeps_all_season_race_results() -> None:
    # This read-only report has its own default. Official Ranking uses a separate policy.
    engine = RankingRaceEngine(
        point_distributions_by_ref={"cup": {"champion": 100, "finalist": 60}},
    )
    report = engine.build_report(
        completed_tournaments=_season_with_one_final_loss(), as_of_season=2027, as_of_week=13,
        target_season=2027,
    )

    ranking = report.ranking.standings[0]
    assert report.ranking.best_of_results == 12
    assert (ranking.counted_results, ranking.ranking_points) == (12, 1200)
    assert len(ranking.contributions) == 13
    all_events = {f"cup-{week}" for week in range(1, 14)}
    counted = {c.event_id for c in ranking.contributions if c.counted_in_best_12}
    assert counted == all_events - {"cup-7"}
    assert [
        (c.event_id, c.active_in_rolling_window, c.counted_in_race)
        for c in ranking.contributions if not c.counted_in_best_12
    ] == [("cup-7", True, True)]
    race = report.race.standings[0]
    assert (race.counted_results, race.race_points) == (13, 1260)
    assert len(race.contributions) == 13
    assert {c.event_id for c in race.contributions} == all_events
