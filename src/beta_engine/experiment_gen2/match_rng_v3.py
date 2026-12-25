"""Opt-in experiment. No production dispatch. Select once before starting a match batch."""

import sys

from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.types import Seed, SeedScope
from beta_engine.experiment_gen2.native_module import native_module


def _check_stream(make):
    rng = make(Seed(42))
    key = Seed(5657052872379028830541546397620863985)
    if rng.derive(SeedScope.MATCH, "a|b") != key:
        return False
    if rng.branch(SeedScope.MATCH, "a|b").seed != key:
        return False
    draws = rng.first_randoms(SeedScope.MATCH, (), ("x", 1))
    if tuple(x.hex() for x in draws) != ("0x1.b8217cc90f100p-4", "0x1.d5eea37f29500p-7"):
        return False
    mixed = rng.word(), rng.randbelow(2**64), rng.choice("abc")
    items = list(range(6))
    rng.shuffle(items)
    return mixed == (2746317213, 4517457392071889495, "a") and items == [3, 1, 2, 4, 0, 5]


def _check_arithmetic(make):
    rng = make(Seed(42))
    if (rng.randint(-1, 24), rng.random().hex()) != (19, "0x1.c803160cce358p-4"):
        return False
    return make(Seed(2)).uniform(-0.38, 0.38).hex() == "0x1.62e773de3409ep-2"


def _compatible(module):
    api = getattr(module, "MATCH_RNG_V3_API", None)
    if type(api) is not int or api != 1:
        return False
    if module.PY_MINOR != sys.version_info.minor:
        return False
    make = module.match_rng_v3
    return callable(make) and _check_stream(make) and _check_arithmetic(make)


def candidate_factory(*, replay=False):
    """Reuse the writer's file, platform and ABI checks before testing the optional v3 API."""
    if replay:
        return PortableRngV3
    try:
        module = native_module()
        if _compatible(module):
            return module.match_rng_v3
    except Exception:
        # Even a failing optional smoke draw must leave Python available.
        pass
    return PortableRngV3
