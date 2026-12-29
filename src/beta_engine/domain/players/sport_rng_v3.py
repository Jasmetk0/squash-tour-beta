"""Explicit sport-rng.v3 player streams for opted-in native careers.

The sporting player key must survive renaming, Restore and Fork. An ordinal
is elapsed weeks from the Run origin, including negative pre-start weeks.
No Run, Branch, command, package or policy object enters this interface.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from pydantic import Field

from beta_engine.core.sport_arithmetic import Numerics
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash

VERSION = "sport-rng.v3"


def _ordinal(value: int) -> int:
    if type(value) is not int:
        raise ValueError("Expected a signed logical week")
    return value


def _name(value: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError("Expected a non-empty sporting key")
    return value


def _uniform(digest: str) -> float:
    # First 52 bits, exactly representable and strictly below 1.
    return int(digest[:13], 16) / (1 << 52)


@dataclass(frozen=True, slots=True, kw_only=True)
class PlayerRandomV3:
    """Stateless player draws. The seed has the native generation request's range."""

    seed: int
    player_key: str

    def __post_init__(self) -> None:
        if type(self.seed) is not int or not 0 <= self.seed < 1 << 63:
            raise ValueError("Invalid native generation seed")
        _name(self.player_key)

    def _digest(self, purpose: str, *coordinates: str | int) -> str:
        return canonical_hash([VERSION, self.seed, purpose, self.player_key, *coordinates])

    def opening_draw(self) -> float:
        return _uniform(self._digest("pro.open"))

    def weekly_draw(self, ordinal: int) -> float:
        return _uniform(self._digest("pro.week", _ordinal(ordinal)))

    def opening_token(self) -> str:
        return self._digest("nr.open")

    def entry_token(self, ordinal: int) -> str:
        return self._digest("nr.entry", _ordinal(ordinal))

    # The numerical policy is independent of the digest contract.
    def trait_seed(self) -> str:
        return self._digest("cohort.personality")[:32]

    def level_digest(self) -> str:
        return self._digest("self.level")

    def group_digest(self, group: str) -> str:
        return self._digest("self.group", _name(group))

    def attribute_digest(self, attribute: str) -> str:
        return self._digest("self.attribute", _name(attribute))

    def weekly_digest(self, ordinal: int) -> str:
        return self._digest("self.week", _ordinal(ordinal))


class Personality(FrozenInput):
    professionalism: float
    ambition: float
    travel_tolerance: float
    schedule_aggression: float
    injury_proneness: float
    resilience: float


@lru_cache(maxsize=2048)
def cohort_personality(stream, pid):
    """Reuse the opening distribution without inventing legacy potential or growth."""
    from beta_engine.core.portable_rng_v3 import PortableRngV3
    from beta_engine.core.types import Seed
    from beta_engine.domain.players.initial_pool import InitialPlayerPoolGenerator

    if not pid.startswith("PR-"):
        raise ValueError("Expected a native prospect")
    rng = PortableRngV3(Seed(int(stream.player(pid).trait_seed(), 16)))
    return Personality(**InitialPlayerPoolGenerator.personality(rng))


def verify_cohort_traits(stream, row):
    pid = row["prospect_id"]
    expected = cohort_personality(stream, pid)
    if (row.get("trait_seed") != stream.player(pid).trait_seed()
            or row.get("traits", {}).get("personality") != expected.model_dump(mode="json")):
        raise ValueError("Prospect personality differs from the recorded sporting stream")


class SportStream(FrozenInput):
    """Provenance carried by lifecycle records and positive Turn Pro evidence."""

    version: Literal["sport-rng.v3"]
    numerics: Numerics | None = Field(default=None, exclude_if=lambda v: v is None)
    seed: int = Field(ge=0, lt=1 << 63)

    def player(self, key: str) -> PlayerRandomV3:
        return PlayerRandomV3(seed=self.seed, player_key=key)


def selected_stream(version, seed, numerics=None):
    if version is None or version == "logical-week.v2":
        if numerics is not None:
            raise ValueError("Explicit sport-rng.v3 required for candidate numerics")
        return None
    return SportStream(version=version, seed=seed, numerics=numerics)


def world_stream(world):
    return selected_stream(getattr(world, "weekly_rng", None), getattr(world, "bootstrap_seed", None),
                           getattr(world, "numerics", None))
