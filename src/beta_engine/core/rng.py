"""Deterministic RNG service and explicit seed hierarchy helpers.

This module intentionally centralizes pseudo-random behavior so future simulation
logic can depend on injected RNG instances rather than ambient randomness.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Callable, MutableSequence, Sequence
from contextvars import ContextVar
from typing import Any, TypeVar

from beta_engine.core.sport_arithmetic import portable_draws
from beta_engine.core.types import Seed, SeedPath, SeedScope

T = TypeVar("T")

_blake2b = hashlib.blake2b
_int_from_bytes = int.from_bytes


class DeterministicRng:
    """Seeded RNG wrapper with deterministic child-seed derivation."""

    __slots__ = ("_generator", "_prefix_hashers", "_seed", "_seed_text")

    def __init__(self, seed: Seed | int):
        self._seed = seed if isinstance(seed, Seed) else Seed(int(seed))
        # Created on first draw from the same seed: identical state and
        # sequence. Many child RNGs only derive further seeds and never draw.
        self._generator: random.Random | None = None
        # Decimal text and per-scope blake2b prefix state, populated lazily on
        # first child derivation so draw-only leaf RNGs pay zero allocations.
        self._seed_text: str | None = None
        self._prefix_hashers: dict[str | tuple[str], Any] | None = None

    @property
    def _random(self) -> random.Random:
        generator = self._generator
        if generator is None:
            if portable_draws.get():
                from beta_engine.core.portable_rng_v3 import PortableRngV3

                # Existing non-match consumers keep their sporting seed paths.
                # MT input is the magnitude for signed legacy command seeds.
                generator = PortableRngV3(Seed(abs(self._seed.value)))
            else:
                generator = random.Random(self._seed.value)
            self._generator = generator
        return generator

    @property
    def seed(self) -> Seed:
        """Return this RNG's typed seed."""

        return self._seed

    def random(self) -> float:
        """Return a deterministic float in [0.0, 1.0)."""

        return self._random.random()

    def randint(self, a: int, b: int) -> int:
        """Return deterministic integer N such that a <= N <= b."""

        return self._random.randint(a, b)

    def uniform(self, a: float, b: float) -> float:
        """Return deterministic float N such that a <= N <= b."""

        return self._random.uniform(a, b)

    def choice(self, sequence: Sequence[T]) -> T:
        """Return a deterministic element from a non-empty sequence."""

        return self._random.choice(sequence)

    def shuffle(self, sequence: MutableSequence[T]) -> None:
        """In-place deterministic shuffle for mutable sequences."""

        self._random.shuffle(sequence)

    def _build_pipe_hasher(self, scope_value: str) -> Any:
        text = self._seed_text
        if text is None:
            text = self._seed_text = str(self._seed.value)
        pipe = _blake2b(f"v1|{scope_value}|{text}|".encode(), digest_size=16)
        cache = self._prefix_hashers
        if cache is None:
            cache = self._prefix_hashers = {}
        cache[scope_value] = pipe
        return pipe

    def _derive_zero_part(self, scope_value: str) -> Seed:
        cache = self._prefix_hashers
        if cache is None:
            cache = self._prefix_hashers = {}
        key = (scope_value,)
        cached = cache.get(key)
        if cached is not None:
            return cached
        text = self._seed_text
        if text is None:
            text = self._seed_text = str(self._seed.value)
        digest = _blake2b(f"v1|{scope_value}|{text}".encode(), digest_size=16).digest()
        zero_seed = Seed(_int_from_bytes(digest, "big"))
        cache[key] = zero_seed
        return zero_seed

    def derive(self, scope: SeedScope, *parts: object) -> Seed:
        """Derive a deterministic child seed for the given scope and identity parts."""

        # Matches ``derive_child_seed`` (the reference) bit-for-bit while reusing
        # this RNG's per-scope blake2b prefix state across child derivations.
        scope_value = scope.value
        count = len(parts)
        if count == 0:
            return self._derive_zero_part(scope_value)
        cache = self._prefix_hashers
        pipe = None if cache is None else cache.get(scope_value)
        if pipe is None:
            pipe = self._build_pipe_hasher(scope_value)
        hasher = pipe.copy()
        if count == 1:
            hasher.update(str(parts[0]).encode("utf-8"))
        elif count == 2:
            # The seed protocol uses str(part), not the object's __format__.
            # Joining explicit strings preserves that contract even for custom IDs.
            hasher.update("|".join((str(parts[0]), str(parts[1]))).encode("utf-8"))
        else:
            hasher.update("|".join(map(str, parts)).encode("utf-8"))
        return Seed(_int_from_bytes(hasher.digest(), "big"))

    def branch(self, scope: SeedScope, *parts: object) -> DeterministicRng:
        """Create a child RNG deterministically derived from this RNG's seed."""

        return DeterministicRng(self.derive(scope, *parts))

    def first_randoms(self, scope: SeedScope, *children: tuple[object, ...]) -> tuple[float, ...]:
        """``branch(scope, *parts).random()`` for every child, given as the tuple of its parts."""

        return tuple([self.branch(scope, *parts).random() for parts in children])


