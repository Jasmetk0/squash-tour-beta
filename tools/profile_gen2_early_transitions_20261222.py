"""Profile real native Week/Season transitions, segregated by completed season.

Instrumented diagnostic, NOT an uninstrumented timing comparison. Always create
a disposable FAX career. No existing database path is accepted.
"""
from __future__ import annotations

import argparse
import cProfile
from collections import defaultdict
from contextlib import contextmanager
import json
import os
from pathlib import Path
import pstats
import time
from unittest.mock import patch


ACTIONS = ("transition", "season-transition")
PHASES = ("preview_s", "execute_s", "save_s")
PROFILE_ENV = {
    "SQUASH_GEN2_CPP_CANONICAL": "on",
    "SQUASH_GEN2_SLOT_WORKERS": "1",
    "BETA_ENGINE_MATCH_WORKERS": "0",
    "SQUASH_GEN2_MAX_READERS": "1",
    "SQUASH_GEN2_SERIAL_RESULT_BYTES": "1",
}


def _function_name(key):
    filename, line, function = key
    path = Path(filename)
    try:
        filename = str(path.relative_to(Path.cwd()))
    except ValueError:
        pass
    return f"{filename}:{line}({function})"


def _profile_rows(profile, limit=40):
    stats = pstats.Stats(profile)
    rows = [
        {"function": _function_name(key), "primitive_calls": cc, "calls": nc,
         "self_s": tt, "cumulative_s": ct}
        for key, (cc, nc, tt, ct, _) in stats.stats.items()
    ]
    total_self = sum(row["self_s"] for row in rows)
    if abs(total_self - stats.total_tt) > max(1e-6, stats.total_tt * 1e-8):
        raise RuntimeError("Profile self-time does not reconcile")
    return {
        "profiled_self_s": total_self,
        "total_calls": stats.total_calls,
        "top_self": sorted(rows, key=lambda row: -row["self_s"])[:limit],
        "top_cumulative": sorted(rows, key=lambda row: -row["cumulative_s"])[:limit],
    }


class TransitionProfile:
    def __init__(self):
        self.profiles = {}
        self.samples = defaultdict(list)
        self.active = False

    def wrap(self, original):
        def measured(rt, action, command_id, **kwargs):
            if action not in ACTIONS:
                return original(rt, action, command_id, **kwargs)
            if self.active:
                raise RuntimeError("Unexpected nested transition benchmark")
            week = rt.cp.week
            # A season-boundary command is separated from ordinary weeks,
            # since opening the next season may have very different costs.
            group = (week.season_index, action)
            if group not in self.profiles:
                self.profiles[group] = cProfile.Profile()
            profile = self.profiles[group]
            timers = kwargs["timers"]
            before = {name: timers.get(name, 0.0) for name in PHASES}
            self.active = True
            started = time.perf_counter()
            cpu_started = time.process_time()
            try:
                profile.enable()
                result = original(rt, action, command_id, **kwargs)
            finally:
                profile.disable()
                self.active = False
            elapsed = time.perf_counter() - started
            cpu = time.process_time() - cpu_started
            self.samples[group].append({
                "completed_ordinal": week.ordinal,
                "completed_week": week.week,
                "command_wall_s": elapsed,
                "command_cpu_s": cpu,
                **{name: timers.get(name, 0.0) - before[name] for name in PHASES},
            })
            return result
        return measured

    def report(self, observed_counts):
        groups = []
        for (season, action), samples in sorted(self.samples.items()):
            if len({s["completed_ordinal"] for s in samples}) != len(samples):
                raise RuntimeError("Duplicate completed transition week")
            groups.append({
                "completed_season": season, "action": action,
                "count": len(samples),
                "command_wall_s": sum(s["command_wall_s"] for s in samples),
                "command_cpu_s": sum(s["command_cpu_s"] for s in samples),
                **{name: sum(s[name] for s in samples) for name in PHASES},
                **_profile_rows(self.profiles[(season, action)]),
                "weeks": samples,
            })
        for action in ACTIONS:
            expected = observed_counts.get(f"action:{action}_n", 0)
            actual = sum(g["count"] for g in groups if g["action"] == action)
            if expected != actual:
                raise RuntimeError(f"Missed {action}: {actual} != {expected}")
        if not groups:
            raise RuntimeError("No transition commands measured")
        return groups


@contextmanager
def observe_transitions(bench):
    profiler = TransitionProfile()
    with patch.object(bench, "_exec_and_save", profiler.wrap(bench._exec_and_save)):
        yield profiler


def run_profile(*, players=1040, target_ordinal=70, seed=2030001):
    for name, value in PROFILE_ENV.items():
        if os.environ.get(name, value) != value:
            raise ValueError(f"{name} must be {value} for this profile")
    os.environ.update(PROFILE_ENV)

    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.native_encoding import _load
    writer = _load()
    if writer is None or writer(True) != b"true":
        raise RuntimeError("Build the compiled canonical writer before profiling")
    with observe_transitions(bench) as profiler:
        report = bench.run_benchmark(
            players=players, seed=seed, planned_seasons=2,
            target_ordinal=target_ordinal, verify_reopen_restore=False,
            verbose=False,
        )
    evidence = report["serialization"]
    for field in ("calls", "bytes", "composed_slots", "reused_results"):
        if type(evidence.get(field)) is not int or evidence[field] <= 0:
            raise RuntimeError(f"Missing native serialization evidence: {field}")
    return {
        "config": report["config"],
        "instrumented": True,
        "note": "cProfile changes timing; cumulative rows overlap, self rows do not.",
        "scope": "Saved transition and season-transition commands, grouped by completed season",
        "groups": profiler.report(report["phase_timers"]),
        "phase_timers": report["phase_timers"],
        "sporting_counts": report["sporting_counts"],
        "saved_state_digest": report["saved_state_digest"],
        "integrity": report["integrity"],
        "serialization": evidence,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=1040)
    parser.add_argument("--target-ordinal", type=int, default=70)
    parser.add_argument("--seed", type=int, default=2030001)
    parser.add_argument("--json-out", type=Path, required=True)
    args = parser.parse_args()
    if args.json_out.exists():
        raise FileExistsError(args.json_out)
    report = run_profile(players=args.players, target_ordinal=args.target_ordinal, seed=args.seed)
    with args.json_out.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
    summary = {**report, "groups": [
        {**g, "top_self": g["top_self"][:12], "top_cumulative": g["top_cumulative"][:12]}
        for g in report["groups"]
    ]}
    print("TRANSITION_PROFILE_RESULT", json.dumps(summary, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
