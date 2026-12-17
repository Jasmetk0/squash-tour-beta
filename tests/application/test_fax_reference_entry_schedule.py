"""The approved timing boundaries are data for the disposable FAX Calendar only."""

from collections import Counter

import pytest

from beta_engine.application.fax_reference_entry_schedule import (
    operations_due,
    plan_regular_entries,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.edition_entry_timing import resolve_entry_timing
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def source(tmp_path):
    return _source(tmp_path).build_calendar().events, RunCalendar.fax_default()


def test_regular_dates_cover_only_005_through_079_without_calendar_writes(source):
    events, clock = source
    before = [e.model_dump_json() for e in events]
    plans = plan_regular_entries(events, clock)
    assert [p.event_id for p in plans] == [f"FAX-ACCEPT-WT-{n:03}" for n in range(5, 80)]
    assert plans == plan_regular_entries(list(reversed(events)), clock)
    assert Counter(p.phase for p in plans) == {
        "historical_entry": 3, "crosses_opening": 4, "live_entry": 68,
    }
    assert [e.model_dump_json() for e in events] == before
    for p in plans:
        assert p.announcement.ordinal + 1 == p.main_open.ordinal
        assert p.main_open.ordinal + 1 == p.main_close.ordinal
        assert p.ranking_completed_week == p.main_open
        assert p.ranking_publication_week == p.main_close
        assert p.main_close.ordinal + 1 == p.qualification.ordinal
        assert p.qualification.ordinal + 4 == p.draw.ordinal == p.play.ordinal - 1
        assert p.play.week == next(e.start_season_week for e in events if e.event_id == p.event_id)
    assert plans[-1].play.week == 60


def test_prestart_timing_matches_existing_entry_resolver_and_stops_before_live_q(source):
    plans = plan_regular_entries(*source)
    for p, expected in zip(plans[:3], [(32, 33, 34, 35, 3, 4)] * 2 + [(33, 34, 35, 36, 4, 5)], strict=True):
        assert (p.announcement.year_week, p.main_open.year_week, p.main_close.year_week,
                p.qualification.year_week, p.draw.week, p.play.week) == expected
        dates = resolve_entry_timing(p.prestart_timing(), p.play)
        assert dates["ranking_publication_week"] == p.ranking_publication_week
        assert dates["default_ranking_completed_week"] == p.ranking_completed_week
        assert dates["qualification_close"] == dates["final_commitment"] == p.qualification
    for p in plans[3:]:
        with pytest.raises(ValueError, match="in-Run"):
            p.prestart_timing()


def test_w1_needs_four_different_live_actions_without_looking_ahead(source):
    events, clock = source
    plans = plan_regular_entries(events, clock)
    assert plans[3].ranking_publication_week.year_week == 36
    assert plans[4].ranking_completed_week.year_week == plans[5].ranking_completed_week.year_week == 36
    assert plans[4].ranking_publication_week.week == plans[5].ranking_publication_week.week == 1
    assert plans[6].announcement.year_week == 36
    assert operations_due(plans, entry_position(clock, 0)) == {
        "announcement": ("FAX-ACCEPT-WT-012",),
        "main_open": ("FAX-ACCEPT-WT-011",),
        "main_close": ("FAX-ACCEPT-WT-009", "FAX-ACCEPT-WT-010"),
        "qualification": ("FAX-ACCEPT-WT-008",),
    }
    assert operations_due(plans, entry_position(clock, 2))["draw"] == (
        "FAX-ACCEPT-WT-005", "FAX-ACCEPT-WT-006",
    )
    assert operations_due(plans, entry_position(clock, 60)) == {}


@pytest.mark.parametrize("change", ["absent", "duplicate", "moved", "override", "wild_cards", "type"])
def test_changed_calendar_or_ambiguous_authority_fails_closed(source, change):
    events, clock = source
    event = next(e for e in events if e.event_id.endswith("-005"))
    remaining = [e for e in events if e != event]
    if change == "absent":
        changed = remaining
    elif change == "duplicate":
        changed = [*events, event]
    else:
        changes = {
            "moved": {"season_week": 5, "start_season_week": 5, "end_season_week": 5, "year_week": 41},
            "override": {"event_level_overrides": {**event.event_level_overrides, "entry_timing": {}}},
            "wild_cards": {"wild_cards": 3},
            "type": {"category": "FINALS"},
        }
        changed = [*remaining, event.model_copy(update=changes[change])]
    with pytest.raises(ValueError, match="FAX test Edition"):
        plan_regular_entries(changed, clock)


def test_wrong_run_clock_cannot_drive_the_schedule(source):
    events, clock = source
    other = RunCalendar.fax_default(start_year=2001)
    with pytest.raises(ValueError, match="test clock"):
        plan_regular_entries(events, other)
    with pytest.raises(ValueError, match="Foreign"):
        operations_due(plan_regular_entries(events, clock), entry_position(other, 0))
