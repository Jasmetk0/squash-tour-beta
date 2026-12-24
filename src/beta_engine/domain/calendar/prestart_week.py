"""Calendar dates strictly before the first Run week. Never a simulation cursor."""

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput


class PrestartWeek(FrozenInput):
    schema_version: Literal["prestart_week.v1"] = "prestart_week.v1"
    calendar: RunCalendar
    calendar_year: int = Field(ge=0)
    year_week: int = Field(ge=1)

    @property
    def ordinal(self) -> int:
        return (
            (self.calendar_year - self.calendar.start_year)
            * self.calendar.weeks_per_year
            + self.year_week
            - self.calendar.season_start_year_week
        )

    @model_validator(mode="after")
    def historical(self):
        if self.year_week > self.calendar.weeks_per_year or self.ordinal >= 0:
            raise ValueError("Expected an actual calendar week before Run opening")
        return self


def entry_position(clock: RunCalendar, ordinal: int) -> RunWeekPosition | PrestartWeek:
    if ordinal < 0:
        year, index = divmod(
            ordinal + clock.season_start_year_week - 1, clock.weeks_per_year
        )
        return PrestartWeek(
            calendar=clock, calendar_year=clock.start_year + year, year_week=index + 1
        )
    season, index = divmod(ordinal, clock.weeks_per_year)
    return RunWeekPosition(calendar=clock, season_index=season, week=index + 1)
