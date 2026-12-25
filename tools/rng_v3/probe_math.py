"""Short diagnostic fingerprints for comparing hosts. These are not new sports rules."""

import hashlib
import json
import math
import platform
import struct
from fractions import Fraction

from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.types import Seed
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.players.turn_pro_perception import _normal
from tools.rng_v3 import decision_edges, reference_math


def _fingerprint(values):
    return hashlib.sha256(b"".join(struct.pack(">d", value) for value in values)).hexdigest()


def _grid():
    # Fixed binary fractions, not draws from the implementation under comparison.
    grid = [i / 1024 for i in range(1025)]
    # Include the branch-sensitive transforms as used in the model. The isolated
    # hazard below omits the model's other factors to expose just log1p/expm1.
    hazard = (-math.expm1(math.log1p(-p) / w) for p in grid[:-1] for w in (52, 61))
    return {
        "logit": _fingerprint(MatchEngine._probability_logit(p) for p in grid),
        "match_logistic": _fingerprint(1 / (1 + math.exp(-(2 * p - 1) * 5.1)) for p in grid),
        "stamina_power": _fingerprint(p**e for p in grid for e in (0.7, 2.2)),
        "hazard": _fingerprint(hazard),
        "perception_box_muller": _fingerprint(_normal("rng-probe", i) for i in range(1025)),
    }


def _power():
    samples = [(i / 1024, e) for i in range(1025) for e in (0.7, 2.2)]
    expected = [reference_math.stamina_power(p, e) for p, e in samples]
    return {
        "reference": _fingerprint(expected),
        "different": sum(p**e != ref for (p, e), ref in zip(samples, expected, strict=True)),
    }


def _rounding():
    draw = PortableRngV3(Seed(2)).random()
    a, b = -0.38, 0.38
    separate = a + (b - a) * draw
    single = float(Fraction(a) + Fraction(b - a) * Fraction(draw))
    return {
        "math_fma": math.fma(b - a, draw, a).hex() if hasattr(math, "fma") else None,
        "uniform_separate": separate.hex(),
        "uniform_single_rounding": single.hex(),
        "less_than_separate": [x < separate for x in (separate, single)],
    }


def probe():
    return {
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        **_grid(),
        **_rounding(),
        "power_comparison": _power(),
        "decisions": decision_edges.probe(),
    }


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