# Optional source of an equivalent generator for the many small draws of one
# match. It takes a Seed and may return None. ``DeterministicRng`` stays the
# reference: a replacement has to give the same seeds and the same values.
match_rng_source: ContextVar[Callable[[Seed], Any] | None] = ContextVar(
    "match_rng_source", default=None
)


def match_rng(rng: DeterministicRng) -> DeterministicRng:
    """Resolve a match fixture without consuming the caller’s generator."""

    source = match_rng_source.get()
    if source is None or type(rng) is not DeterministicRng:
        return rng
    # A legacy accelerator cannot resume a running cursor. The signed v3
    # fixture instead derives a new branch from the career and match seeds,
    # neither of which depends on draws already made on the parent.
    if rng._generator is not None and getattr(source, "sport_rng", None) is None:
        return rng
    replacement = source(rng.seed)
    return rng if replacement is None else replacement


def derive_child_seed(parent_seed: Seed | int, scope: SeedScope, *parts: object) -> Seed:
    """Derive a stable seed from parent seed, scope, and identity parts.

    Notes:
    - Uses a content hash rather than Python's hash() to avoid hash randomization.
    - The algorithm is intentionally versioned in the material prefix for stability.
    """

    normalized_parent = parent_seed if isinstance(parent_seed, Seed) else Seed(int(parent_seed))
    material = "|".join(["v1", scope.value, str(normalized_parent.value), *(str(p) for p in parts)])
    digest = hashlib.blake2b(material.encode("utf-8"), digest_size=16).digest()
    return Seed(int.from_bytes(digest, byteorder="big", signed=False))


def derive_season_seed(global_seed: Seed | int, season: int) -> Seed:
    """Derive season-level seed from global seed."""

    return derive_child_seed(global_seed, SeedScope.SEASON, season)


def derive_week_seed(season_seed: Seed | int, week: int) -> Seed:
    """Derive week-level seed from season seed."""

    return derive_child_seed(season_seed, SeedScope.WEEK, week)


def derive_match_seed(week_seed: Seed | int, match: str | int) -> Seed:
    """Derive match-level seed from week seed."""

    return derive_child_seed(week_seed, SeedScope.MATCH, match)


def derive_seed_hierarchy(global_seed: Seed | int, seed_path: SeedPath) -> dict[SeedScope, Seed]:
    """Build the standard global -> season -> week -> match hierarchy.

    Returned mapping includes keys up to the deepest level present in ``seed_path``.
    """

    seeds: dict[SeedScope, Seed] = {
        SeedScope.GLOBAL: global_seed if isinstance(global_seed, Seed) else Seed(int(global_seed))
    }
    season_seed = derive_season_seed(seeds[SeedScope.GLOBAL], seed_path.season)
    seeds[SeedScope.SEASON] = season_seed

    if seed_path.week is not None:
        week_seed = derive_week_seed(season_seed, seed_path.week)
        seeds[SeedScope.WEEK] = week_seed

        if seed_path.match is not None:
            seeds[SeedScope.MATCH] = derive_match_seed(week_seed, seed_path.match)

    return seeds
