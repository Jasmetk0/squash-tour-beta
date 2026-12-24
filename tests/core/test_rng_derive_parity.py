"""Exact bit-for-bit parity tests for DeterministicRng.derive hot-path caching."""

from __future__ import annotations

import random

import pytest

from beta_engine.core import DeterministicRng, Seed, SeedScope, derive_child_seed

pytestmark = pytest.mark.pr_critical

EDGE_SEEDS: tuple[int, ...] = (
    0,
    1,
    42,
    -1,
    2**64 - 1,
    2**127 - 1,
    (1 << 128) - 1,
    (1 << 130) + 17,
)

EDGE_PARTS: tuple[object, ...] = (
    "",
    "|",
    "|a|b|",
    "opening",
    "rally-effort",
    "příjem 🏟",
    "ü-ß 日本語",
    0,
    -1,
    -99999999999999999999,
    7,
    2**130,
    0.0,
    -0.0,
    1.5,
    1e-5,
    True,
    False,
    None,
    SeedScope.MATCH,
    ("tuple", 1),
)


def _assert_derive_matches(rng: DeterministicRng, seed: int, scope: SeedScope, parts: tuple[object, ...]) -> None:
    expected = derive_child_seed(seed, scope, *parts)
    assert rng.derive(scope, *parts) == expected
    assert rng.branch(scope, *parts).seed == expected


def test_derive_matches_reference_for_zero_to_five_parts() -> None:
    part_sets: tuple[tuple[object, ...], ...] = (
        (),
        ("initial-server",),
        ("set", 3),
        ("match-1", "player-a", "player-b"),
        ("rally", 2, 17, "ext"),
        ("a", "b", "c", "d", "e"),
    )
    for seed in EDGE_SEEDS:
        rng = DeterministicRng(seed)
        for scope in SeedScope:
            for parts in part_sets:
                _assert_derive_matches(rng, seed, scope, parts)


def test_derive_matches_reference_for_edge_values_and_seed_wrapper() -> None:
    for idx, seed in enumerate(EDGE_SEEDS):
        input_seed: Seed | int = Seed(seed) if idx % 2 else seed
        rng = DeterministicRng(input_seed)
        for part in EDGE_PARTS:
            _assert_derive_matches(rng, seed, SeedScope.MATCH, (part,))
            _assert_derive_matches(rng, seed, SeedScope.WEEK, (part, idx))
            _assert_derive_matches(rng, seed, SeedScope.SEASON, (idx, part, "|"))


def test_derive_cached_prefix_is_never_mutated_across_repeated_calls() -> None:
    seed = (1 << 127) + 987654321
    rng = DeterministicRng(seed)
    sequences: tuple[tuple[SeedScope, tuple[object, ...]], ...] = (
        (SeedScope.MATCH, ()),
        (SeedScope.MATCH, ("opening",)),
        (SeedScope.MATCH, ()),
        (SeedScope.MATCH, ("set", 1)),
        (SeedScope.MATCH, ("set", 1, "rally", 4)),
        (SeedScope.MATCH, ("|pipe|", "🏟")),
        (SeedScope.MATCH, ()),
        (SeedScope.SEASON, (2026,)),
        (SeedScope.WEEK, ()),
        (SeedScope.GLOBAL, ("x", "y")),
        (SeedScope.MATCH, ("opening",)),
    )
    first_pass = [rng.derive(scope, *parts) for scope, parts in sequences]
    second_pass = [rng.derive(scope, *parts) for scope, parts in sequences]
    reference = [derive_child_seed(seed, scope, *parts) for scope, parts in sequences]

    assert first_pass == reference
    assert second_pass == reference


def test_derive_accepts_seed_scope_subclass_keyed_by_value() -> None:
    class CustomScope(str):
        @property
        def value(self) -> str:
            return str(self)

    seed = 20261219
    rng = DeterministicRng(seed)
    custom = CustomScope("match")

    assert rng.derive(custom) == derive_child_seed(seed, custom)  # type: ignore[arg-type]
    assert rng.derive(custom, "a") == derive_child_seed(seed, custom, "a")  # type: ignore[arg-type]
    assert rng.derive(custom, "a", 2) == derive_child_seed(seed, custom, "a", 2)  # type: ignore[arg-type]
    assert rng.derive(SeedScope.MATCH, "a", 2) == derive_child_seed(seed, SeedScope.MATCH, "a", 2)


def test_derive_corpus_parity_randomized_deterministically() -> None:
    selector = random.Random(20261219)
    scopes = tuple(SeedScope)
    for _ in range(300):
        seed = selector.choice(EDGE_SEEDS)
        rng = DeterministicRng(seed)
        for _ in range(4):
            scope = selector.choice(scopes)
            arity = selector.randrange(0, 6)
            parts = tuple(selector.choice(EDGE_PARTS) for _ in range(arity))
            _assert_derive_matches(rng, seed, scope, parts)


def test_branch_draw_sequence_and_interleaved_derivation_parity() -> None:
    root_seed = 123456789012345
    rng = DeterministicRng(root_seed)
    child_seed = derive_child_seed(root_seed, SeedScope.MATCH, "set", 2)
    child = rng.branch(SeedScope.MATCH, "set", 2)
    ref_child = random.Random(child_seed.value)

    assert child.seed == child_seed
    assert [child.random() for _ in range(5)] == [ref_child.random() for _ in range(5)]
    assert child.derive(SeedScope.MATCH, "rally-effort", 7) == derive_child_seed(
        child_seed, SeedScope.MATCH, "rally-effort", 7
    )
    assert child.randint(1, 99) == ref_child.randint(1, 99)
    assert child.choice(("L", "R")) == ref_child.choice(("L", "R"))

    grandchild = child.branch(SeedScope.MATCH, "opening")
    grand_seed = derive_child_seed(child_seed, SeedScope.MATCH, "opening")
    assert grandchild.seed == grand_seed
    assert grandchild.uniform(0.0, 1.0) == random.Random(grand_seed.value).uniform(0.0, 1.0)


def test_deterministic_rng_uses_slots_and_preserves_seed_property() -> None:
    rng = DeterministicRng(Seed(777))
    assert not hasattr(rng, "__dict__")
    assert rng.__slots__ == ("_generator", "_prefix_hashers", "_seed", "_seed_text")
    assert rng.seed == Seed(777)



@pytest.mark.parametrize("as_first", [True, False])
def test_two_part_fast_path_uses_str_not_custom_format(as_first: bool) -> None:
    class CustomIdentity:
        def __str__(self) -> str:
            return "canonical|identity 🏟"

        def __format__(self, spec: str) -> str:
            return "different-format"

    class RejectFormatting:
        def __str__(self) -> str:
            return "canonical"

        def __format__(self, spec: str) -> str:
            raise AssertionError("seed identity must not invoke __format__")

    for part in (CustomIdentity(), RejectFormatting()):
        parts = (part, "other") if as_first else ("other", part)
        rng = DeterministicRng(42)
        for scope in SeedScope:
            # Exercise cold prefix, cached prefix, and branch seeds.
            for _ in range(2):
                _assert_derive_matches(rng, 42, scope, parts)
