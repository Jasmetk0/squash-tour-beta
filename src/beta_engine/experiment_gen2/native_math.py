"""Optional verified acceleration. The signed arithmetic choice never depends on a build."""

from functools import lru_cache
import hashlib
import json
import os
from types import SimpleNamespace

from beta_engine.core import numerics_v3 as kernel
from beta_engine.experiment_gen2.native_module import native_module

TABLE_DIGEST = "8856fc80adb72bea6e073725364bd9480cee3ed3ad2cfd0754cfacf454136a85"


def _guard(fast, standard, verify):
    def operation(*args):
        value = fast(*args)
        if value is None:
            return standard(*args)
        if verify and value.hex() != standard(*args).hex():
            raise ArithmeticError("Native arithmetic differs from sport-math.v3")
        return value

    return operation


def operations(native, verify=False):
    def total(values):
        items = tuple(values)
        result = native.fast_total(items)
        if result is None:
            return kernel.total(items)
        if verify and repr(result) != repr(kernel.total(items)):
            raise ArithmeticError("Native reduction differs from sport-math.v3")
        return result

    return SimpleNamespace(
        exp=_guard(native.fast_exp, kernel.exp, verify),
        log=_guard(native.fast_log, kernel.log, verify),
        expm1=kernel.expm1, log1p=kernel.log1p,
        cos=_guard(native.fast_cos, kernel.cos, verify),
        sqrt=_guard(native.fast_sqrt, kernel.sqrt, verify),
        stamina_power=_guard(native.fast_power, kernel.stamina_power, verify),
        total=total, pi=kernel.pi,
    )


def _tables():
    data = [kernel._LN2, kernel._PI, kernel._LOG, kernel._EXP, kernel._LOG_COEFF,
            kernel._EXP_COEFF, kernel._SIN, kernel._COS]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


def _known(native):
    results = (native.fast_log(0.688), native.fast_exp(1.0), native.fast_power(0.5, 0.7),
               native.fast_sqrt(3.0), native.fast_cos(1.25), native.fast_total((1.0, 2**-54, -1.0)))
    return tuple(value.hex() for value in results) == (
        "-0x1.7ef10f086ca03p-2", "0x1.5bf0a8b145769p+1", "0x1.3b2c47bff8329p-1",
        "0x1.bb67ae8584caap+0", "0x1.42e3dd88bd952p-2", "0x1.0000000000000p-54",
    )


@lru_cache(maxsize=2)
def _checked(native, verify):
    api = getattr(native, "SPORT_MATH_API", None)
    if type(api) is not int or api != 1:
        return None
    if _tables() != TABLE_DIGEST:
        return None
    if native.enable_sport_math() and _known(native):
        return operations(native, verify)
    return None


def accelerator(stream, *, replay):
    if replay or getattr(stream, "numerics", None) is None:
        return None
    mode = os.environ.get("SQUASH_GEN2_CPP_CANONICAL")
    if mode not in ("on", "verify"):
        return None
    try:
        return _checked(native_module(), mode == "verify")
    except (ImportError, AttributeError, ArithmeticError, TypeError, ValueError, RuntimeError, OSError):
        return None


def match_rounder(*, replay):
    """Accelerate only within a native step. Replay always uses CPython."""
    mode = os.environ.get("SQUASH_GEN2_CPP_CANONICAL")
    if replay or mode not in ("on", "verify"):
        return round
    try:
        fast = native_module().round_places
    except (ImportError, AttributeError, OSError):
        return round
    return _guard(fast, round, True) if mode == "verify" else fast
