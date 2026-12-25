"""Compare host and candidate transforms to the independent Decimal oracle."""

import json
import math
import operator

from beta_engine.core import numerics_v3 as kernel
from tools.rng_v3 import reference_math as reference


def _samples(count):
    grid = [i / count for i in range(count + 1)]
    yield "log", math.log, [(p,) for p in grid[1:]] + [(5e-324,), (1e300,), (math.nextafter(1.0, 0.0),)]
    yield "exp", math.exp, [(2 * p * 18 - 18,) for p in grid] + [(-745.0,), (709.0,)]
    yield from _player_samples(grid)


def _player_samples(grid):
    yield "log1p", math.log1p, [(-p,) for p in grid[:-1]]
    yield "expm1", math.expm1, [(-p / width,) for width in (52, 61) for p in grid]
    yield "stamina_power", operator.pow, [(p, e) for p in grid for e in (0.7, 2.2)]
    yield "sqrt", math.sqrt, [(p * 74,) for p in grid[1:]]
    yield "cos", math.cos, [(2 * math.pi * p,) for p in grid]


def compare(count=1024):
    result = {}
    for name, host, samples in _samples(count):
        candidate = getattr(kernel, name)
        oracle = getattr(reference, name)
        expected = [oracle(*args).hex() for args in samples]
        result[name] = {
            "samples": len(samples),
            "host": _mismatches(host, samples, expected),
            "candidate": _mismatches(candidate, samples, expected),
        }
    return result


def _mismatches(transform, samples, expected):
    return sum(transform(*args).hex() != value for args, value in zip(samples, expected, strict=True))


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
