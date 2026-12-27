"""Immutable tournament binding to one published Official Ranking snapshot."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator
from beta_engine.domain.canonical_records import ascii_model_hash
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.replay_scope import identity_value

from beta_engine.domain.rankings.official import (
    FrozenInput,
    OfficialRankingSnapshot,
    RankingWeek,
)


class TournamentRankingSnapshotAuthority(FrozenInput):
    """One event-scoped ranking snapshot used across its Entry/Draw process."""

    schema_version: Literal["tournament_ranking_snapshot_authority.v1", "tournament_ranking_snapshot_authority.v2"] = (
        "tournament_ranking_snapshot_authority.v1"
    )
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    ranking_week: RankingWeek | RunWeekPosition
    ranking_snapshot: OfficialRankingSnapshot | CalendarOfficialRankingSnapshot
    adopted_by_command_id: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def validate_scope_and_week(self) -> "TournamentRankingSnapshotAuthority":
        calendar_bound = self.schema_version.endswith(".v2")
        if calendar_bound != isinstance(self.ranking_snapshot, CalendarOfficialRankingSnapshot):
            raise ValueError("Calendar ranking binding requires explicit v2")
        if calendar_bound != isinstance(self.ranking_week, RunWeekPosition):
            raise ValueError("Ranking week type differs from the snapshot authority version")
        if calendar_bound:
            if (self.ranking_snapshot.run_id, self.ranking_snapshot.branch_id,
                self.ranking_snapshot.week.season_index, self.ranking_snapshot.week.week,
                self.ranking_snapshot.run_calendar) != (self.run_id, self.branch_id,
                self.ranking_week.season_index, self.ranking_week.week,
                self.ranking_week.calendar.to_metadata()):
                raise ValueError("Calendar ranking binding scope/time mismatch")
            return self
        if (
            self.ranking_snapshot.run_id,
            self.ranking_snapshot.branch_id,
            self.ranking_snapshot.week,
        ) != (self.run_id, self.branch_id, self.ranking_week):
            raise ValueError(
                "Tournament Ranking Snapshot authority scope/week differs from "
                "the published Official Ranking snapshot"
            )
        return self

    @property
    def ranking_snapshot_fingerprint(self) -> str:
        return self.ranking_snapshot.fingerprint

    @property
    def fingerprint(self) -> str:
        # The embedded complete ranking makes this hash proportional to the
        # classified players; a replay scope computes it once per object.
        return identity_value(self, "fingerprint", self._fingerprint)

    def _fingerprint(self) -> str:
        return ascii_model_hash(self)
