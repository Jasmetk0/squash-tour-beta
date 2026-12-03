"""RunCalendar ordinal fast path must retain exact clock validation."""
import pytest
from beta_engine.domain.calendar.run_calendar import RunCalendar


@pytest.mark.parametrize("width,offset", [(1,1),(8,4),(52,1),(61,37),(80,40)])
def test_ordinal_validates_without_allocating_calendar_position(monkeypatch, width, offset):
    clock = RunCalendar(width, offset, 2030, 3)

    def unexpected(*args, **kwargs):
        pytest.fail("ordinal constructed a calendar position")

    monkeypatch.setattr(RunCalendar, "season_to_calendar", unexpected)
    for season in range(3):
        for week in range(1, width+1):
            assert clock.ordinal(season, week) == season*width+week-1
    for season, week, message in (
        (-1,1,"season_index"),(3,1,"season_index"),(True,1,"season_index"),
        (0,0,"season_week"),(0,width+1,"season_week"),(0,True,"season_week"),
        (0,1.0,"season_week"),(0,"1","season_week"),
    ):
        with pytest.raises(ValueError, match=message):
            clock.ordinal(season, week)


def test_ordinal_preserves_subclass_validation_dispatch():
    class Override(RunCalendar):
        def season_to_calendar(self, season_index, season_week):
            raise ValueError("custom validation")

    with pytest.raises(ValueError, match="custom validation"):
        Override(52,1,2030,2).ordinal(0,1)
