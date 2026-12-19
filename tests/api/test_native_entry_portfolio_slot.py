"""Run-clock neutral Entry schedule/eligibility contracts, independent of FAX."""
from types import SimpleNamespace

import pytest

from beta_engine.application.native_entry_portfolio_slot import NativeEntrySchedule, freeze_calendar_entry_slot
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.edition_entry_timing import EditionEntryTiming


@pytest.mark.pr_critical
@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2030, season_count=2),
    RunCalendar.fax_default(start_year=2030, season_count=2),
])
def test_mixed_entry_windows_cross_any_supported_season_boundary(clock):
    def at(season, week):
        return RunWeekPosition(calendar=clock, season_index=season, week=week)

    week = at(1, 1)
    finishing = NativeEntrySchedule(
        "independent-qualification", "a" * 64,
        EditionEntryTiming(main_open=at(0, clock.weeks_per_year - 1)),
        first_play=at(1, 4), decision_slots_per_week=2,
    )
    opening = NativeEntrySchedule(
        "independent-main", "b" * 64, EditionEntryTiming(main_open=week),
        first_play=at(1, 5), decision_slots_per_week=1,
    )
    future = NativeEntrySchedule(
        "unannounced-future", "c" * 64, EditionEntryTiming(main_open=at(1, 4)),
        first_play=at(1, 8),
    )

    def player(pid, *, status="active", born=2010, pro=at(0, 1)):
        return SimpleNamespace(
            player_id=pid, status=status, birth_year=born, birth_year_week=1, tour_entry_week=pro,
        )

    life = SimpleNamespace(
        run_id="arbitrary-run", branch_id="arbitrary-branch", week=week,
        policy=SimpleNamespace(automatic_retirement_age=40),
        players=(player("professional"), player("retired", status="retired"),
                 player("prospect", pro=None), player("future-pro", pro=at(1, 2)),
                 player("retirement-limit", born=1980)),
    )
    schedules = (future, finishing, opening)
    public = (finishing.edition_id, opening.edition_id)
    first = freeze_calendar_entry_slot(life, schedules, slot=1, public_ids=public)
    assert [(row.edition_id, row.window, row.final_commitment) for row in first.openings] == [
        ("independent-main", "main", False), ("independent-qualification", "qualification", False),
    ]
    assert first.eligible == (("professional", "independent-main"), ("professional", "independent-qualification"))
    last = freeze_calendar_entry_slot(life, schedules, slot=2, public_ids=public)
    assert [(row.edition_id, row.window, row.final_commitment) for row in last.openings] == [
        ("independent-qualification", "qualification", True),
    ]
    assert last.eligible == (("professional", "independent-qualification"),)
    assert first == freeze_calendar_entry_slot(life, tuple(reversed(schedules)), slot=1, public_ids=public)
    with pytest.raises(ValueError, match="Saved public announcements"):
        freeze_calendar_entry_slot(life, schedules, slot=1, public_ids=(opening.edition_id,))
    with pytest.raises(ValueError, match="unique Edition"):
        freeze_calendar_entry_slot(life, (*schedules, opening), slot=1, public_ids=public)
    with pytest.raises(ValueError, match="No reviewed Entry window"):
        freeze_calendar_entry_slot(life, schedules, slot=3, public_ids=public)
