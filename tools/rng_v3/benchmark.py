"""Short paired CPU-local measurements. Run as python -m tools.rng_v3.benchmark."""

import argparse
import json
import platform
from statistics import median
from time import perf_counter_ns

from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.rng import DeterministicRng, match_rng_source
from beta_engine.core.types import Seed, SeedScope
from scripts import benchmark_match_engine as bench

MATCH = SeedScope.MATCH
SEGMENT = (
    ("effort", "A0"),
    ("effort", "B0"),
    ("transition",),
    ("pace",),
    ("shots",),
    ("duration",),
    ("closure",),
)


def _work(rng, operation, count):
    if operation == "unit":
        for _ in range(count):
            rng.random()
    elif operation == "integer":
        for _ in range(count):
            rng.randint(-1, 24)
    elif operation == "derive":
        for i in range(count):
            rng.derive(MATCH, "segment", i)
    elif operation == "branch_first":
        for i in range(count):
            rng.branch(MATCH, "segment", i).random()
    elif operation == "segment_batch":
        for _ in range(count):
            rng.first_randoms(MATCH, *SEGMENT)
    else:
        raise ValueError(operation)


def _pair(variants, rounds, measure):
    # Alternate which implementation is timed first in each pair.
    samples = [[], []]
    for i in range(rounds):
        for j in (i % 2, 1 - i % 2):
            samples[j].append(measure(variants[j], i))
    return samples


def _micro(variants, rounds, operation, count):
    for factory in variants:
        _work(factory(Seed(803)), operation, 50)

    def measure(factory, i):
        rng = factory(Seed(803 + i))
        start = perf_counter_ns()
        _work(rng, operation, count)
        return perf_counter_ns() - start

    samples = _pair(variants, rounds, measure)
    return {
        "calls_per_sample": count,
        "elapsed_ns": samples,
        "median_calls_per_s": [round(count * 1e9 / median(row)) for row in samples],
    }


def _matches(variants, rounds, count=6):
    cases = bench.match_set()[:count]  # default 5 BO5, 1 BO3
    for factory in variants:
        token = match_rng_source.set(factory)
        try:
            bench.production_match(*cases[0])
        finally:
            match_rng_source.reset(token)
    outcomes = {}

    def measure(factory, i):
        token = match_rng_source.set(factory)
        try:
            start = perf_counter_ns()
            results = [bench.production_match(*case) for case in cases]
            elapsed = perf_counter_ns() - start
        finally:
            match_rng_source.reset(token)
        witness = (bench.digest(results), sum(len(x["rally_log"]["events"]) for x in results))
        if outcomes.setdefault(factory, witness) != witness:
            raise RuntimeError(f"Different match outcome on repetition {i}")
        return elapsed

    samples = _pair(variants, rounds, measure)
    return [
        {
            "digest": outcomes[factory][0],
            "rallies": outcomes[factory][1],
            "elapsed_ns": row,
            "median_matches_per_s": round(len(cases) * 1e9 / median(row), 3),
            "median_us_per_rally": round(median(row) / outcomes[factory][1] / 1000, 3),
        }
        for factory, row in zip(variants, samples, strict=True)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--rounds", default=6, type=int)
    parser.add_argument("--reference", action="store_true", help="Also time the pure word fallback")
    args = parser.parse_args()
    if args.rounds < 2 or args.rounds % 2:
        parser.error("Use a positive even number of rounds")
    pairs = {"python": (DeterministicRng, PortableRngV3)}
    if args.native:
        import _rng_v3

        pairs["native"] = (_rng_v3.legacy, _rng_v3.make)

    report = {
        "python_version": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "word_acceleration": PortableRngV3._factory is not None,
        "order": ["legacy", "candidate"],
    }
    for name, pair in pairs.items():
        report[name] = {
            op: _micro(pair, args.rounds, op, count)
            for op, count in (
                ("unit", 150000),
                ("integer", 50000),
                ("derive", 20000),
                ("branch_first", 5000),
                ("segment_batch", 1000),
            )
        }
        report[name]["matches"] = _matches(pair, args.rounds)
    if args.native:
        for i in (0, 1):
            if report["python"]["matches"][i]["digest"] != report["native"]["matches"][i]["digest"]:
                raise RuntimeError("Python and C++ match results diverged")
    if args.reference:

        class Reference(PortableRngV3):
            _factory = None

        # A separate matched-work comparison with no stream change.
        fallback = _matches((PortableRngV3, Reference), 2, count=1)
        if fallback[0]["digest"] != fallback[1]["digest"]:
            raise RuntimeError("Python accelerator and word reference diverged")
        report["accelerated_vs_reference"] = fallback
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
