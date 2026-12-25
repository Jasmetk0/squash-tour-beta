"""Only a retired player loses the place in the Finals (Master 12.2, 12.4, 26.1)."""
from types import SimpleNamespace
from typing import get_args

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.calendar_lifecycle import CalendarTourLifecycleIdentity, CalendarTourLifecycleState
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.experiment_gen2 import native_finals_admission

pytestmark = pytest.mark.pr_critical


CLOCK = RunCalendar(52, 1, 2030, 2)


def at(week):
    return RunWeekPosition(calendar=CLOCK, season_index=0, week=week)


def lifecycle(week, births):
    """The real Lifecycle at a week, all players turned pro in the opening week."""
    date = week.calendar_position
    policy = PlayerLifecyclePolicy(policy_id="p", automatic_retirement_age=46, provenance="test",
                                   tour_entry_rule="turn_pro.v87")
    players = []
    for player_id, (year, year_week) in sorted(births.items()):
        age = date.calendar_year - year - (date.year_week < year_week)
        retired = age >= 46
        players.append(CalendarTourLifecycleIdentity(
            player_id=player_id, birth_year=year, birth_year_week=year_week, age=age,
            source_generation_fingerprint="a" * 64, tour_entry_week=at(1), tie_break_token=player_id,
            status="retired" if retired else "active", retirement_effective_week=week if retired else None))
    return CalendarTourLifecycleState(
        run_id="r", branch_id="b", week=week, players=tuple(players), policy=policy,
        source_initial_world_fingerprint="b" * 64, predecessor_fingerprint="c" * 64)


def unavailable(cutoff, play, births):
    week = at(cutoff)
    life = lifecycle(week, births)
    date = RankingWeek(season_index=0, week=cutoff)
    # Nobody in this publication has a point or a match: a long pause is no reason to lose a place.
    official = SimpleNamespace(run_id="r", branch_id="b", week=date, fingerprint="f", rows=())
    signed = SimpleNamespace(week=week, slot_cursor=0, transitions=())
    rt = SimpleNamespace(state=signed, signed=signed, pending=False, run_id="r", branch_id="b",
                         history_at=lambda _: (life, None), ranking_at=lambda _: official)
    archive = SimpleNamespace(rankings={week.ordinal: official}, transitions=(
        SimpleNamespace(target_week=week, ranking_fingerprint="f"),))
    spec = SimpleNamespace(cutoff_week=week, week=at(play))
    players, _, _, passed = native_finals_admission._cutoff(rt, spec, archive=archive)
    assert {player.player_id for player in players} == set(births)  # everybody keeps the place in the Race
    return passed


def test_only_retirement_until_the_finals_makes_a_player_unavailable():
    births = {
        "already-retired": (1984, 5),
        "retires-at-cutoff": (1984, 10),
        "retires-in-the-finals-week": (1984, 11),
        "retires-after-the-finals": (1984, 12),
        "oldest-active": (1984, 52),
        "young-without-any-match": (2005, 1),
    }
    assert unavailable(10, 11, births) == {
        "already-retired", "retires-at-cutoff", "retires-in-the-finals-week"}
    assert unavailable(10, 10, births) == {"already-retired", "retires-at-cutoff"}


def test_inactive_is_not_a_lifecycle_state_yet():
    """Master 12.4: ``Inactive`` is a pause, not retirement.

    Gen II has no such state, so ``passed_over`` can only mean retirement. Whoever adds it must
    decide what a qualified inactive player does; the filter would silently skip the player.
    """
    assert set(get_args(CalendarTourLifecycleIdentity.model_fields["status"].annotation)) == {"active", "retired"}
