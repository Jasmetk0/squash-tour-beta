"""Bit-exact match rounding, including values where scaling loses precision."""

import math
from types import SimpleNamespace

import pytest

from beta_engine.core import sport_arithmetic
from beta_engine.experiment_gen2 import native_math
from beta_engine.experiment_gen2.match_rng import active_match_rng


@pytest.mark.parametrize("places", [3, 4, 8])
def test_both_neighbours_of_decimal_boundaries(places, monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    native = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    scale = 10 ** places
    with active_match_rng():
        assert native_math.match_rounder(replay=False) is native.round_places
        for n in (*range(512), 10**6, 10**12, 10**14):
            mid = (n + 0.5) / scale
            for value in (mid, math.nextafter(mid, 0), math.nextafter(mid, math.inf)):
                for signed in (value, -value):
                    assert sport_arithmetic.round_places(signed, places).hex() == round(signed, places).hex()
        for value in (0., -0., 5e-324, -5e-324, 1e7, 1e100, math.inf, -math.inf, math.nan):
            assert sport_arithmetic.round_places(value, places).hex() == round(value, places).hex()
        assert native.round_places(2 ** (-places - 1), places) is None
        assert native.round_places(0.125, places).hex() == 0.125.hex()


def _assert_rounding_neighbours(native, boundary, sign, places):
    for neighbour in (math.nextafter(boundary, 0), boundary, math.nextafter(boundary, math.inf)):
        value = sign * neighbour
        expected = round(value, places).hex()
        raw = native.round_places(value, places)
        assert raw is None or raw.hex() == expected
        assert sport_arithmetic.round_places(value, places).hex() == expected


@pytest.mark.parametrize("places", [3, 4, 8])
@pytest.mark.parametrize("sign", [-1, 1])
def test_exact_ties_binary_exponents_and_native_cutoff(places, sign, monkeypatch):
    native = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    ties = [math.ldexp(2 * n + 1., -places - 1) for n in range(64)]
    powers = [math.ldexp(1., n) for n in range(-1074, 24)]
    with active_match_rng():
        for tie in ties:
            assert native.round_places(sign * tie, places) is None
        assert native.round_places(sign * 1e7, places) is None
        for boundary in (*ties, *powers, 1e7):
            _assert_rounding_neighbours(native, boundary, sign, places)


def test_every_build_of_the_module_accelerates_sport_math(monkeypatch):
    """Runs on every platform of the native matrix. All values: test_gen2_native_sport_math.py."""
    from beta_engine.core import numerics_v3 as kernel
    from beta_engine.domain.players.sport_rng_v3 import selected_stream

    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    fast = native_math.accelerator(selected_stream("sport-rng.v3", 7, kernel.VERSION), replay=False)
    assert fast is not None
    for n in range(1, 2000):
        x = n / 2000
        assert fast.exp(-40 * x).hex() == kernel.exp(-40 * x).hex()
        assert fast.log(x).hex() == kernel.log(x).hex()
        assert fast.cos(6 * x).hex() == kernel.cos(6 * x).hex()
        assert fast.sqrt(80 * x).hex() == kernel.sqrt(80 * x).hex()
        assert fast.stamina_power(x, 2.2).hex() == kernel.stamina_power(x, 2.2).hex()
        assert fast.total((x, 0.1, -x, 1 / n)).hex() == kernel.total((x, 0.1, -x, 1 / n)).hex()


def test_rounding_scale_accepts_exact_supported_integers_only():
    native = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")

    class Precision(int):
        pass

    for precision in (True, 3.0, Precision(4), 2**32 + 3, 2**80, -(2**80), 0, 2, 5, 7, 9):
        assert native.round_places(1.0, precision) is None
    for places in (3, 4, 8):
        result = native.round_places(-1.234567891, places)
        assert result.hex() == round(-1.234567891, places).hex()


def test_match_rounding_keeps_python_types_and_unsupported_precision(monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    native = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "verify")
    with active_match_rng():
        for arg, places in [(1, 4), (True, 8), (1.25, 1), (12.3, -1), (1.1, 2**80)]:
            assert native.round_places(arg, places) is None
            assert repr(sport_arithmetic.round_places(arg, places)) == repr(round(arg, places))


def test_replay_and_nested_scope_restore_reference_even_on_failure(monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "verify")
    broken = SimpleNamespace(round_places=lambda *_: 0.0)
    monkeypatch.setattr(native_math, "native_module", lambda: broken)
    with pytest.raises(ArithmeticError):
        with active_match_rng():
            with active_match_rng(replay=True):
                assert sport_arithmetic.round_places(-0.0, 3).hex() == "-0x0.0p+0"
            sport_arithmetic.round_places(-0.0, 3)
    assert sport_arithmetic.round_places(1.0, 4) == 1.0
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "off")
    assert native_math.match_rounder(replay=False) is round


@pytest.mark.parametrize("mode", ["on", "verify"])
def test_full_matches_preserve_every_logged_value(monkeypatch, mode):
    from tests.experiment_gen2.test_gen2_match_rng import native, outputs

    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", mode)
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    accepted = _observe_native_rounding(monkeypatch, native) if native is not None else set()
    with active_match_rng(replay=True):
        expected = outputs()
    assert not accepted
    with active_match_rng():
        assert outputs() == expected
    if native is not None:
        assert accepted


def _observe_native_rounding(monkeypatch, native):
    original = native.round_places
    accepted = set()

    def observe(value, places):
        result = original(value, places)
        if result is not None:
            accepted.add(places)
        return result

    monkeypatch.setattr(native, "round_places", observe)
    return accepted
