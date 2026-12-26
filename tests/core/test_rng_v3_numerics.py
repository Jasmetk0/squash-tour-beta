"""Lock explicit model boundaries without blessing the local libm as a portable reference."""

import math
from decimal import localcontext
from unittest.mock import patch

import pytest

from tools.rng_v3 import decision_edges as edges, probe_math, reference_math as reference


def test_reference_does_not_inherit_precision():
    with localcontext() as ctx:
        ctx.prec = 5
        assert reference.log(0.688).hex() == "-0x1.7ef10f086ca03p-2"
        assert reference.exp(1.0).hex() == "0x1.5bf0a8b145769p+1"
        assert reference.log1p(-0.03125).hex() == "-0x1.0415d89e74444p-5"
        assert reference.expm1(-0.002).hex() == "-0x1.05e1ccc32891cp-9"
        assert reference.stamina_power(0.5, 0.7).hex() == "0x1.3b2c47bff8329p-1"
        assert reference.stamina_power(0.5, 2.2).hex() == "0x1.bdb8cdadbe11fp-3"
        assert reference.stamina_power(0.0, 2.2) == 0.0
        assert reference.stamina_power(1.0, 0.7) == 1.0


@pytest.mark.parametrize("x", [-5e-324, -0.0, 0.0, 5e-324])
def test_small_hazard(x):
    assert reference.log1p(x).hex() == x.hex()
    assert reference.expm1(x).hex() == x.hex()


def test_fma():
    result = probe_math._rounding()
    assert result["uniform_separate"] == "0x1.62e773de3409ep-2"
    assert result["uniform_single_rounding"] == "0x1.62e773de3409dp-2"
    assert result["less_than_separate"] == [False, True]
    if hasattr(math, "fma"):
        assert result["math_fma"] == result["uniform_single_rounding"]


def test_scoring_edges():
    with patch.multiple(edges.match, log=reference.log, exp=reference.exp):
        result = edges.scoring()
    assert result["control"] == [-2, -2, -1]
    assert result["terminal"] == [0.02, 0.20012, 0.20012, 0.20012001, 0.98]
    assert result["game"] == [0.56340679, 0.51379865]
    assert result["penalty"] == 0.03917478
    assert result["recovery"] == [0.0001, 0.0002]


@pytest.mark.parametrize("width,expected", [(52, "0x1.1f194885ab780p-6"), (61, "0x1.ea1dec2898da2p-7")])
def test_turn_pro_threshold(width, expected):
    assert edges.turn_pro(width)["draws"][1:] == [True, False, False]
    with patch.object(edges.pro, "math", reference):
        result = edges.turn_pro(width)
    assert result["chance"] == expected
    assert result["draws"] == [False, True, False, False]


def test_perception_reduction():
    assert reference.exact_sum([1e16, 1.0, -1e16]) == 1.0
    assert edges._readiness(reference.exact_sum) == 0.363739937138


@pytest.mark.parametrize("width", [52, 61])
def test_development_age_and_remainder(width):
    assert edges.growth(width, 1, 1097) == 101
    assert edges.growth(width, 1, 1098) == 100
    assert edges.growth(width, 2, 1097) == 100
