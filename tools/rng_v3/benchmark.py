"""Short paired CPU-local measurements. Run as python -m tools.rng_v3.benchmark."""

import argparse
import json
from importlib.util import module_from_spec, spec_from_file_location
from importlib.machinery import EXTENSION_SUFFIXES
from pathlib import Path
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


def _unit(rng, count):
    for _ in range(count):
        rng.random()


def _integer(rng, count):
    for _ in range(count):
        rng.randint(-1, 24)


def _derive(rng, count):
    for i in range(count):
        rng.derive(MATCH, "segment", i)


def _branch(rng, count):
    for i in range(count):
        rng.branch(MATCH, "segment", i).random()


def _batch(rng, count):
    for _ in range(count):
        rng.first_randoms(MATCH, *SEGMENT)


WORK = {
    "unit": (_unit, 150000),
    "integer": (_integer, 50000),
    "derive": (_derive, 20000),
    "branch_first": (_branch, 5000),
    "segment_batch": (_batch, 1000),
}


def _pair(variants, rounds, measure):
    # Alternate which implementation is timed first in each pair.
    samples = [[], []]
    for i in range(rounds):
        for j in (i % 2, 1 - i % 2):
            samples[j].append(measure(variants[j], i))
    return samples


def _micro(variants, rounds, operation, count):
    for factory in variants:
        operation(factory(Seed(803)), 50)

    def measure(factory, i):
        rng = factory(Seed(803 + i))
        start = perf_counter_ns()
        operation(rng, count)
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


def _previous(name, path):
    spec = spec_from_file_location("previous." + name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pairs(args):
    folder = args.baseline
    original = DeterministicRng
    if folder:
        original = _previous("core", folder / "portable_rng_v3.py").PortableRngV3
    yield "python", (original, PortableRngV3)
    if args.native:
        import _rng_v3

        old = _rng_v3.legacy
        if folder:
            binary = next(
                folder / ("_rng_v3" + ext)
                for ext in EXTENSION_SUFFIXES
                if (folder / ("_rng_v3" + ext)).exists()
            )
            old = _previous("_rng_v3", binary).make
        yield "native", (old, _rng_v3.make)


def _checked(matches):
    if matches[0]["digest"] != matches[1]["digest"]:
        raise RuntimeError("Matched workloads diverged")
    return matches


def _fallback():
    class Reference(PortableRngV3):
        _factory = None

    return _checked(_matches((PortableRngV3, Reference), 2, count=1))


def _measure(pair, args):
    results = {op: _micro(pair, args.rounds, *work) for op, work in WORK.items()}
    matches = _matches(pair, args.rounds)
    results["matches"] = _checked(matches) if args.baseline else matches
    return results


def _options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--rounds", default=6, type=int)
    parser.add_argument("--reference", action="store_true", help="Also time the pure word fallback")
    parser.add_argument(
        "--baseline", type=Path, help="Trusted directory with previous portable_rng_v3.py and extension"
    )
    args = parser.parse_args()
    if args.rounds < 2 or args.rounds % 2:
        parser.error("Use a positive even number of rounds")
    return args


def main():
    args = _options()
    report = {
        "python_version": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "word_acceleration": PortableRngV3._factory is not None,
        "order": ["previous_v3" if args.baseline else "legacy", "candidate"],
    }
    for name, pair in _pairs(args):
        report[name] = _measure(pair, args)
    if args.native:
        for matches in zip(report["python"]["matches"], report["native"]["matches"], strict=True):
            _checked(matches)
    if args.reference:
        report["accelerated_vs_reference"] = _fallback()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
