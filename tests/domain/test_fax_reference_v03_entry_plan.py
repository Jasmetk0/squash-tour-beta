"""Typed FAX preseason coordinates; no claimed public or ranking execution."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from beta_engine.application.fax_reference_v03_entry_plan import (
    build_fax_v03_preseason_plan,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming, entry_window_at, resolve_entry_timing,
)

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]
SOURCE = Path(__file__).resolve().parents[1] / "support" / "fax_reference_season_v03.json"


@pytest.fixture
def design():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def position(calendar, season_index, week):
    return RunWeekPosition(calendar=calendar, season_index=season_index, week=week)


@pytest.mark.parametrize("target", [1, 2])
def test_all_76_announced_together_and_75_ordinary_windows_use_run_clock(design, target):
    clock = RunCalendar.fax_default(start_year=1999, season_count=3)
    original = deepcopy(design)
    plan = build_fax_v03_preseason_plan(
        design=design, calendar=clock, target_season_index=target,
    )
    assert design == original
    assert plan == build_fax_v03_preseason_plan(
        design=design, calendar=clock, target_season_index=target,
    )
    assert plan.announcement == position(clock, target - 1, 56)
    assert len(set(plan.announced_event_ids)) == len(plan.announced_event_ids) == 76
    assert set(plan.announced_event_ids) == {
        f"FAX-V03-{row['id']}" for row in [*design["editions"], design["finals"]]
    }
    assert len(plan.ordinary) == 75
    assert plan.finals_event_id == "FAX-V03-WTF"
    assert plan.finals_race_cutoff == position(clock, target, 55)
    before_start = []
    earliest = []
    for row, item in zip(design["editions"], plan.ordinary, strict=True):
        assert item.event_id == f"FAX-V03-{row['id']}"
        assert item.event_id != plan.finals_event_id
        assert item.timing.main_duration_weeks == 2
        assert item.timing.qualification_duration_weeks == 1
        assert item.timing.ranking_publication_override is None
        assert item.timing.final_commitment is None
        assert EditionEntryTiming.model_validate_json(item.timing.model_dump_json()) == item.timing
        zero = target * 61
        for key, actual in (
            ("main_open", item.timing.main_open),
            ("main_close", item.main_close),
            ("qualification_open", item.qualification_open),
            ("qualification_close", item.qualification_close),
            ("stabilization_start", item.stabilization_start),
            ("stabilization_end", item.stabilization_end),
            ("draw", item.draw),
        ):
            assert actual.calendar == clock
            assert actual.ordinal == zero + row["entry_weeks"][key] - 1
        assert item.first_play == position(
            clock, target, (row["qualification_round_days"][0] - 1) // 7 + 1,
        )
        assert item.ranking_completed_week.ordinal == item.main_close.ordinal - 1
        assert item.ranking_publication_week == item.main_close
        assert plan.announcement.ordinal <= item.timing.main_open.ordinal - 1
        resolved = resolve_entry_timing(item.timing, item.first_play)
        assert entry_window_at(resolved, plan.announcement) == "not_open"
        assert entry_window_at(resolved, item.timing.main_open) == "main"
        assert entry_window_at(resolved, item.main_close) == "main"
        assert entry_window_at(resolved, item.qualification_open) == "qualification"
        assert entry_window_at(resolved, item.qualification_close) == "qualification"
        assert entry_window_at(resolved, item.stabilization_start) == "all_entries_closed"
        assert entry_window_at(resolved, item.draw) == "all_entries_closed"
        if item.timing.main_open.season_index < target:
            before_start.append(row["id"])
        if item.timing.main_open.ordinal == plan.announcement.ordinal + 1:
            earliest.append(row["id"])
    assert before_start == ["B01", "B02", "S01", "B03", "G01", "S02", "B04", "S03", "D01"]
    assert earliest == ["B01", "B02", "S01", "G01"]


def test_first_edition_crosses_real_season_boundary_without_week_zero(design):
    clock = RunCalendar.fax_default(start_year=1999, season_count=2)
    item = build_fax_v03_preseason_plan(
        design=design, calendar=clock, target_season_index=1,
    ).ordinary[0]
    assert item.event_id == "FAX-V03-B01"
    assert item.timing.main_open == position(clock, 0, 57)
    assert item.main_close == position(clock, 0, 58)
    assert item.qualification_open == item.qualification_close == position(clock, 0, 59)
    assert item.stabilization_start == position(clock, 0, 60)
    assert item.stabilization_end == position(clock, 1, 1)
    assert item.draw == position(clock, 1, 2)
    assert item.first_play == position(clock, 1, 3)
    assert item.ranking_completed_week == position(clock, 0, 57)
    assert item.ranking_publication_week == position(clock, 0, 58)


@pytest.mark.parametrize("target", [0, -1, 2, True])
def test_no_fabricated_previous_season_or_out_of_horizon_position(design, target):
    with pytest.raises(ValueError):
        build_fax_v03_preseason_plan(
            design=design, calendar=RunCalendar.fax_default(season_count=2),
            target_season_index=target,
        )


@pytest.mark.parametrize("calendar", [
    RunCalendar.earth_default(),
    RunCalendar(61, 1, 1999, 2),
    RunCalendar.legacy_fax(),
])
def test_foreign_or_legacy_clock_is_not_reinterpreted(design, calendar):
    with pytest.raises(ValueError, match="explicit W61/O37"):
        build_fax_v03_preseason_plan(
            design=design, calendar=calendar, target_season_index=1,
        )


def test_change_to_reviewed_source_refused_before_any_plan(design):
    design["calendar"]["announcement_relative_week"] = 1
    with pytest.raises(ValueError, match="Unreviewed"):
        build_fax_v03_preseason_plan(
            design=design, calendar=RunCalendar.fax_default(season_count=2),
            target_season_index=1,
        )
