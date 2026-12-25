"""The compiled match generator gives the seeds and values of DeterministicRng."""

import gc
import random
from contextlib import nullcontext

import pytest

from beta_engine.core.rng import DeterministicRng, match_rng, match_rng_source
from beta_engine.core.types import Seed, SeedScope
from beta_engine.experiment_gen2 import match_rng as switch
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from scripts import benchmark_match_engine as bench

try:
    from beta_engine.experiment_gen2 import _g2_canonical as native
except ImportError:
    native = None

# A module-level skip would precede the selection record of the CI telemetry.
compiled = pytest.mark.skipif(not hasattr(native, "match_rng"), reason="Compiled extension is not built")
MATCH = SeedScope.MATCH
EDGES = (0, 1, 2**32 - 1, 2**32, 2**64, 2**96 - 1, 2**96, 2**127, 2**128 - 1, 10**9, 10**18, 10**27 + 5)


def pair(value):
    return native.match_rng(Seed(value)), DeterministicRng(value)


def same(native_value, reference):
    assert type(native_value) is type(reference)
    assert repr(native_value) == repr(reference)


@compiled
@pytest.mark.parametrize("value", EDGES)
def test_first_and_later_draws_of_every_seed_width(value):
    ours, reference = pair(value)
    same(ours.seed, reference.seed)
    for _ in range(1300):  # past two complete MT19937 states
        same(ours.random(), reference.random())


@compiled
def test_derived_seeds_match_for_every_kind_of_part_and_message_length():
    source = random.Random(20261223)
    parts = ("a", "", "č|ř😀", 0, -7, 2**63 - 1, 2**63, -(2**70), None, 1.5, True, MATCH, "x" * 200)
    for number in range(4000):
        ours, reference = pair(source.getrandbits(source.randint(1, 128)))
        scope = source.choice(tuple(SeedScope))
        chosen = [source.choice(parts) for _ in range(source.randint(0, 4))]
        chosen += ["y" * number] if number < 300 else []  # every BLAKE2b block boundary
        same(ours.derive(scope, *chosen), reference.derive(scope, *chosen))
        same(ours.branch(scope, *chosen).seed, reference.branch(scope, *chosen).seed)


@compiled
def test_mixed_draws_keep_the_position_in_the_sequence():
    source = random.Random(5)
    for _ in range(1500):
        ours, reference = pair(source.getrandbits(128))
        for _ in range(source.randint(1, 6)):
            kind = source.randint(0, 4)
            if kind == 0:
                same(ours.random(), reference.random())
            elif kind == 1:
                low, high = source.choice(((-0.38, 0.38), (30, 90), (0, 0), (5.5, 9.5), (0.0, -0.0), (1, 2.5)))
                same(ours.uniform(low, high), reference.uniform(low, high))
            elif kind == 2:
                values = tuple(range(source.randint(1, 70)))
                same(ours.choice(values), reference.choice(values))
            elif kind == 3:
                low = source.randint(-9, 9)
                high = low + source.choice((0, 1, 7, 8, 255, 256, 70000))
                same(ours.randint(low, high), reference.randint(low, high))
            else:  # deriving never moves the generator
                same(ours.branch(MATCH, "c").random(), reference.branch(MATCH, "c").random())


@compiled
def test_calls_outside_the_supported_range_fail_instead_of_differing():
    assert native.match_rng(Seed(-1)) is None
    assert native.match_rng(Seed(2**128)) is None
    ours, _ = pair(3)
    with pytest.raises(IndexError):
        ours.choice(())
    with pytest.raises(ValueError):
        ours.randint(2, 1)
    with pytest.raises(ValueError):
        ours.randint(0, 2**40)
    with pytest.raises(TypeError):
        ours.uniform("0", 1.0)
    with pytest.raises(TypeError):
        ours.branch()
    with pytest.raises(UnicodeEncodeError):
        ours.branch(MATCH, "\ud800")
    with pytest.raises(TypeError):
        type(ours)()


@compiled
def test_first_randoms_of_many_children_equal_their_own_branches():
    source = random.Random(20261224)
    for count in [*range(33), *range(33)]:
        ours, reference = pair(source.getrandbits(source.choice((8, 32, 64, 96, 128))))
        children = [("č", source.randint(-9, 2**40), "x" * source.randint(0, 150))[:source.randint(0, 3)]
                    for _ in range(count)]
        before = ours.branch(MATCH, "same").random()
        assert ours.first_randoms(MATCH, *children) == reference.first_randoms(MATCH, *children) == tuple(
            reference.branch(MATCH, *parts).random() for parts in children)
        assert ours.branch(MATCH, "same").random() == before
        same(ours.random(), reference.random())


@compiled
def test_first_randoms_rejects_wrong_calls():
    ours, _ = pair(3)
    with pytest.raises(ValueError):
        ours.first_randoms(MATCH, *[("a",)] * 33)
    for children in ((["a"],), ("a",), (("a",), None)):
        with pytest.raises(TypeError):
            ours.first_randoms(MATCH, *children)
    with pytest.raises(TypeError):
        ours.first_randoms()
    with pytest.raises(UnicodeEncodeError):
        ours.first_randoms(MATCH, ("a",), ("\ud800",))


