"""Standalone test binding for the same production operations."""

from types import SimpleNamespace
from beta_engine.experiment_gen2.native_math import operations as bind


def operations():
    import _rng_v3 as native

    if not hasattr(native, "fast_exp"):
        raise RuntimeError("The fast arithmetic trial requires Clang with 384-bit _BitInt support")
    ops = bind(native)
    return SimpleNamespace(exp=ops.exp, log=ops.log, stamina_power=ops.stamina_power, total=ops.total, math=ops)
