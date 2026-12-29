"""One isolated Gen II match or RNG sample group. See GEN2_MATCH_PROFILE_20261229.md.

Adapted from the dispatch probe on e9eaed039. The timed kernel is now the
serial Global Slot call, with the same RNG and writer scopes as L5.
"""

import argparse
import cProfile
import hashlib
import json
import os
import platform
import pstats
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pydantic

from beta_engine.core import DeterministicRng, numerics_v3
from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.rng import match_rng_source
from beta_engine.core.types import Seed, SeedScope
from beta_engine.domain.players.sport_rng_v3 import VERSION, selected_stream
from beta_engine.domain.tournaments.calendar_global_slots import _simulate_slot_match
from beta_engine.experiment_gen2.match_rng import FLAG, CheckedRng, active_match_rng
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
from beta_engine.experiment_gen2.native_math import accelerator, match_rounder
from beta_engine.experiment_gen2.native_module import native_module
from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc
from scripts import benchmark_match_engine as bench
from tools.gen2_benchmark_memory import peak_rss_kib
from tools.rng_v3.benchmark import WORK

ROOT_SEED = 803
BACKENDS = ("python", "rng", "native", "verify")
PROFILED = {
    "simulate",
    "_simulate_set",
    "_simulate_hidden_control_rally",
    "_build_result",
    "_prepare_rally_gameplans",
    "_next_control_state",
    "_probability_logit",
    "counter_fit",
    "validate_python",
    "create_with_validated_hash",
    "first_randoms",
    "derive",
    "branch",
    "encode_model",
    "advance_states",
    "_poly",
    "model_copy",
    "round_places",
    "to_python",
    "iterencode",
    "total",
    "stamina_power",
    "exp",
}


def _settings(backend):
    writer = {"native": "on", "verify": "verify"}.get(backend, "off")
    return {
        "SQUASH_GEN2_NATIVE": "0" if backend == "python" else "1",
        FLAG: {"python": "0", "verify": "verify"}.get(backend, "1"),
        "SQUASH_GEN2_CPP_CANONICAL": writer,
        "G2_CPP_CANONICAL": writer,
    }


def _factory(stream, module):
    if module:
        return module.match_rng_v3 if stream else module.match_rng
    return PortableRngV3 if stream else DeterministicRng


def _timed(function, *args):
    cpu = time.process_time_ns()
    wall = time.perf_counter_ns()
    result = function(*args)
    return result, {
        "wall_ns": time.perf_counter_ns() - wall,
        "cpu_ns": time.process_time_ns() - cpu,
    }


def _micro(stream, module, repeats):
    """Reuse the RNG workloads, including the seven-child batch. Raw seeds, no fixture."""
    make = _factory(stream, module)
    reference = _factory(stream, None)
    report = {}
    for name, (work, count) in WORK.items():
        work(make(Seed(ROOT_SEED)), 50)
        samples = []
        for i in range(repeats):
            seed = Seed(ROOT_SEED + i)
            _, times = _timed(work, make(seed), count)
            samples.append(times)
            if module:
                # Replay the same workload outside the timers, comparing every returned value.
                work(CheckedRng(make(seed), reference(seed)), count)
        report[name] = {"calls": count, "samples": samples}
    return {"rng": report, "checked_against_reference": module is not None}


def _play(cases):
    return [
        _simulate_slot_match(
            x.context,
            seed=x.simulation_seed,
            anchor=x.snapshot_hash,
            health=x.effective_match_health,
        )
        for x in cases
    ]


def _witness(cases, results):
    """Keep the original byte order, signed zero, all event fields and match boundaries."""
    if not cases:
        raise RuntimeError("No match fixtures")
    digest = hashlib.sha256()
    rallies = timeline = stamina = segments = size = 0
    for case, result in zip(cases, results, strict=True):
        events = result.rally_log.events
        times = len(result.timeline_log.events)
        changes = len(result.stamina_log.transitions)
        if (
            result.match_id != case.match_id
            or not events
            or times < len(events)
            or times != changes
        ):
            raise RuntimeError("Unexpected match identity or incomplete match logs")
        rallies += len(events)
        timeline += times
        stamina += changes
        segments += sum(len(event.control_trace.segments) for event in events)
        data = result.model_dump_json().encode()
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
        size += len(data)
    return {
        "matches": len(cases),
        "rallies": rallies,
        "timeline": timeline,
        "stamina": stamina,
        "segments": segments,
        "result_json_bytes": size,
        "sha256": digest.hexdigest(),
    }


