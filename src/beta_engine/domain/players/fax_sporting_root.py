"""Week-one population before any match. No standalone exhibition exists here."""

from typing import ClassVar, Literal

from pydantic import Field

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.sporting import (
    PlayerSportingBootstrapPolicy,
    PlayerSportingRecord,
)
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash


class FaxSportingRoot(FrozenInput):
    schema_version: Literal["fax_sporting_root.v1"] = "fax_sporting_root.v1"
    run_id: str
    branch_id: str
    week: RunWeekPosition
    source_saved_head: str = Field(min_length=1)
    source_initial_world_fingerprint: str
    source_health_fingerprint: str
    package_fingerprint: str
    publication_fingerprint: str
    bootstrap_policy: PlayerSportingBootstrapPolicy
    players: tuple[PlayerSportingRecord, ...]
    tournaments: ClassVar[tuple] = ()
    weekly_advances: ClassVar[tuple] = ()
    played_continuations: ClassVar[tuple] = ()
    week_events: ClassVar[tuple] = ()
    continuations: ClassVar[tuple] = ()
    closures: ClassVar[tuple] = ()

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))
