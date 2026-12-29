"""Ordinary Ranking changes are effective at the named Official publication."""
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput, OfficialRankingPolicy

INITIAL = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)


class RankingChange(FrozenInput):
    effective_week: RunWeekPosition
    ranking: OfficialRankingPolicy


class RankingTimeline(FrozenInput):
    basis: Literal["official-publication.v1"]
    template_id: str = Field(min_length=1, max_length=160)
    revision: int = Field(ge=1)
    changes: tuple[RankingChange, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def ordered_versions(self):
        previous = -1
        policies = {INITIAL.policy_id: INITIAL}
        for change in self.changes:
            self.require_clock(change.effective_week.calendar)
            if change.effective_week.ordinal <= previous:
                raise ValueError("RANKING_CHANGE_ORDER")
            previous = change.effective_week.ordinal
            rule = change.ranking
            if policies.setdefault(rule.policy_id, rule) != rule:
                raise ValueError("RANKING_POLICY_CONFLICT")
        return self

    def require_clock(self, calendar):
        if self.changes[0].effective_week.calendar != calendar:
            raise ValueError("RANKING_CHANGE_CLOCK")

    def at(self, publication):
        self.require_clock(publication.calendar)
        for change in reversed(self.changes):
            if change.effective_week.ordinal <= publication.ordinal:
                return change.ranking
        return INITIAL

    def preview(self):
        previous = INITIAL
        rows = []
        for change in self.changes:
            week = change.effective_week
            rows.append({
                "publication": week.ordinal, "season_index": week.season_index, "week": week.week,
                "previous_best_n": previous.best_n, "policy": change.ranking.model_dump(mode="json"),
                "mid_season": week.week != 1,
            })
            previous = change.ranking
        return rows
