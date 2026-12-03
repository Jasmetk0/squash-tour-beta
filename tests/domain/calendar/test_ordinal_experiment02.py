"""Exhaustive clock/ordinal equivalence and fail-closed boundary regression."""
import pytest
from beta_engine.domain.calendar.run_calendar import RunCalendar

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("calendar", [
    RunCalendar.legacy_fax(), RunCalendar.fax_default(), RunCalendar.earth_default(),
    RunCalendar(80, 57, 2040, 3), RunCalendar(7, 3, 2080, 2),
    RunCalendar(1, 1, 0, 1), RunCalendar.earth_default(season_count=2).extend_to(4),
])
def test_ordinal_matches_position_and_inverse(calendar):
    for season in range(calendar.season_count):
        for week in range(1, calendar.weeks_per_year + 1):
            position = calendar.season_to_calendar(season, week)
            ordinal = calendar.ordinal(season, week)
            assert ordinal == season * calendar.weeks_per_year + week - 1
            assert calendar.position_at_ordinal(ordinal) == position
            assert calendar.calendar_to_season(position.calendar_year, position.year_week) == position


@pytest.mark.parametrize("calendar", [RunCalendar.legacy_fax(), RunCalendar.earth_default(), RunCalendar(80, 57, 2040, 3)])
def test_ordinal_rejects_exactly_same_invalid_positions(calendar):
    class IntSubclass(int):
        pass

    for season, week in [(-1, 1), (calendar.season_count, 1), (0, 0),
                         (0, calendar.weeks_per_year + 1), (True, 1), (0, True),
                         (0.0, 1), (0, 1.0), ("0", 1), (0, "1"),
                         (None, 1), (0, None), (IntSubclass(0), 1),
                         (0, IntSubclass(1)), (-1, 0)]:
        with pytest.raises(ValueError) as old:
            calendar.season_to_calendar(season, week)
        with pytest.raises(ValueError) as new:
            calendar.ordinal(season, week)
        assert str(old.value) == str(new.value)


def test_ordinal_does_not_materialize_position(monkeypatch):
    from beta_engine.domain.calendar import run_calendar

    def forbidden(*args, **kwargs):
        raise AssertionError("ordinal must not allocate a RunCalendarPosition")

    monkeypatch.setattr(run_calendar, "RunCalendarPosition", forbidden)
    assert RunCalendar.fax_default().ordinal(1, 1) == 61
