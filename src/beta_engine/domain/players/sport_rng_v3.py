"""Candidate player streams for new native careers. No runtime dispatch yet.

The sporting player key must survive renaming, Restore and Fork. An ordinal
is elapsed weeks from the Run origin, including negative pre-start weeks.
No Run, Branch, command, package or policy object enters this interface.
"""

from dataclasses import dataclass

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

    # These are inputs to a future portable transform, not normal variates.
    def level_digest(self) -> str:
        return self._digest("self.level")

    def group_digest(self, group: str) -> str:
        return self._digest("self.group", _name(group))

    def attribute_digest(self, attribute: str) -> str:
        return self._digest("self.attribute", _name(attribute))

    def weekly_digest(self, ordinal: int) -> str:
        return self._digest("self.week", _ordinal(ordinal))
