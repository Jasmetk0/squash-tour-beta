"""Diagnostic only: locate early FAX Entry/Draw/Transition costs.

Run the existing exact early reference workload twice in private fresh
processes on one allocation. Profiling never changes runtime code or flags.
Compare exact identities, NOT profiled timings as engine speed evidence.
Only aggregate function stats and safe runner metadata may leave the job.
"""
from __future__ import annotations

import argparse
import cProfile
import json
import os
from pathlib import Path
import pstats
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench
from tools import measure_gen2_frozen_slot_absence_20261222 as reference
from tools.gen2_benchmark_runner import safe_probe, assess_runner

ROOT = Path(__file__).resolve().parents[1]
SEASON_WEEKS = 61
STAGES = {"schedule", "decide", "draw", "finals-admission", "finals-draw"}


def location(filename, line, name):
    """Report source location, never a runner's absolute paths."""
    if filename.startswith("<") or filename == "~":
        path = filename
    else:
        try:
            path = Path(filename).resolve().relative_to(ROOT).as_posix()
        except ValueError:
            path = Path(filename).name
    return f"{path}:{line}({name})"


def summarize(stats, calls, wall_s, limit=24):
    """Exclusive time is additive; inclusive rows overlap (never sum them)."""
    entries = []
    for (filename, line, name), (primitive, total, own, cumulative, _) in stats.stats.items():
        entries.append(dict(function=location(filename, line, name), primitive_calls=primitive,
                            total_calls=total, self_s=round(own, 6), inclusive_s=round(cumulative, 6),
                            self_pct=round(100 * own / stats.total_tt, 3) if stats.total_tt else 0))
    def top(rows, key):
        return sorted(rows, key=lambda row: (-row[key], row["function"]))[:limit]
    project = [row for row in entries if row["function"].startswith("src/beta_engine/")]
    return dict(calls=calls, profiled_wall_s=round(wall_s, 6),
                summed_self_s=round(stats.total_tt, 6), function_count=len(entries),
                top_self=top(entries, "self_s"), top_inclusive=top(entries, "inclusive_s"),
                top_engine_self=top(project, "self_s"), top_engine_inclusive=top(project, "inclusive_s"))


def bucket_for(ordinal, action, data):
    season = ordinal // SEASON_WEEKS
    if action in {"transition", "season-transition"}:
        return f"S{season}/{action}"
    if action == "resolve-live-entry":
        stage = (data or {}).get("stage")
        if stage not in STAGES:
            raise RuntimeError("Unknown Entry stage in reference workload")
        return f"S{season}/entry/{stage}"
    return None


class Ledger:
    def __init__(self):
        self.buckets = {}
        self.active = False

    def call(self, key, fn, *args, **kwargs):
        if key is None or self.active:
            return fn(*args, **kwargs)
        row = self.buckets.setdefault(key, [cProfile.Profile(), 0, 0.0])
        profiler = row[0]
        self.active = True
        started = time.perf_counter()
        profiler.enable()
        try:
            return fn(*args, **kwargs)
        finally:
            profiler.disable()
            row[1] += 1
            row[2] += time.perf_counter() - started
            self.active = False

    def report(self):
        return {key: summarize(pstats.Stats(row[0]), row[1], row[2])
                for key, row in sorted(self.buckets.items())}


