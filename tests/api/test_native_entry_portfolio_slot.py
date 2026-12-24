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


@pytest.mark.pr_critical
@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2030, season_count=2),
    RunCalendar.fax_default(start_year=2030, season_count=2),
])
def test_calendar_cutoff_rejects_foreign_or_late_original_evidence(clock):
    from beta_engine.application.native_entry_portfolio_slot import (
        resolve_calendar_entry_field, validate_calendar_entry_submissions,
    )

    def at(season, week):
        return RunWeekPosition(calendar=clock, season_index=season, week=week)

    width = clock.weeks_per_year
    schedule = NativeEntrySchedule(
        "independent-edition", "a" * 64,
        EditionEntryTiming(main_open=at(0, width - 1)),
        first_play=at(1, 4), decision_slots_per_week=2,
    )
    scope = ("real-run", "real-branch")

    # These are narrow boundary unit cases. The native W52 and W61 API tests
    # exercise the same functions with genuinely signed submission batches.
    def row(pid, window, week, slot=1, **overrides):
        return SimpleNamespace(**{
            "player_id": pid, "event_id": schedule.edition_id,
            "run_id": scope[0], "branch_id": scope[1], "entry_window": window,
            "submission_week": week, "decision_slot_ordinal": slot, **overrides,
        })

    main = row("player-a", "main", at(0, width - 1))
    main_last = row("player-b", "main", at(0, width), 2)
    qualification = row("player-c", "qualification", at(1, 1))
    base = dict(schedule=schedule, as_of=at(0, width), stage="main_close",
                scope=scope, decision_slot=2)
    assert validate_calendar_entry_submissions(submissions=(main, main_last), **base) == (main, main_last)
    with pytest.raises(ValueError, match="outside its reviewed calendar position"):
        validate_calendar_entry_submissions(submissions=(main,), **{**base, "decision_slot": 1})
    with pytest.raises(ValueError, match="outside its reviewed window or cutoff"):
        validate_calendar_entry_submissions(submissions=(main, qualification), **base)
    with pytest.raises(ValueError, match="duplicate active"):
        validate_calendar_entry_submissions(submissions=(main, main), **base)
    with pytest.raises(ValueError, match="foreign Run, Branch or Edition"):
        validate_calendar_entry_submissions(submissions=(
            row("player-a", "main", at(0, width - 1), run_id="different-run"),
        ), **base)
    with pytest.raises(ValueError, match="foreign Run, Branch or Edition"):
        validate_calendar_entry_submissions(submissions=(
            row("player-a", "main", at(0, width - 1), event_id="different-edition"),
        ), **base)
    commitment = {**base, "as_of": at(1, 1), "stage": "final_commitment"}
    assert validate_calendar_entry_submissions(
        submissions=(main, main_last, qualification), **commitment,
    ) == (main, main_last, qualification)
    with pytest.raises(ValueError, match="outside its reviewed window or cutoff"):
        validate_calendar_entry_submissions(
            submissions=(row("player-a", "main", at(1, 1)),), **commitment,
        )
    with pytest.raises(ValueError, match="outside its reviewed window or cutoff"):
        validate_calendar_entry_submissions(
            submissions=(row("player-a", "main", at(0, width), 3),), **commitment,
        )
    draw = {**base, "as_of": at(1, 3), "stage": "draw", "decision_slot": None}
    assert validate_calendar_entry_submissions(
        submissions=(main, qualification), **draw,
    ) == (main, qualification)
    with pytest.raises(ValueError, match="exact reviewed ranking publication"):
        resolve_calendar_entry_field(
            schedule, submissions=(main, qualification), capacity=None,
            ranking=SimpleNamespace(event_id=schedule.edition_id, ranking_week=at(1, 1)),
            as_of=at(1, 3), stage="draw",
        )


def test_cross_week_entry_uses_first_play_for_dates_and_terminal_play_for_eligibility():
    from dataclasses import replace

    clock = RunCalendar.earth_default(start_year=2030, season_count=2)
    def at(season, week):
        return RunWeekPosition(calendar=clock, season_index=season, week=week)

    first, terminal = at(1, 1), at(1, 2)
    player = SimpleNamespace(
        player_id="turns-forty-during-tournament", status="active",
        birth_year=terminal.calendar_position.calendar_year - 40,
        birth_year_week=terminal.calendar_position.year_week, tour_entry_week=at(0, 1),
    )
    life = SimpleNamespace(
        run_id="real-run", branch_id="real-branch", week=at(0, 50),
        policy=SimpleNamespace(automatic_retirement_age=40), players=(player,),
    )
    schedule = NativeEntrySchedule(
        "cross-week-edition", "a" * 64, EditionEntryTiming(main_open=life.week),
        first_play=first, eligibility_at=terminal,
    )
    # Main/Q dates still derive from first play, while a player already
    # reaching the configured retirement limit during play is excluded.
    assert freeze_calendar_entry_slot(life, (schedule,), slot=1, public_ids=(schedule.edition_id,)).eligible == ()
    same_week = replace(schedule, eligibility_at=None)
    assert freeze_calendar_entry_slot(life, (same_week,), slot=1, public_ids=(schedule.edition_id,)).eligible == (
        (player.player_id, schedule.edition_id),
    )
    with pytest.raises(ValueError, match="reviewed Run play interval"):
        freeze_calendar_entry_slot(life, (replace(schedule, eligibility_at=life.week),), slot=1,
                                   public_ids=(schedule.edition_id,))
