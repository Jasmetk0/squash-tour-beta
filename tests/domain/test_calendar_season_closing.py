"""Unit contracts: outgoing policy, exact W-based expiry and no extra week."""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer,
    CalendarRankingResult,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.calendar_season_closing import (
    calculate_calendar_season_closing,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("weeks,offset", [(4, 4), (52, 35), (61, 37), (80, 80)])
def test_native_closing_expires_at_boundary_and_uses_outgoing_best_n(weeks, offset):
    clock = RunCalendar(weeks, offset, 2100, 2)
    week = CalendarRankingWeek(season_index=1, week=weeks)
    player = CalendarRankingPlayer(player_id="p", tie_break_token="p", tour_entry_week=CalendarRankingWeek(season_index=0, week=1))
    old = CalendarRankingResult(edition_id="old", player_id="p", source_fingerprint="actual-unit-source-old",
        completed_week=CalendarRankingWeek(season_index=0, week=weeks),
        first_publication_week=CalendarRankingWeek(season_index=1, week=1), main_points=100)
    new = CalendarRankingResult(edition_id="new", player_id="p", source_fingerprint="actual-unit-source-new",
        completed_week=CalendarRankingWeek(season_index=1, week=weeks-1), first_publication_week=week, main_points=60)
    policy = OfficialRankingPolicy(policy_id="outgoing-best-one", best_n=1)
    published = calculate_calendar_official_ranking(run_id="run", branch_id="branch", run_calendar=clock,
        week=week, policy=policy, players=(player,), results=(old, new))
    assert published.rows[0].points == 100
    closed = calculate_calendar_season_closing(calendar=clock, completed_week=week, policy=policy,
        players=(player,), results=(old, new), previous=published)
    assert closed["rows"][0]["points"] == 60
    assert closed["rows"][0]["counted_results"][0]["edition_id"] == "new"
    assert closed["eligibility_boundary_ordinal"] == 2 * weeks
    assert closed["execution_calendar"] == clock.to_metadata()
    assert closed["policy"]["policy_id"] == "outgoing-best-one"
    assert published.week == week
    assert closed == calculate_calendar_season_closing(calendar=clock, completed_week=week, policy=policy,
        players=(player,), results=(new, old), previous=published)


@pytest.mark.parametrize(
    ("best_n", "published_points", "closing_points"),
    [(1, 100, 60), (2, 160, 90), (3, 190, 105)],
)
def test_closing_selects_the_best_active_results_after_expiry(
    best_n: int, published_points: int, closing_points: int,
) -> None:
    clock = RunCalendar(4, 2, 2100, 2)
    last_week = CalendarRankingWeek(season_index=1, week=4)
    player = CalendarRankingPlayer(
        player_id="p", tie_break_token="p",
        tour_entry_week=CalendarRankingWeek(season_index=0, week=1),
    )
    policy = OfficialRankingPolicy(policy_id=f"outgoing-{best_n}", best_n=best_n)

    def result(edition: str, publication: int, points: int) -> CalendarRankingResult:
        completed = (
            CalendarRankingWeek(season_index=0, week=4)
            if publication == 1
            else CalendarRankingWeek(season_index=1, week=publication - 1)
        )
        return CalendarRankingResult(
            edition_id=edition, player_id="p", source_fingerprint=f"source-{edition}",
            completed_week=completed,
            first_publication_week=CalendarRankingWeek(season_index=1, week=publication),
            main_points=points,
        )

    expiring = result("expiring", 1, 100)
    # The best remaining result is neither the oldest nor the newest.
    strongest = result("strongest", 3, 60)
    middle = result("middle", 2, 30)
    weakest = result("weakest", 4, 15)
    results = (weakest, middle, strongest, expiring)
    published = calculate_calendar_official_ranking(
        run_id="run", branch_id="branch", run_calendar=clock, week=last_week,
        policy=policy, players=(player,), results=results,
    )
    assert published.rows[0].points == published_points
    assert published.rows[0].counted_results == (expiring, strongest, middle)[:best_n]

    closed = calculate_calendar_season_closing(
        calendar=clock, completed_week=last_week, policy=policy,
        players=(player,), results=results, previous=published,
    )

    assert closed["predecessor_official_fingerprint"] == published.fingerprint
    assert closed["rows"][0]["points"] == closing_points
    assert closed["rows"][0]["counted_results"] == [
        item.model_dump(mode="json") for item in (strongest, middle, weakest)[:best_n]
    ]
