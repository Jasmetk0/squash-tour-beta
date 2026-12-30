"""The compiled sport-math.v3 works in every ordinary build and equals Python bit by bit."""

import math
from random import Random

import pytest

from beta_engine.core import numerics_v3 as kernel
from beta_engine.domain.players.sport_rng_v3 import selected_stream
from beta_engine.experiment_gen2 import native_math


@pytest.fixture(scope="module")
def native():
    module = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    assert module.enable_sport_math(), "This build left the compiled arithmetic out"
    return module


def _same(result, expected):
    assert type(result) is type(expected)
    assert repr(result) == repr(expected)


def _magnitude(random, low, high):
    return math.ldexp(random.uniform(0.5, 1), random.randint(low, high))


def test_the_ordinary_build_accelerates_a_v3_career_but_never_its_replay(native, monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    stream = selected_stream("sport-rng.v3", 7, kernel.VERSION)
    assert native_math.accelerator(stream, replay=False) is not None
    assert native_math.accelerator(stream, replay=True) is None
    assert native_math.accelerator(selected_stream("sport-rng.v3", 7), replay=False) is None


@pytest.mark.parametrize("seed", range(4))
def test_random_inputs_of_all_magnitudes(native, seed):
    random, undecided = Random(seed), 0
    for _ in range(1500):
        sign = random.choice((-1, 1))
        for x in (random.uniform(-64, 64), sign * _magnitude(random, -99, 6)):
            _same(native.fast_exp(x), kernel.exp.__wrapped__(x))
        for x in (random.uniform(0.01, 1), _magnitude(random, -99, 100)):
            _same(native.fast_log(x), kernel.log.__wrapped__(x))
        exponent = random.choice((0.7, 2.2))
        for fill in (round(random.uniform(0.0001, 1), 8), _magnitude(random, -99, 0)):
            _same(native.fast_power(fill, exponent), kernel.stamina_power.__wrapped__(fill, exponent))
        angle = random.uniform(0, 2 * kernel.pi)
        _same(native.fast_cos(angle), kernel.cos(angle))
        for x in (random.uniform(0.01, 80), _magnitude(random, -52, 6)):
            root = native.fast_sqrt(x)
            undecided += root is None
            assert root is None or root.hex() == kernel.sqrt(x).hex()
    assert undecided < 10  # None asks Python where the estimate is not proven


def test_both_sides_of_every_exponential_cell(native):
    undecided = 0
    for index in range(-2950, 2951):
        center = (index + 0.5) * (kernel._LN2 / kernel._ONE) / 32
        for x in (math.nextafter(center, -math.inf), center, math.nextafter(center, math.inf)):
            result = native.fast_exp(x)
            undecided += result is None
            assert result is None or result.hex() == kernel.exp.__wrapped__(x).hex()
    assert undecided < 5901  # at most one of the three inputs of a cell


def test_sums_keep_exact_carries_signs_and_integers(native):
    random = Random(11)
    cases = [(), (0.0,), (-0.0, -0.0), (1.0, 2**-54, -1.0), (-1, 3), (-(2**20), 5), (2.0**-99,) * 7,
             (2.0**20,) * 1024, (-(2.0**20),) * 1024, (2.0**20, -(2.0**-99)), (2.0**-99, -(2.0**20), 2.0**20)]
    for _ in range(3000):
        cases.append(tuple(
            random.choice((-1, 1)) * _magnitude(random, -99, 20) if random.random() < 0.8 else random.randint(-999, 999)
            for _ in range(random.randint(1, 9))))
    for values in cases:
        _same(native.fast_total(values), kernel.total(values))
    assert native.fast_total((2.0**20,) * 1025) is None


@pytest.mark.parametrize("x", (math.nan, math.inf, -math.inf, 5e-324, 2.0**-101, 1e300, 1, True, "1"))
def test_everything_else_is_left_to_python(native, x):
    for call in (native.fast_exp, native.fast_log, native.fast_cos, native.fast_sqrt):
        assert call(x) is None
    assert native.fast_power(x, 0.7) is None
    assert native.fast_power(0.5, x) is None
