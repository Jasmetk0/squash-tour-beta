"""Explicit applicability of an existing fixed award table, independent of ranking expiry."""
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.knockout_award_template import KnockoutAwardTemplate


class AwardTemplatePeriod(FrozenInput):
    """Inclusive weeks for a package explicitly using the final planned Main week."""

    basis: Literal["scheduled-main-end.v1"]
    category_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    format_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    first: RunWeekPosition
    last: RunWeekPosition
    award: KnockoutAwardTemplate
    evidence_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def check_period(self):
        if self.first.calendar != self.last.calendar or self.first.ordinal > self.last.ordinal:
            raise ValueError("AWARD_PERIOD_INVALID")
        return self


def validate_award_periods(periods, clock):
    """Adjacent windows may meet between weeks. Never select by import order."""
    ends = {}
    definitions = {}
    for period in sorted(periods, key=lambda row: row.first.ordinal):
        if period.first.calendar != clock:
            raise ValueError("AWARD_PERIOD_CLOCK_MISMATCH")
        key = period.category_id, period.format_fingerprint
        if ends.get(key, -1) >= period.first.ordinal:
            raise ValueError("AWARD_PERIOD_OVERLAP")
        ends[key] = period.last.ordinal
        award = period.award
        if definitions.setdefault((award.template_id, award.revision), award) != award:
            raise ValueError("AWARD_PERIOD_REVISION_CONFLICT")


def resolve_award_period(periods, *, category_id, format_fingerprint, schedule):
    """Return one exact period. No nearest-year substitution or implicit category."""
    at = schedule.main[-1].week
    found = [row for row in periods
             if row.category_id == category_id and row.format_fingerprint == format_fingerprint
             and row.first.calendar == at.calendar and row.first.ordinal <= at.ordinal <= row.last.ordinal]
    if len(found) != 1:
        raise ValueError("AWARD_PERIOD_NOT_UNIQUE_OR_MISSING")
    return found[0]
