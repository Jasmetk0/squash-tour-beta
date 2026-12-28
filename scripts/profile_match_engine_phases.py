"""Exclusive CPU and allocation pressure of MatchEngine work, by phase.

A CPU-time sampling profiler (``ITIMER_PROF`` signal, default every 0.5 ms of
process CPU) classifies each sample by the innermost Squash Engine frame on the
stack. Library frames (json, hashlib, pydantic, random, enum) are charged to the
domain frame that called them, so e.g. JSON encoding inside a rally event
validator is "rally event: hash". Samples are exclusive: each lands in exactly
one phase. Because sampling is statistical, phases below ~1 % are noise.

Allocation pressure uses an approximate sampled heap-rise proxy. In a separate
``tracemalloc`` pass, the rise from each interval's starting live heap to its
peak is charged to the phase observed at the sampling point. Short-lived
allocations can be missed, and phase changes between samples are approximate.
The CPU pass separately measures GC runs and their time.

    python scripts/profile_match_engine_phases.py set
    python scripts/profile_match_engine_phases.py ko128 --no-alloc

Unix only. The HTTP scenario runs MatchEngine on a server worker thread.
Use the A/B timer for that scenario. Python delivers the signal callback on
the main thread, so its stack cannot attribute server-side work.
"""

from __future__ import annotations

import argparse
import collections
import gc
import json
import math
import os
import signal
import sys
import time
import tracemalloc
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

PACKAGE = "beta_engine" + "/"

# (file suffix, function names or None for "any") -> phase, checked in order.
_RULES: tuple[tuple[str, frozenset[str] | None, str], ...] = (
    ("scripts/benchmark_match_engine.py", frozenset({"digest"}), "benchmark fingerprint"),
    ("core/portable_rng_v3.py", None, "rng: portable v3"),
    ("experiment_gen2/match_rng", None, "rng: dispatch"),
    ("core/sport_arithmetic.py", None, "sport arithmetic"),
    ("core/numerics_v3.py", None, "sport arithmetic"),
    ("experiment_gen2/native_math.py", None, "sport arithmetic"),
    ("domain/canonical_records.py", None, "canonical records"),
    ("experiment_gen2/model_encoding.py", None, "native model encoding"),
    ("experiment_gen2/native_encoding.py", None, "native writer"),
    ("core/rng.py", frozenset({"derive", "branch", "derive_child_seed", "__init__", "_random"}), "rng: derive + seed"),
    ("core/rng.py", None, "rng: draws"),
    ("matches/rallies.py", frozenset({"_json_value", "_hash_payload", "_content_hash", "_event_hash"}), "rally event: hash"),
    ("matches/rallies.py", frozenset({"validate_event", "create", "_create_from_engine"}), "rally event: validate/construct"),
    ("matches/rallies.py", frozenset({"validate_chain", "validate_rules_timeline"}), "rally log: validate"),
    ("matches/rallies.py", None, "rally event: nested models"),
    ("matches/timeline.py", frozenset({"_content_hash", "_event_hash"}), "timeline event: hash"),
    ("matches/timeline.py", frozenset({"validate_event_hash", "create", "_create_from_engine"}), "timeline event: validate/construct"),
    ("matches/timeline.py", frozenset({"validate_chain_and_totals"}), "timeline log: validate"),
    ("matches/timeline.py", None, "timeline event: validate/construct"),
    ("matches/stamina.py", frozenset({"_hash_payload", "_content_hash", "_transition_hash"}), "stamina transition: hash"),
    ("matches/stamina.py", frozenset({"validate_transition", "create", "_create_from_engine"}), "stamina transition: validate/construct"),
    ("matches/stamina.py", frozenset({"validate_chain", "validate_timeline", "validate_effective_snapshot", "validate_rally_outcomes"}), "stamina log: validate"),
    ("matches/stamina.py", frozenset({"build"}), "stamina log: rebuild from timeline"),
    ("matches/stamina.py", None, "stamina: state math"),
    ("matches/match_engine.py", frozenset({"_base_strength", "_style_and_archetype_adjustment", "_game_probability", "_stamina_impact", "_control_pressure_factor", "_stamina_reserve", "_probability_logit", "_clamp"}), "attributes + probabilities"),
    ("matches/match_engine.py", frozenset({"_prepare_rally_gameplans", "_review_player_gameplan", "_record_gameplan_outcome"}), "gameplans"),
    ("matches/match_engine.py", frozenset({"_resolve_rally_situation"}), "rally rules"),
    ("matches/match_engine.py", frozenset({"_build_timeline", "_between_rally_interval", "_sample_between_rally_interval", "_game_break_event", "_sample_restart_intent", "_player_ready_seconds"}), "timeline construction"),
    ("matches/match_engine.py", frozenset({"_build_result"}), "result assembly"),
    ("matches/match_engine.py", None, "rally loop + control"),
    ("matches/gameplans.py", None, "gameplans"),
    ("matches/rally_rules.py", None, "rally rules"),
    ("matches/models.py", None, "result assembly"),
    ("matches/inputs.py", None, "match input snapshot"),
    ("matches/formats.py", None, "match input snapshot"),
    ("matches/health.py", None, "match input snapshot"),
    ("matches/timing.py", None, "match input snapshot"),
    ("matches/control.py", None, "match input snapshot"),
    ("domain/players", None, "players"),
    ("application/", None, "tournament infrastructure"),
    ("domain/", None, "tournament infrastructure"),
    ("scripts/", None, "benchmark harness"),
)