@compiled
def test_verify_mode_catches_a_differing_batch():
    class Wrong:
        seed = Seed(3)

        def first_randoms(self, scope, *children):
            return (0.5,) * len(children)

    checked = switch.CheckedRng(native.match_rng(Seed(3)), DeterministicRng(3))
    assert checked.first_randoms(MATCH, ("a",)) == DeterministicRng(3).first_randoms(MATCH, ("a",))
    with pytest.raises(G2IntegrityError, match="differs"):
        switch.CheckedRng(Wrong(), DeterministicRng(3)).first_randoms(MATCH, ("a",))


def outputs():
    cases = bench.match_set()[:6]
    results = [bench.production_match(*case) for case in cases[:3]]
    return bench.digest(results + [bench.lab_match(*case) for case in cases[3:]] + bench.edge_case_outputs())


@compiled
@pytest.mark.parametrize("mode", ["1", "verify"])
def test_complete_matches_are_byte_identical(monkeypatch, mode):
    monkeypatch.delenv(switch.FLAG, raising=False)
    with switch.active_match_rng():
        assert match_rng_source.get() is None
        expected = outputs()
    monkeypatch.setenv(switch.FLAG, mode)
    created = []
    source = switch.configured_match_rng()

    def recorded(seed):
        created.append(source(seed))
        return created[-1]

    monkeypatch.setattr(switch, "configured_match_rng", lambda **_: recorded)
    with switch.active_match_rng():
        assert outputs() == expected
    expected_type = type(native.match_rng(Seed(0))) if mode == "1" else switch.CheckedRng
    assert created and {type(generator) for generator in created} == {expected_type}
    assert match_rng_source.get() is None


@compiled
def test_verification_fails_on_the_first_difference(monkeypatch):
    monkeypatch.setenv(switch.FLAG, "verify")
    checked = switch.CheckedRng(native.match_rng(Seed(1)), DeterministicRng(1))
    assert checked.branch(MATCH, "a").random() == DeterministicRng(1).branch(MATCH, "a").random()
    checked._native.random()
    with pytest.raises(G2IntegrityError):
        checked.random()
    with pytest.raises(G2IntegrityError):
        switch.CheckedRng._same(0.0, -0.0)
    with pytest.raises(G2IntegrityError):
        switch.CheckedRng(native.match_rng(Seed(1)), DeterministicRng(2))


@compiled
def test_replay_computes_matches_without_the_compiled_generator(monkeypatch):
    monkeypatch.setenv(switch.FLAG, "1")
    assert switch.configured_match_rng() is native.match_rng
    assert switch.configured_match_rng(replay=True) is None
    monkeypatch.setenv(switch.FLAG, "verify")
    assert isinstance(switch.configured_match_rng(replay=True)(Seed(1)), switch.CheckedRng)


def test_ordinary_class_stays_without_a_source_or_after_a_draw():
    rng = DeterministicRng(7)
    assert match_rng(rng) is rng
    token = match_rng_source.set(lambda seed: None)
    try:
        assert match_rng(rng) is rng
        match_rng_source.set(lambda seed: "replacement")
        assert match_rng(rng) == "replacement"
        rng.random()
        assert match_rng(rng) is rng
    finally:
        match_rng_source.reset(token)


def test_switch_is_opt_in_and_verification_needs_the_extension(monkeypatch):
    monkeypatch.delenv(switch.FLAG, raising=False)
    assert switch.configured_match_rng() is None
    monkeypatch.setenv(switch.FLAG, "true")
    assert switch.configured_match_rng() is None
    import beta_engine.experiment_gen2 as package

    monkeypatch.setattr(package, "_g2_canonical", object(), raising=False)
    monkeypatch.setenv(switch.FLAG, "1")
    assert switch.configured_match_rng() is None
    monkeypatch.setenv(switch.FLAG, "verify")
    with pytest.raises(RuntimeError, match="requires the compiled extension"):
        switch.configured_match_rng()


@pytest.mark.parametrize("paused", [False, True])
def test_a_runtime_step_uses_both_switches_and_restores_the_process(monkeypatch, paused):
    from beta_engine.experiment_gen2.runtime_l2 import L2Runtime, _freeze_heap
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    seen = []

    class Base:
        def __enter__(self):
            seen.append(gc.isenabled())

        def __exit__(self, *_):
            _freeze_heap(collect=True)  # as the real scope ends
            seen.append(gc.isenabled())

    marker = object()
    monkeypatch.setattr(switch, "configured_match_rng", lambda **_: marker)
    monkeypatch.setattr(L2Runtime, "_step_scope", lambda self: Base())
    monkeypatch.setattr(L5Runtime, "_l5_patches", lambda self: nullcontext())
    if paused:
        monkeypatch.setenv("SQUASH_GEN2_STEP_GC_PAUSE", "1")
    else:
        monkeypatch.delenv("SQUASH_GEN2_STEP_GC_PAUSE", raising=False)
    runtime = object.__new__(L5Runtime)
    try:
        with pytest.raises(LookupError), runtime._step_scope():
            assert match_rng_source.get() is marker
            raise LookupError
    finally:
        gc.unfreeze()
    assert seen == [not paused, not paused]
    assert gc.isenabled()
    assert match_rng_source.get() is None