def child(raw_path, profile_path):
    # The reference's wrapper captures the existing command identity. This
    # outer diagnostic wrapper times the underlying real Preview/Execute/Save.
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2 import native_entry_portfolio
    ledger = Ledger()
    original = bench._exec_and_save
    pending = native_entry_portfolio.pending
    command_active = False

    def measured(rt, action, command_id, **kwargs):
        nonlocal command_active
        assert not command_active
        command_active = True
        try:
            key = bucket_for(rt.cp.week.ordinal, action, kwargs.get("data"))
            return ledger.call(key, original, rt, action, command_id, **kwargs)
        finally:
            command_active = False

    def measured_pending(rt):
        # Exclude nested pending calls from independent buckets; their work
        # is already attributed to their enclosing profiled command.
        if command_active:
            return pending(rt)
        key = f"S{rt.cp.week.ordinal // SEASON_WEEKS}/pending"
        return ledger.call(key, pending, rt)

    with patch.object(bench, "_exec_and_save", measured), \
         patch.object(native_entry_portfolio, "pending", measured_pending):
        reference.child(raw_path)
    report = ledger.report()
    if not any(k.startswith("S1/entry/") and v["calls"] > 0 for k, v in report.items()):
        raise RuntimeError("No first-season Entry evidence")
    if not report.get("S1/entry/draw", {}).get("calls"):
        raise RuntimeError("No first-season Draw evidence")
    if sum(v["calls"] for k, v in report.items()
           if k.endswith("/transition") or k.endswith("/season-transition")) != reference.TARGET:
        raise RuntimeError("Missing transition profile boundaries")
    profile_path.write_text(json.dumps(report), encoding="utf-8")


def run_leg(mode, folder):
    raw, profile, log = (folder / f"{mode}-{suffix}" for suffix in ("private.json", "profile.json", "private.log"))
    before = safe_probe()
    cmd = ([sys.executable, "-m", "tools.measure_gen2_frozen_slot_absence_20261222",
            "child", str(raw)] if mode == "plain" else
           [sys.executable, "-m", "tools.profile_gen2_early_entry_transition", "child", str(raw), str(profile)])
    print(f"Starting {mode} generated reference", flush=True)
    with log.open("x", encoding="utf-8") as stream:
        proc = subprocess.run(cmd, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                              timeout=45*60, check=False)
    if proc.returncode:
        # Logs may contain generated career details, so do not print them.
        raise RuntimeError(f"{mode} reference failed: exit {proc.returncode}")
    data = json.loads(raw.read_text(encoding="utf-8"))
    cfg = data["identity"]["config"]
    counts = data["metrics"]["sporting_counts"]
    if (cfg["players"], cfg["seed"], cfg["planned_seasons"], cfg["target_ordinal"],
            cfg["slot_workers_requested"], counts["total_matches_played"],
            data["metrics"]["all_saved_commands"]) != (1040, 2030001, 2, 66, "1", 458, 115):
        raise RuntimeError("Unexpected generated reference workload")
    record = dict(label=mode, runner_before=before, runner_after=safe_probe(),
                  metrics={k: data["metrics"][k] for k in ("season1_wall_s", "total_wall_s",
                           "slot_commands_s", "peak_rss_mb", "cold_reopen_s", "audit_checkpoint_s")})
    print(f"Completed {mode} reference", flush=True)
    return data["identity"], record, (json.loads(profile.read_text(encoding="utf-8")) if mode == "profile" else None)


def measure(expected_sha, output):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual != expected_sha:
        raise RuntimeError("Unexpected diagnostic revision")
    with tempfile.TemporaryDirectory(prefix="gen2-phase-profile-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        a, plain, _ = run_leg("plain", Path(tmp))
        b, profiled, profile = run_leg("profile", Path(tmp))
        if a != b:
            raise RuntimeError("Profiler changed exact Saved/receipt/recovery identity")
    result = dict(status="exact_identity_profile_completed", tested_sha=actual,
                  players=1040, target_ordinal=66, matches=458, saved_commands=115,
                  exact_all_command_saved_and_result_parity=True,
                  runner=assess_runner([plain, profiled]), legs=[plain, profiled],
                  interpretation="Profile cost localization only; inclusive rows overlap; profiler adds overhead. No engine speed claim.",
                  profiles=profile)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("ENTRY_TRANSITION_PROFILE_SUMMARY " + json.dumps(
        {k: {"calls": v["calls"], "summed_self_s": v["summed_self_s"],
             "top_self": v["top_self"][:5], "top_engine_inclusive": v["top_engine_inclusive"][:5]}
         for k, v in profile.items()}, sort_keys=True), flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]), Path(sys.argv[3]))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    measure(args.expected_sha, args.output)


if __name__ == "__main__":
    main()