def _classify(frame) -> str:
    dumping = False
    while frame is not None:
        filename = frame.f_code.co_filename.replace("\\", "/")
        if filename.endswith("/pydantic/main.py") and frame.f_code.co_name == "model_dump":
            dumping = True
        if PACKAGE in filename or "/scripts/" in filename:
            if filename.endswith("/matches/content_hash.py"):
                frame = frame.f_back
                continue
            name = frame.f_code.co_name
            if dumping and filename.endswith("/scripts/benchmark_match_engine.py") and name in (
                "production_match", "lab_match",
            ):
                return "match result dump"
            for suffix, names, phase in _RULES:
                if suffix in filename and (names is None or name in names):
                    return phase
            return "other engine"
        frame = frame.f_back
    return "outside engine (import/startup)"


class PhaseSampler:
    def __init__(self, interval: float, allocations: bool):
        self.interval = interval
        self.allocations = allocations
        self.samples: collections.Counter[str] = collections.Counter()
        self.heap_rise: collections.Counter[str] = collections.Counter()
        self.gc_runs: collections.Counter[str] = collections.Counter()
        self.gc_seconds: collections.Counter[str] = collections.Counter()
        self._last_traced = 0
        self._gc_started = None
        self._busy = False
        self.skipped = 0
        self._gc_phase = ""

    def _on_sample(self, _signum, frame):
        if self._busy:
            self.skipped += 1
            return
        self._busy = True
        try:
            self._record(frame)
        finally:
            self._busy = False

    def _record(self, frame):
        phase = _classify(frame)
        self.samples[phase] += 1
        if self.allocations:
            current, peak = tracemalloc.get_traced_memory()
            self.heap_rise[phase] += max(0, peak - self._last_traced)
            tracemalloc.reset_peak()
            self._last_traced = current

    def _on_gc(self, stage, info):
        if stage == "start":
            self._gc_phase = _classify(sys._getframe(1))
            self._gc_started = time.process_time()
        elif self._gc_started is not None:
            self.gc_runs[self._gc_phase] += 1
            self.gc_seconds[self._gc_phase] += time.process_time() - self._gc_started
            self._gc_started = None

    def __enter__(self):
        if not math.isfinite(self.interval) or self.interval < 0.000001:
            raise ValueError("Sampling requires a finite interval of at least one microsecond")
        if any(signal.getitimer(signal.ITIMER_PROF)) or tracemalloc.is_tracing():
            raise RuntimeError("Run in a fresh process without another sampler or allocation trace")
        if signal.getsignal(signal.SIGPROF) is None:
            raise RuntimeError("Cannot restore an external SIGPROF handler")
        with ExitStack() as stack:
            if self.allocations:
                tracemalloc.start()
                stack.callback(tracemalloc.stop)
                self._last_traced = tracemalloc.get_traced_memory()[0]
            previous = signal.signal(signal.SIGPROF, self._on_sample)
            stack.callback(signal.signal, signal.SIGPROF, previous)
            gc.callbacks.append(self._on_gc)
            stack.callback(gc.callbacks.remove, self._on_gc)
            stack.callback(signal.setitimer, signal.ITIMER_PROF, 0)
            signal.setitimer(signal.ITIMER_PROF, self.interval, self.interval)
            self._cleanup = stack.pop_all()
        return self

    def __exit__(self, *_exc):
        self._cleanup.close()


