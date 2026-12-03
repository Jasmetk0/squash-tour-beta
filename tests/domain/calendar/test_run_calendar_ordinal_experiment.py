"""Experimental parity contract: ordinal and calendar-position validation."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar


@pytest.mark.parametrize("calendar", [
    RunCalendar.earth_default(), RunCalendar.fax_default(),
    RunCalendar(6, 4, 0, 2), RunCalendar(1, 1, 0, 1),
    RunCalendar.legacy_fax(),
])
def test_ordinal_valid_positions_and_inverse(calendar):
    for season in range(calendar.season_count):
        for week in range(1, calendar.weeks_per_year + 1):
            ordinal = calendar.ordinal(season, week)
            assert ordinal == season * calendar.weeks_per_year + week - 1
            assert calendar.position_at_ordinal(ordinal) == calendar.season_to_calendar(season, week)


@pytest.mark.parametrize("calendar", [
    RunCalendar.earth_default(), RunCalendar.fax_default(),
    RunCalendar(6, 4, 0, 2), RunCalendar.legacy_fax(),
])
def test_ordinal_rejects_identically_to_position(calendar):
    seasons = [-1, 0, calendar.season_count, True, 1.0, "1", None]
    weeks = [-1, 0, calendar.weeks_per_year + 1, True, 1.0, "1", None, 1]
    for season in seasons:
        for week in weeks:
            try:
                calendar.season_to_calendar(season, week)
            except ValueError as expected:
                with pytest.raises(ValueError) as actual:
                    calendar.ordinal(season, week)
                assert str(actual.value) == str(expected)
            else:
                assert calendar.ordinal(season, week) == season * calendar.weeks_per_year + week - 1
