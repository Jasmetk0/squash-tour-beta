"""Paired early FAX proof for operation-local checked seed lookup.

Independent generated careers, exact per-command Saved heads and results.
Only numeric aggregates leave the temporary folders.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from unittest.mock import patch

PLAYERS, SEED, TARGET = 1040, 2030001, 66


def child(output):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.tournaments.canonical_knockout_feeders import CanonicalKnockoutFeederPlan
    from beta_engine.domain.run_packages import canonical_hash

    original = bench._exec_and_save
    public = CanonicalKnockoutFeederPlan.match_seed
    factory = getattr(CanonicalKnockoutFeederPlan, "_match_seed_lookup", None)
    active = None
    commands = []
    metrics = dict(slot_commands=0, slot_commands_s=0.0, seed_calls=0,
                   public_seed_calls=0, lookup_builds=0, membership_builds=0,
                   seed_wall_s=0.0, lookup_build_wall_s=0.0,
                   slot_seed_calls=0, slot_membership_builds=0, slot_seed_wall_s=0.0,
                   slot_lookup_build_wall_s=0.0)

    def counted_seed(resolve, match_id):
        start = time.perf_counter()
        try:
            return resolve(match_id)
        finally:
            elapsed = time.perf_counter() - start
            metrics["seed_calls"] += 1
            metrics["seed_wall_s"] += elapsed
            if active == "next-slot":
                metrics["slot_seed_calls"] += 1
                metrics["slot_seed_wall_s"] += elapsed

    def counted_public(self, match_id):
        metrics["public_seed_calls"] += 1
        metrics["membership_builds"] += 1
        if active == "next-slot":
            metrics["slot_membership_builds"] += 1
        return counted_seed(lambda mid: public(self, mid), match_id)

    def counted_lookup(self):
        started = time.perf_counter()
        resolve = factory(self)
        elapsed = time.perf_counter() - started
        metrics["lookup_builds"] += 1
        metrics["membership_builds"] += 1
        metrics["lookup_build_wall_s"] += elapsed
        if active == "next-slot":
            metrics["slot_membership_builds"] += 1
            metrics["slot_lookup_build_wall_s"] += elapsed
        return lambda mid: counted_seed(resolve, mid)

    def measured(rt, action, command_id, **kwargs):
        nonlocal active
        assert not active
        ordinal = rt.cp.week.ordinal
        active = action
        start = time.perf_counter()
        if active == "next-slot":
            metrics["slot_commands"] += 1
        try:
            result = original(rt, action, command_id, **kwargs)
        finally:
            if active == "next-slot":
                metrics["slot_commands_s"] += time.perf_counter() - start
            active = None
        commands.append((ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result)))
        return result

    with ExitStack() as stack:
        stack.enter_context(patch.object(bench, "_exec_and_save", measured))
        stack.enter_context(patch.object(CanonicalKnockoutFeederPlan, "match_seed", counted_public))
        if factory is not None:
            stack.enter_context(patch.object(CanonicalKnockoutFeederPlan, "_match_seed_lookup", counted_lookup))
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                     target_ordinal=TARGET, verify_reopen_restore=True, verbose=False)
    if [row[0] for row in commands if row[1] in {"transition", "season-transition"}] != list(range(TARGET)):
        raise RuntimeError("Missing weekly Saved boundaries")
    if len({r[3] for r in commands}) != len(commands):
        raise RuntimeError("A command lacks its own Saved revision")
    if not metrics["slot_commands"] or not metrics["slot_seed_calls"]:
        raise RuntimeError("No exercised slot seed verification")
    if factory is not None and not metrics["lookup_builds"]:
        raise RuntimeError("Candidate did not exercise the checked lookup")
    if report["sporting_counts"]["total_matches_played"] != 458 or len(commands) != 115:
        raise RuntimeError("Unexpected early FAX sporting workload")
    cfg = report["config"]
    if (cfg["players"], cfg["seed"], cfg["planned_seasons"], cfg["target_ordinal"], cfg["cpp_canonical"]) != (
            PLAYERS, SEED, 2, TARGET, "on"):
        raise RuntimeError("Unexpected benchmark inputs")
    if report["serialization"].get("fallback", 0) or not report["serialization"].get("calls"):
        raise RuntimeError("Native writer proof unavailable")
    integrity = dict(report["integrity"])
    if integrity.get("restore_check"):
        integrity["restore_check"] = {k:v for k,v in integrity["restore_check"].items() if not k.endswith("_s")}
    keys = ("season1_wall_s", "total_wall_s", "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")
    metrics.update({k:report["totals"][k] for k in keys})
    metrics["sporting_counts"] = report["sporting_counts"]
    for field in ("entry_s", "draw_s", "slot_s", "confirm_s", "transition_s"):
        metrics["s1_" + field] = sum(row[field] for row in report["weeks"] if row["season"] == 1)
    metrics["total_cpu_s"] = report["totals"]["total_cpu_s"]
    metrics["sqlite"] = report["sqlite"]
    metrics["all_saved_commands"] = len(commands)
    metrics["runtime_timing_s"] = {k:v for k,v in report["l5_runtime_timings"].items()
                                   if isinstance(v, (int, float))}
    identity = {"config":cfg, "commands":commands, "head":integrity,
                "digest":report["saved_state_digest"], "finals":report["finals_reservations"],
                "counts":report["sporting_counts"]}
    output.write_text(json.dumps({"identity":identity, "metrics":metrics}), encoding="utf-8")


def leg(root, sha, label):
    if __package__:
        from .gen2_benchmark_runner import safe_probe
    else:
        from gen2_benchmark_runner import safe_probe

    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if actual != sha:
        raise RuntimeError("Unexpected source revision")
    before = safe_probe()
    print(f"Starting {label}: {PLAYERS} players, target {TARGET}", flush=True)
    with tempfile.TemporaryDirectory(prefix="scoped-seeds-", dir=os.environ["RUNNER_TEMP"]) as folder:
        result, log = Path(folder) / "private.json", Path(folder) / "private.log"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root / "src") + os.pathsep + str(root)
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "child", str(result)],
                                  cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=60*60, check=False)
        if proc.returncode:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            raise RuntimeError(f"Leg {label} failed: {proc.returncode}; " + (lines[-1][:300] if lines else "no diagnostic"))
        data = json.loads(result.read_text(encoding="utf-8"))
    data["metrics"].update(label=label, tested_sha=sha, runner_before=before, runner_after=safe_probe())
    print("Completed " + label + ": " + json.dumps(data["metrics"], sort_keys=True), flush=True)
    return data


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]))
        return
    if __package__:
        from .gen2_benchmark_runner import assess_runner
    else:
        from gen2_benchmark_runner import assess_runner

    p = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("base-sha", "candidate-sha"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--order", choices=("AB", "ABBA", "BAAB"), default="AB")
    args = p.parse_args()
    legs = []
    try:
        sources = {"A": (args.base, args.base_sha), "B": (args.candidate, args.candidate_sha)}
        for label in args.order:
            path, sha = sources[label]
            legs.append(leg(path.resolve(), sha, label))
        identity = legs[0]["identity"]
        if any(entry["identity"] != identity for entry in legs[1:]):
            raise RuntimeError("All-command Saved/receipt parity failed across repeated legs")
        all_metrics = [entry["metrics"] for entry in legs]
        a = [m for m in all_metrics if m["label"] == "A"]
        b = [m for m in all_metrics if m["label"] == "B"]
        if (len({m["slot_commands"] for m in all_metrics}) != 1
                or len({m["slot_seed_calls"] for m in all_metrics}) != 1
                or max(m["slot_membership_builds"] for m in b) >= min(m["slot_membership_builds"] for m in a)):
            raise RuntimeError("No verified reduction of repeated seed membership construction")
        keys = ("seed_calls", "public_seed_calls", "lookup_builds", "membership_builds",
                "slot_seed_calls", "slot_membership_builds", "seed_wall_s", "lookup_build_wall_s",
                "slot_seed_wall_s", "slot_lookup_build_wall_s",
                "slot_commands_s", "season1_wall_s", "total_wall_s", "total_cpu_s",
                "s1_entry_s", "s1_draw_s", "s1_slot_s", "s1_confirm_s", "s1_transition_s",
                "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")
        ma = {k: statistics.median(m[k] for m in a) for k in keys}
        mb = {k: statistics.median(m[k] for m in b) for k in keys}
        comparisons = {k: {"baseline":ma[k], "candidate":mb[k], "change_pct":(mb[k]/ma[k]-1)*100}
                       for k in keys if ma[k] > 0}
        report = {"status":"completed", "exact_all_command_saved_and_result_parity":True,
                  "legs":all_metrics, "comparison":comparisons, "order":args.order,
                  "runner_assessment":assess_runner(all_metrics),
                  "scope":"same-runner early comparison; per-arm medians; seed-membership instrumentation; no full-season claim"}
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("SCOPED_SEEDS_AB_RESULT " + json.dumps(report, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps({"status":"failed", "error_type":type(exc).__name__,
                                           "legs":[entry["metrics"] for entry in legs]}, indent=2),
                               encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
