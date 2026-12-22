"""Paired early FAX proof for exact inspection-local feeder source facts.

Independent generated careers, exact per-command Saved heads and results.
Only numeric aggregates leave the temporary folders.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

PLAYERS, SEED, TARGET = 1040, 2030001, 70


def child(output):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.tournaments import canonical_knockout_feeders as feeders
    from beta_engine.domain.run_packages import canonical_hash

    original = bench._exec_and_save
    build = feeders.project_canonical_draw_nodes
    active = None
    commands = []
    metrics = dict(slot_commands=0, slot_commands_s=0.0, topology_builds=0,
                   topology_build_s=0.0, slot_topology_builds=0, slot_topology_build_s=0.0,
                   topology_by_action={})

    def counted_build(*args, **kwargs):
        now = time.perf_counter()
        try:
            return build(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - now
            metrics["topology_builds"] += 1
            metrics["topology_build_s"] += elapsed
            action = active or "outside-command"
            bucket = metrics["topology_by_action"].setdefault(action, {"calls":0, "wall_s":0.0})
            bucket["calls"] += 1
            bucket["wall_s"] += elapsed
            if active == "next-slot":
                metrics["slot_topology_builds"] += 1
                metrics["slot_topology_build_s"] += elapsed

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

    with patch.object(bench, "_exec_and_save", measured), patch.object(
            feeders, "project_canonical_draw_nodes", counted_build):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                     target_ordinal=TARGET, verify_reopen_restore=True, verbose=False)
    if [row[0] for row in commands if row[1] in {"transition", "season-transition"}] != list(range(TARGET)):
        raise RuntimeError("Missing weekly Saved boundaries")
    if len({r[3] for r in commands}) != len(commands):
        raise RuntimeError("A command lacks its own Saved revision")
    if not metrics["slot_commands"] or not metrics["slot_topology_builds"]:
        raise RuntimeError("No exercised slot topology construction")
    if report["sporting_counts"]["total_matches_played"] != 866:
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
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if actual != sha:
        raise RuntimeError("Unexpected source revision")
    print(f"Starting {label}: {PLAYERS} players, target {TARGET}", flush=True)
    with tempfile.TemporaryDirectory(prefix="feeder-source-", dir=os.environ["RUNNER_TEMP"]) as folder:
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
    data["metrics"].update(label=label, tested_sha=sha)
    print("Completed " + label + ": " + json.dumps(data["metrics"], sort_keys=True), flush=True)
    return data


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("base-sha", "candidate-sha"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    legs = []
    try:
        for path, sha, label in ((args.base, args.base_sha, "A"), (args.candidate, args.candidate_sha, "B")):
            legs.append(leg(path.resolve(), sha, label))
        a, b = legs
        if a["identity"] != b["identity"]:
            raise RuntimeError("All-command Saved/receipt parity failed: " +
                               ", ".join(k for k in a["identity"] if a["identity"][k] != b["identity"][k]))
        ma, mb = (entry["metrics"] for entry in legs)
        if ma["slot_commands"] != mb["slot_commands"] or mb["slot_topology_builds"] >= ma["slot_topology_builds"]:
            raise RuntimeError("No verified reduction of repeated feeder topology builds")
        keys = ("topology_builds", "topology_build_s", "slot_topology_builds", "slot_topology_build_s",
                "slot_commands_s", "season1_wall_s", "total_wall_s", "total_cpu_s",
                "s1_entry_s", "s1_draw_s", "s1_slot_s", "s1_confirm_s", "s1_transition_s",
                "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")
        comparisons = {k: {"baseline":ma[k], "candidate":mb[k], "change_pct":(mb[k]/ma[k]-1)*100}
                       for k in keys if ma[k] > 0}
        report = {"status":"completed", "exact_all_command_saved_and_result_parity":True,
                  "legs":[ma,mb], "comparison":comparisons,
                  "scope":"single same-runner early A/B; topology build instrumentation; no full-season claim"}
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("FEEDER_AB_RESULT " + json.dumps(report, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps({"status":"failed", "error_type":type(exc).__name__,
                                           "legs":[entry["metrics"] for entry in legs]}, indent=2),
                               encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
