"""Scoped numerical policy for generation, commands, validation and Replay."""

from contextlib import contextmanager
from contextvars import ContextVar
from math import pi
import math
from typing import Literal

Numerics = Literal["sport-math.v3.candidate.1"]
_rounder = ContextVar("match_round", default=round)
_ops = ContextVar("sport_math", default=None)
portable_draws = ContextVar("sport_draws", default=False)


@contextmanager
def selected(stream, accelerated=None, *, rounder=round):
    draws = portable_draws.set(stream is not None)
    policy = getattr(stream, "numerics", None)
    try:
        backend = None
        if policy is not None:
            from beta_engine.core import numerics_v3

            if policy != numerics_v3.VERSION:
                raise ValueError("Unknown sporting arithmetic")
            backend = accelerated or numerics_v3
        token = _ops.set(backend)
        rounding = _rounder.set(rounder)
        try:
            yield
        finally:
            _rounder.reset(rounding)
            _ops.reset(token)
    finally:
        portable_draws.reset(draws)


def round_places(value, places):
    """CPython round, including fallback when a native product is ambiguous."""
    result = _rounder.get()(value, places)
    return round(value, places) if result is None else result


def exp(x):
    return (_ops.get() or math).exp(x)


def log(x):
    return (_ops.get() or math).log(x)


def log1p(x):
    return (_ops.get() or math).log1p(x)


def expm1(x):
    return (_ops.get() or math).expm1(x)


def cos(x):
    return (_ops.get() or math).cos(x)


def sqrt(x):
    return (_ops.get() or math).sqrt(x)


def stamina_power(x, exponent):
    ops = _ops.get()
    return ops.stamina_power(x, exponent) if ops else x ** exponent


def total(values):
    ops = _ops.get()
    return ops.total(values) if ops else sum(values)


def weight_power(x, exponent):
    if _ops.get() is None:
        return x ** exponent
    from beta_engine.core.numerics_v3 import weight_power as power

    return power(x, exponent)


def log10(x):
    ops = _ops.get()
    return ops.log(x) / ops.log(10.0) if ops else math.log10(x)


__all__ = ["round_places", "pi", "exp", "log", "log1p", "expm1", "cos", "sqrt", "total",
           "stamina_power", "weight_power", "log10", "selected", "portable_draws"]