def _check_dispatch(cases, stream, module, backend):
    """Check the actual seeds entering and leaving the match source during warmup."""
    source = match_rng_source.get()
    if source is None and (stream or backend != "python"):
        raise RuntimeError("Missing configured generator")
    if stream and (source.sport_rng != stream or source.make is not _factory(stream, module)):
        raise RuntimeError("Unexpected v3 match generator")
    if not stream and backend != "verify" and source is not getattr(module, "match_rng", None):
        raise RuntimeError("Unexpected legacy match generator")
    if source is None:
        return _witness(cases, _play(cases))
    seen = []

    def observed(seed):
        rng = source(seed)
        if isinstance(rng, CheckedRng) != (backend == "verify"):
            raise RuntimeError("Unexpected generator verification mode")
        seen.append((seed.value, rng.seed))
        return rng

    token = match_rng_source.set(observed)
    try:
        witness = _witness(cases, _play(cases))
    finally:
        match_rng_source.reset(token)
    parent = PortableRngV3(Seed(stream.seed)) if stream else None
    seeds = [case.simulation_seed for case in cases]
    expected = [
        (s, parent.branch(SeedScope.MATCH, "fixture", str(s)).seed if parent else Seed(s))
        for s in seeds
    ]
    if seen != expected:
        raise RuntimeError("Unexpected fixture seed or match order")
    return witness


def _profile(cases, expected):
    with cProfile.Profile() as profile:
        results = _play(cases)
    _check_result(cases, results, expected)
    stats = pstats.Stats(profile)
    rows = []
    for (path, _, name), (_, calls, own, total, _) in stats.stats.items():
        if name.startswith("<method '"):
            name = name.split("'")[1]
        elif name.startswith("<built-in method "):
            name = name.rsplit(".", 1)[-1].removesuffix(">")
        if name in PROFILED:
            rows.append(
                {
                    "file": Path(path).name,
                    "name": name,
                    "calls": calls,
                    "self_s": round(own, 6),
                    "inclusive_s": round(total, 6),
                }
            )
    return {
        "elapsed_s": round(stats.total_tt, 6),
        "functions": sorted(rows, key=lambda row: -row["inclusive_s"]),
    }


def _check_result(cases, results, expected):
    if _witness(cases, results) != expected:
        raise RuntimeError("Complete match output changed")


def _writer(backend):
    writer = configured_writer(SimpleNamespace(serial_encoding_stats={}))
    if backend in ("native", "verify"):
        if writer is None or writer.models is None or match_rounder(replay=False) is round:
            raise RuntimeError("Missing compiled model writer or rounding")
    elif writer is not None or match_rounder(replay=False) is not round:
        raise RuntimeError("Unexpected compiled writer or rounding")
    return writer


def _sample(cases, expected, writer):
    with paused_cyclic_gc():
        if writer:
            writer.stats.clear()
        results, times = _timed(_play, cases)
        _check_result(cases, results, expected)
        del results
        if writer:
            if not writer.stats.get("models"):
                raise RuntimeError("No native model writes recorded")
            times["writer"] = writer.stats.copy()
        return times


def _matches(stream, module, backend, repeats, profile):
    writer = _writer(backend)
    cases = [bench._snapshot(bench.context_for(*x[:-1]), x[-1], None) for x in bench.match_set()]
    with active_writer(writer), active_match_rng(stream=stream):
        with paused_cyclic_gc():
            expected = _check_dispatch(cases, stream, module, backend)
        samples = [_sample(cases, expected, writer) for _ in range(repeats)]
        result = {
            "witness": expected,
            "samples": samples,
            "peak_rss_kib": peak_rss_kib(),
            "native_sport_math": accelerator(stream, replay=False) is not None,
        }
        if profile:
            with paused_cyclic_gc():
                result["profile"] = _profile(cases, expected)
        return result


def trial(contract, backend, repeats, *, profile=False, micro=False):
    stream = selected_stream(VERSION, ROOT_SEED, numerics_v3.VERSION) if contract == "v3" else None
    with patch.dict(os.environ, _settings(backend)):
        module = native_module() if backend != "python" else None
        report = {
            "schema": "lab.match_dispatch.v2",
            "contract": contract,
            "backend": backend,
            "python": platform.python_version(),
            "system": platform.system(),
            "pydantic": pydantic.__version__,
            "machine": platform.machine(),
            "word_acceleration": PortableRngV3._factory is not None,
            "binary_sha256": hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
            if module
            else None,
            "stream": stream.model_dump(mode="json") if stream else None,
        }
        if micro:
            report.update(_micro(stream, module, repeats), peak_rss_kib=peak_rss_kib())
        else:
            report.update(_matches(stream, module, backend, repeats, profile))
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", choices=("legacy", "v3"))
    parser.add_argument("backend", choices=BACKENDS)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--profile", action="store_true", help="Separate cProfile pass after all timing"
    )
    parser.add_argument("--micro", action="store_true", help="Time the raw RNG workloads alone")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("Use a positive repeat count")
    if args.micro and (args.profile or args.backend not in ("python", "native")):
        parser.error("--micro requires python or native, without --profile")
    print(json.dumps(trial(**vars(args)), sort_keys=True))


if __name__ == "__main__":
    main()
