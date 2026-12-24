"""Reviewed policy expectations at the referenced Entry publication.

Never supplies a snapshot, selects results or changes the live Tour policy.
"""
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput, OfficialRankingPolicy


class EntryRankingPeriod(FrozenInput):
    first: PrestartWeek | RunWeekPosition
    last: PrestartWeek | RunWeekPosition
    policy: OfficialRankingPolicy
    evidence_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def check_range(self):
        if self.first.calendar != self.last.calendar or self.first.ordinal > self.last.ordinal:
            raise ValueError("ENTRY_RANKING_PERIOD_INVALID")
        return self


class EntryRankingTemplate(FrozenInput):
    basis: Literal["entry-publication.v1"]
    template_id: str = Field(min_length=1, max_length=160)
    revision: int = Field(ge=1)
    periods: tuple[EntryRankingPeriod, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_periods(self):
        clock = self.periods[0].first.calendar
        previous = None
        definitions = {}
        for period in self.periods:
            if period.first.calendar != clock:
                raise ValueError("ENTRY_RANKING_CLOCK_MISMATCH")
            if previous is not None and previous >= period.first.ordinal:
                raise ValueError("ENTRY_RANKING_UNORDERED_OR_OVERLAPPING")
            previous = period.last.ordinal
            policy = period.policy
            if definitions.setdefault(policy.policy_id, policy) != policy:
                raise ValueError("ENTRY_RANKING_POLICY_CONFLICT")
        return self

    def at_publication(self, week):
        if week.calendar != self.periods[0].first.calendar:
            raise ValueError("ENTRY_RANKING_CLOCK_MISMATCH")
        for period in self.periods:
            if period.first.ordinal <= week.ordinal <= period.last.ordinal:
                return period
        raise ValueError("ENTRY_RANKING_PERIOD_MISSING")

    def require_publication(self, week, policy):
        period = self.at_publication(week)
        if period.policy != policy:
            raise ValueError("ENTRY_RANKING_PUBLICATION_MISMATCH")
        return period
