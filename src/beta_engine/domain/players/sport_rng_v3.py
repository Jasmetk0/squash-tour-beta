"""Explicit sport-rng.v3 player streams for opted-in native careers.

The sporting player key must survive renaming, Restore and Fork. An ordinal
is elapsed weeks from the Run origin, including negative pre-start weeks.
No Run, Branch, command, package or policy object enters this interface.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import Field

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
    def level_digest(self) -> str:
        return self._digest("self.level")

    def group_digest(self, group: str) -> str:
        return self._digest("self.group", _name(group))

    def attribute_digest(self, attribute: str) -> str:
        return self._digest("self.attribute", _name(attribute))

    def weekly_digest(self, ordinal: int) -> str:
        return self._digest("self.week", _ordinal(ordinal))


class SportStream(FrozenInput):
    """Provenance carried by lifecycle records and positive Turn Pro evidence."""

    version: Literal["sport-rng.v3"]
    seed: int = Field(ge=0, lt=1 << 63)

    def player(self, key: str) -> PlayerRandomV3:
        return PlayerRandomV3(seed=self.seed, player_key=key)


def selected_stream(version, seed):
    if version is None or version == "logical-week.v2":
        return None
    return SportStream(version=version, seed=seed)


def world_stream(world):
    return selected_stream(getattr(world, "weekly_rng", None), getattr(world, "bootstrap_seed", None))
