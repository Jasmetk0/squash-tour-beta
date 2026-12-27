"""Literal sport-math.v3 vectors plus an independent arithmetic and model check."""

import json
import math
import os
import subprocess
import sys
from unittest.mock import Mock

import pytest

from beta_engine.core import numerics_v3 as kernel
from tools.rng_v3 import build, compare_transforms, reference_math as reference

MODES = ["python"]
if os.environ.get("TEST_V3_MATH_FAST") == "1":
    MODES.append("clang")


def _backend(mode):
    if mode == "python":
        return kernel
    from tools.rng_v3.accelerated_math import operations

    return operations()


def test_builder_rejects_executable_arguments(monkeypatch):
    launch = Mock()
    monkeypatch.setattr(build.subprocess, "run", launch)
    monkeypatch.setattr(sys, "argv", ["build.py", "--zig", "unexpected.exe"])
    with pytest.raises(SystemExit):
        build.main()
    launch.assert_not_called()
    monkeypatch.setenv("CXX", "unexpected")
    with pytest.raises(ValueError):
        build._compiler(False)


def test_decimal_grid():
    assert all(row["candidate"] == 0 for row in compare_transforms.compare(64).values())


@pytest.mark.parametrize("mode", MODES)
def test_transforms(mode):
    ops = _backend(mode)
    math_ops = kernel if mode == "python" else ops.math
    assert ops.log(0.688).hex() == "-0x1.7ef10f086ca03p-2"
    assert ops.exp(1.0).hex() == "0x1.5bf0a8b145769p+1"
    assert ops.stamina_power(0.5, 0.7).hex() == "0x1.3b2c47bff8329p-1"
    assert ops.stamina_power(0.5, 2.2).hex() == "0x1.bdb8cdadbe11fp-3"
    assert math_ops.sqrt(3.0).hex() == "0x1.bb67ae8584caap+0"
    assert math_ops.cos(kernel.pi / 2).hex() == "0x1.1a62633145c07p-54"
    assert math_ops.cos(1.25).hex() == "0x1.42e3dd88bd952p-2"
    assert math_ops.log1p(-0.03125).hex() == "-0x1.0415d89e74444p-5"
    assert math_ops.expm1(-0.002).hex() == "-0x1.05e1ccc32891cp-9"


@pytest.mark.parametrize("mode", MODES)
def test_reduction(mode):
    total = _backend(mode).total
    assert total(iter([1.0, 2**-53, 2**-100])) == math.nextafter(1.0, 2.0)
    assert total([1.0, 2**-53]) == 1.0
    assert total([1e16, 1.0, -1e16]) == 1.0
    assert total([2**20, 2**-100, -(2**20)]) == 2**-100
    assert type(total([1, 2, 3])) is int
    assert total([1] * 4097) == 4097


@pytest.mark.parametrize("mode", MODES)
def test_guarded_ranges(mode):
    ops = _backend(mode)
    for x in (5e-324, 2**-101, 2**-100, math.nextafter(1.0, 0.0), 1.0, 1e200):
        assert ops.log(x) == reference.log(x)
    for x in (-745.0, -64.0, 2**-101, 2**-100, 64.0, 709.0):
        assert ops.exp(x) == reference.exp(x)
    for x in (5e-324, 2**-101, 2**-100, 1.0):
        assert ops.stamina_power(x, 0.7) == reference.stamina_power(x, 0.7)
    with pytest.raises(ValueError):
        ops.log(0.0)
    with pytest.raises(ValueError):
        ops.stamina_power(0.5, 2.0)


@pytest.mark.parametrize("mode", MODES)
def test_stamina_power_checks_exact_arguments_before_rounding(mode):
    from fractions import Fraction

    # Coercing either term first would silently admit these inputs.
    cases = (
        (Fraction(2**54 + 1, 2**54), 0.7),
        (Fraction(-1, 2**1076), 2.2),
        (0.5, Fraction(7, 10)),
        (0.5, Fraction(11, 5)),
    )
    ops = _backend(mode)
    for fill, power in cases:
        assert 0.0 <= float(fill) <= 1.0 and float(power) in (0.7, 2.2)
        with pytest.raises(ValueError, match="outside the stamina model"):
            ops.stamina_power(fill, power)


@pytest.mark.skipif("clang" not in MODES, reason="requires wide-integer trial")
def test_native_stamina_power_defers_non_float_operands_without_coercion():
    from fractions import Fraction

    import _rng_v3 as native

    class ExactHalf(float):
        def __float__(self):
            raise AssertionError("Native dispatch should not coerce a float subclass")

    for args in ((ExactHalf(0.5), 0.7), (Fraction(1, 2), 2.2), (0.5, Fraction(7, 10))):
        assert native.fast_power(*args) is None
    ops = _backend("clang")
    for fill in (0, 1, Fraction(1, 2), ExactHalf(0.5)):
        assert ops.stamina_power(fill, 0.7).hex() == kernel.stamina_power(fill, 0.7).hex()
    for exponent in (0.7, 2.2):
        assert native.fast_power(0.5, exponent).hex() == kernel.stamina_power(0.5, exponent).hex()


def test_log1p_cache_keeps_signed_zero():
    for value in (0.0, -0.0, -0.0, 0.0):
        assert kernel.log1p(value).hex() == value.hex()


