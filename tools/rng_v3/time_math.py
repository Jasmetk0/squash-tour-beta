"""Alternating matched-work trials and replay of the actual arithmetic call arguments."""

from collections import defaultdict
from statistics import median
from time import perf_counter_ns
from types import SimpleNamespace

from beta_engine.core import numerics_v3 as kernel
from tools.rng_v3 import model_trials as trial
from tools.rng_v3.benchmark import _pair
from tools.rng_v3.player_trials import exercise

NAMES = ("exp", "log", "stamina_power", "total")


def _clear():
    for function in (kernel.exp, kernel.log, kernel.stamina_power):
        function.cache_clear()


def _measure(work, expected):
    def measure(mode, _):
        _clear()
        with trial.arithmetic(mode):
            start = perf_counter_ns()
            output = work()
            elapsed = perf_counter_ns() - start
        if output != expected:
            raise RuntimeError("Workload changed between timed samples")
        return elapsed

    return measure


def _pairs(work, expected, backend):
    variants = (trial.HOST, backend)
    measure = _measure(work, expected)
    for mode in variants:
        measure(mode, 0)
    host, candidate = _pair(variants, 6, measure)
    deltas = [(b / a - 1) * 100 for a, b in zip(host, candidate, strict=True)]
    return {"host_ns": host, "candidate_ns": candidate, "median_change_pct": round(median(deltas), 3)}


def _record(name, calls):
    func = getattr(trial.HOST, name)

    def traced(*args):
        if name == "total":
            args = (tuple(args[0]),)
        calls[name].append(args)
        return func(*args)

    return traced


def _trace(cases, make):
    calls = defaultdict(list)
    traced = SimpleNamespace(**{name: _record(name, calls) for name in NAMES}, math=trial.HOST.math)
    with trial.arithmetic(traced):
        trial.matches(cases, make)
    return calls


def _replay(func, args):
    _clear()
    start = perf_counter_ns()
    for values in args:
        func(*values)
    return perf_counter_ns() - start


def _cost(name, args, backend):
    host = getattr(trial.HOST, name)
    candidate = getattr(backend, name)
    uncached = getattr(candidate, "__wrapped__", candidate)

    def median_us(func):
        return round(median(_replay(func, args) for _ in range(5)) / 1000, 2)

    return {
        "calls": len(args),
        "distinct": len(set(args)),
        "host_us": median_us(host),
        "candidate_us": median_us(candidate),
        "uncached_us": median_us(uncached),
    }


def _player_work():
    rows = [exercise(width) for width in (52, 61)]
    # Weekly chance bits can differ for host. Require equal observations and all decisions.
    return [{k: v for k, v in row.items() if k != "chances"} for row in rows]


def compare(cases, make, candidate, mode):
    with trial.arithmetic(mode):
        players = _player_work()
    return {
        "matches": _pairs(lambda: trial.matches(cases, make), candidate[0], mode),
        "players": _pairs(_player_work, players, mode),
        "operations": {name: _cost(name, args, mode) for name, args in _trace(cases, make).items()},
    }