def _check_pass(control, report, sampler):
    if (control["fingerprint"], control["engine_calls_last"]) != (
        report["fingerprint"], report["engine_calls_last"]
    ):
        raise RuntimeError("Profiled output or match count differs from warmup")
    if not sum(sampler.samples.values()):
        raise RuntimeError("No samples collected. Use a longer scenario or shorter interval.")


def _writer_info():
    from beta_engine.domain.canonical_records import PROCESS_WRITER_SETTING, current_writer

    writer = current_writer()
    return {
        "requested": os.getenv(PROCESS_WRITER_SETTING) or "off",
        "active": writer is not None,
        "models": getattr(writer, "models", None) is not None,
        "verify": bool(getattr(writer, "verify", False)),
    }


def main(argv=None):
    from scripts import benchmark_match_engine as bench

    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=tuple(name for name in bench.SCENARIOS if name != "http16"))
    parser.add_argument("--interval", type=float, default=0.0005)
    parser.add_argument("--no-alloc", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not math.isfinite(args.interval) or args.interval < 0.000001:
        parser.error("--interval must be finite and at least one microsecond")
    control = bench.run_scenario(args.scenario, 1)  # warm imports/schemas outside the sample
    writer = _writer_info()
    # Pass 1: CPU and GC without tracemalloc (which would distort CPU shares).
    cpu = time.process_time()
    with PhaseSampler(args.interval, False) as sampler:
        report = bench.run_scenario(args.scenario, 1)
    cpu = time.process_time() - cpu
    _check_pass(control, report, sampler)
    alloc_sampler = None
    if not args.no_alloc:
        # Pass 2: identical work again, for the sampled heap-rise proxy.
        with PhaseSampler(args.interval, True) as alloc_sampler:
            allocation_report = bench.run_scenario(args.scenario, 1)
        _check_pass(control, allocation_report, alloc_sampler)
        sampler.heap_rise = alloc_sampler.heap_rise
    total = sum(sampler.samples.values())
    keys = sampler.samples.keys() | sampler.heap_rise.keys() | sampler.gc_runs.keys()
    phases = sorted(keys, key=lambda phase: (-sampler.samples[phase], phase))
    rows = [
        {
            "phase": phase,
            "cpu_samples": sampler.samples[phase],
            "heap_samples": None if alloc_sampler is None else alloc_sampler.samples[phase],
            "cpu_share": round(sampler.samples[phase] / total, 4),
            "cpu_seconds": round(cpu * sampler.samples[phase] / total, 3),
            "sampled_heap_rise_mib": (
                None if args.no_alloc else round(sampler.heap_rise[phase] / 2**20, 1)
            ),
            "gc_runs": sampler.gc_runs[phase],
            "gc_seconds": round(sampler.gc_seconds[phase], 3),
        }
        for phase in phases
    ]
    summary = {
        "scenario": args.scenario, "cpu_seconds": round(cpu, 3), "samples": total,
        "fingerprint": report["fingerprint"], "phases": rows,
        "engine_calls": report["engine_calls_last"], "interval_s": args.interval,
        "skipped_samples": sampler.skipped, "process_writer": writer,
        "heap_samples": None if alloc_sampler is None else sum(alloc_sampler.samples.values()),
        "skipped_heap_samples": None if alloc_sampler is None else alloc_sampler.skipped,
    }
    if args.json:
        print(json.dumps(summary))
        return
    print(f"{args.scenario}: {cpu:.2f} s CPU, {total} samples, fingerprint {report['fingerprint'][:12]}")
    print(f"{'phase':42} {'CPU %':>6} {'CPU s':>7} {'rise MiB':>9} {'GC n':>5} {'GC s':>6}")
    for row in rows:
        rise = row["sampled_heap_rise_mib"]
        formatted_rise = "-" if rise is None else f"{rise:.1f}"
        print(f"{row['phase']:42} {100 * row['cpu_share']:6.1f} {row['cpu_seconds']:7.2f} "
              f"{formatted_rise:>9} {row['gc_runs']:5d} {row['gc_seconds']:6.3f}")


if __name__ == "__main__":
    main()