@pytest.mark.parametrize("x", [-5e-324, -0.0, 0.0, 5e-324, 2**-60, -(2**-60), -0.9999999999999999])
def test_cancellation(x):
    assert kernel.expm1(x).hex() == reference.expm1(x).hex()
    assert kernel.log1p(x).hex() == reference.log1p(x).hex()


@pytest.mark.parametrize("mode", MODES)
def test_model_edges_and_logs(mode):
    cmd = [sys.executable, "-m", "tools.rng_v3.math_trial"]
    if mode == "clang":
        cmd.extend(["--accelerate", "--native"])
    result = json.loads(subprocess.check_output(cmd))
    assert result["candidate"] == {
        "results": "29708efa1d109cef33a643c29f06e3545ea93720c9182f2dfbed31f775af5744",
        "logs": "ed4a6406df808c788179a370cf024f88c73f52a0329daa99dd1675efdf6f8fef",
        "rallies": 122,
    }
    assert [row["all"] for row in result["players"]] == [
        "68db837e42576cc3b347189c7b011ee21f616eb955cec2da343228d33a1f0f94",
        "70aae3bf1bffc6d687be000aeff168fc47bd2ece93568c52bff708a6e32ea79a",
    ]
    assert [row["weekly"] for row in result["players"]] == [["p08"], ["p08"]]
    assert result["readiness"] == 0.363739937138
    assert result["edges"]["match"]["control"] == [-2, -2, -1]
    assert result["edges"]["match"]["terminal"] == [0.02, 0.20012, 0.20012, 0.20012001, 0.98]
    assert result["edges"]["match"]["recovery"] == [0.0001, 0.0002]
    assert result["edges"]["W52"] == {"chance": "0x1.1f194885ab780p-6", "draws": [False, True, False, False]}
    assert result["edges"]["W61"] == {"chance": "0x1.ea1dec2898da2p-7", "draws": [False, True, False, False]}


@pytest.mark.skipif("clang" not in MODES, reason="requires wide-integer trial")
def test_native_exact_agreement():
    import _rng_v3 as native

    # Fail if the accelerator silently delegates the entire test to Python.
    assert native.fast_exp(1.0) == kernel.exp(1.0)
    assert native.fast_log(0.5) == kernel.log(0.5)
    assert native.fast_power(0.5, 0.7) == kernel.stamina_power(0.5, 0.7)
    assert native.fast_cos(1.0) == kernel.cos(1.0)
    assert native.fast_sqrt(3.0) == kernel.sqrt(3.0)
    assert native.fast_total((1.0, 2**-54, -1.0)) == 2**-54
    ops = _backend("clang")
    for name, _, samples in compare_transforms._samples(1024):
        function = getattr(ops, name, None) or getattr(ops.math, name)
        standard = getattr(kernel, name)
        for args in samples:
            assert function(*args).hex() == standard(*args).hex(), (name, args)
    _check_exp_cells(ops.exp)


def _check_exp_cells(exp):
    # Probe table boundaries and both adjacent binary64 inputs.
    for i in range(-256, 257):
        center = (i + 0.5) * float.fromhex("0x1.62e42fefa39efp-1") / 32
        for x in (math.nextafter(center, -math.inf), center, math.nextafter(center, math.inf)):
            assert exp(x) == kernel.exp(x)


@pytest.mark.parametrize("value", (math.nan, math.inf, -math.inf))
@pytest.mark.parametrize("mode", MODES)
def test_nonfinite_transforms(value, mode):
    ops = _backend(mode)
    functions = kernel if mode == "python" else ops.math
    for func in (ops.exp, ops.log, functions.cos, functions.sqrt, functions.log1p, functions.expm1):
        with pytest.raises(ValueError):
            func(value)
    with pytest.raises(ValueError):
        kernel.weight_power(1.015, value)


def test_weight_extremes():
    for value in (0.5, 2.0):
        with pytest.raises(OverflowError):
            kernel.weight_power(value, math.copysign(1e300, value - 1))
        assert kernel.weight_power(value, math.copysign(1e300, 1 - value)) == 0.0
    assert kernel.weight_power(1.0, 1e300) == 1.0
    assert kernel.weight_power(2.0, -1074) == 5e-324


@pytest.mark.parametrize("mode", MODES)
def test_exact_reduction_across_grid_and_fallback(mode):
    from fractions import Fraction

    total = _backend(mode).total
    largest = sys.float_info.max
    for terms in (
        [1.0, 2**-53, 5e-324],
        [2**-128, -2**-129, 1, -1],
        [2**80, 1.0, largest, -largest, -(2**80)],
        [1, 0.25, 2**-129, 2, -3],
        [largest, -largest, 5e-324],
    ):
        expected = float(sum(map(Fraction, terms)))
        for sequence in (iter(terms), reversed(terms)):
            assert total(sequence).hex() == expected.hex()
    with pytest.raises(OverflowError):
        total([largest, largest])


def test_python_reduction_across_binary64_exponents():
    from fractions import Fraction

    for exponent in range(-1074, 1024):
        x = math.ldexp(1.0, exponent)
        for y in (x, math.nextafter(x, 0.0), math.nextafter(x, math.inf)):
            terms = [2**55, 1.0, 2**-53, y, -(2**55), -x]
            expected = float(sum(map(Fraction, terms)))
            assert kernel.total(iter(terms)).hex() == expected.hex()
