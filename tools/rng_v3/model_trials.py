"""Exercise the same sporting functions with a selected arithmetic backend in math_trial."""

from contextlib import contextmanager, ExitStack
from functools import lru_cache
import math
from types import SimpleNamespace
from unittest.mock import patch

from beta_engine.core import numerics_v3 as kernel
from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.rng import match_rng_source
from beta_engine.domain.matches import match_engine, stamina
from beta_engine.domain.players import turn_pro_model, turn_pro_perception as perception
from scripts import benchmark_match_engine as bench
from tools.rng_v3 import decision_edges, player_trials, reference_math as reference

HOST = SimpleNamespace(exp=math.exp, log=math.log, stamina_power=pow, total=sum, math=math)
CANDIDATE = SimpleNamespace(
    exp=kernel.exp, log=kernel.log, stamina_power=kernel.stamina_power, total=kernel.total, math=kernel
)
ORACLE = SimpleNamespace(
    exp=reference.exp,
    log=reference.log,
    stamina_power=reference.stamina_power,
    total=reference.exact_sum,
    math=reference,
)


@contextmanager
def arithmetic(operations):
    # Isolate Box-Muller caches across modes, including warmup and timed samples.
    normal = lru_cache(maxsize=262144)(perception._normal.__wrapped__)
    with ExitStack() as stack:
        stack.enter_context(
            patch.multiple(
                match_engine, exp=operations.exp, log=operations.log, _power=operations.stamina_power
            )
        )
        stack.enter_context(patch.object(stamina, "_power", operations.stamina_power))
        stack.enter_context(patch.object(perception, "_normal", normal))
        for module in (perception, turn_pro_model):
            stack.enter_context(patch.object(module, "math", operations.math))
        for module in (match_engine, perception, turn_pro_model):
            stack.enter_context(patch.object(module, "sum", operations.total, create=True))
        yield


def matches(cases, make):
    token = match_rng_source.set(make)
    try:
        return [bench.production_match(*case) for case in cases]
    finally:
        match_rng_source.reset(token)


def _records(operations, cases, make):
    with arithmetic(operations):
        results = matches(cases, make)
        players = [player_trials.exercise(width) for width in (52, 61)]
        edges = decision_edges._decisions()
        readiness = decision_edges.observe(446).readiness
    return results, players, edges, readiness


def _match_summary(results):
    logs = [r["rally_log"] for r in results]
    return {
        "results": bench.digest(results),
        "logs": bench.digest(logs),
        "rallies": sum(len(log["events"]) for log in logs),
    }


def _player_summary(players):
    return [
        {
            "all": bench.digest([row]),
            "opening": row["opening"],
            "weekly": row["weekly"],
            "lifecycle": row["lifecycle"],
        }
        for row in players
    ]


def _factory(native):
    if native:
        import _rng_v3

        return _rng_v3.make
    return PortableRngV3


def _hazard_differences(host, candidate):
    def changes(a, b):
        return sum(x != y for x, y in zip(a["chances"], b["chances"], strict=True))

    return [changes(a, b) for a, b in zip(host, candidate, strict=True)]


def run(args):
    cases = bench.match_set()[: 6 if args.benchmark else 2]
    make = _factory(args.native)
    host = _records(HOST, cases, make)
    mode = CANDIDATE
    if args.accelerate:
        from tools.rng_v3.accelerated_math import operations

        mode = operations()
    candidate = _records(mode, cases, make)
    oracle = _records(ORACLE, cases, PortableRngV3)
    if bench.digest(candidate) != bench.digest(oracle):
        raise RuntimeError(
            f"Candidate differs from oracle in {[i for i in range(4) if candidate[i] != oracle[i]]}"
        )
    result = {
        "version": kernel.VERSION,
        "host": _match_summary(host[0]),
        "candidate": _match_summary(candidate[0]),
        "players": _player_summary(candidate[1]),
        "edges": candidate[2],
        "readiness": candidate[3],
        "host_hazard_differences": _hazard_differences(host[1], candidate[1]),
    }
    if args.benchmark:
        from tools.rng_v3 import time_math

        result["timing"] = time_math.compare(cases, make, candidate, mode)
    return result
