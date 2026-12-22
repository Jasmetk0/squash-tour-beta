"""Same-runner early FAX A/B/B/A, exact existing #2363 benchmark workload."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from measure_gen2_frozen_slot_absence_20261222 import child as reference_child
from gen2_benchmark_runner import safe_probe, assess_runner


def child(output):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.players import turn_pro_model, turn_pro_perception
    from beta_engine.experiment_gen2 import native_auto_entry

    original = turn_pro_perception.perceive_self
    original_run = bench.run_benchmark
    counts = dict(calls=0, cpu_s=0.0, wall_s=0.0)
    supplemental = {}

    def counted(*a, **k):
        start, cpu = time.perf_counter(), time.process_time()
        counts["calls"] += 1
        try:
            return original(*a, **k)
        finally:
            counts["wall_s"] += time.perf_counter() - start
            counts["cpu_s"] += time.process_time() - cpu

    def measured_run(*a, **k):
        report = original_run(*a, **k)
        supplemental["s0_wall_s"] = report["totals"]["season0_preseason_wall_s"]
        supplemental["total_cpu_s"] = report["totals"]["total_cpu_s"]
        for season in (0, 1):
            for name in ("entry_s", "transition_s"):
                supplemental[f"s{season}_{name}"] = sum(
                    row[name] for row in report["weeks"] if row["season"] == season
                )
        return report

    with patch.object(turn_pro_perception, "perceive_self", counted), \
         patch.object(turn_pro_model, "perceive_self", counted), \
         patch.object(native_auto_entry, "perceive_self", counted), \
         patch.object(bench, "run_benchmark", measured_run):
        reference_child(output)
    result = json.loads(output.read_text(encoding="utf-8"))
    metrics = result["metrics"]
    if not counts["calls"] or metrics["all_saved_commands"] != 115 or metrics["sporting_counts"]["total_matches_played"] != 458:
        raise RuntimeError("Missing exact early FAX workload or perception exercise")
    metrics.update(supplemental, perception_calls=counts["calls"],
                   perception_cpu_s=counts["cpu_s"], perception_wall_s=counts["wall_s"])
    output.write_text(json.dumps(result), encoding="utf-8")


def leg(path, sha, label):
    path = path.resolve()
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip() != sha:
        raise RuntimeError("Unexpected pinned source")
    before = safe_probe()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(path / "src") + os.pathsep + str(path)
    print(f"Starting perception leg {label}", flush=True)
    with tempfile.TemporaryDirectory(prefix="gen2-perception-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        result, log = Path(tmp) / "private.json", Path(tmp) / "private.log"
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "child", str(result)],
                                  cwd=path, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=35*60, check=False)
        if proc.returncode:
            raise RuntimeError(f"Perception leg {label} failed, exit={proc.returncode}")
        raw = json.loads(result.read_text(encoding="utf-8"))
    raw["metrics"].update(label=label, tested_sha=sha, runner_before=before, runner_after=safe_probe())
    print("PERCEPTION_FAX_LEG " + json.dumps(raw["metrics"], sort_keys=True), flush=True)
    return raw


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
        for path, sha, label in ((args.base, args.base_sha, "A"), (args.candidate, args.candidate_sha, "B"),
                                 (args.candidate, args.candidate_sha, "B"), (args.base, args.base_sha, "A")):
            legs.append(leg(path, sha, label))
        if any(row["identity"] != legs[0]["identity"] for row in legs[1:]):
            raise RuntimeError("Exact Saved roots/results/reopen parity failed")
        metrics = [row["metrics"] for row in legs]
        if len({r["perception_calls"] for r in metrics}) != 1:
            raise RuntimeError("Different perception workload")
        keys = ("s0_wall_s", "season1_wall_s", "total_wall_s", "total_cpu_s",
                "s0_entry_s", "s1_entry_s", "s0_transition_s", "s1_transition_s",
                "perception_cpu_s", "perception_wall_s", "peak_rss_mb",
                "cold_reopen_s", "audit_checkpoint_s")
        medians = {mode: {k: statistics.median(r[k] for r in metrics if r["label"] == mode)
                          for k in keys} for mode in ("A", "B")}
        comparison = {k: dict(baseline=medians["A"][k], candidate=medians["B"][k],
                              change_pct=(medians["B"][k]/medians["A"][k]-1)*100 if medians["A"][k] > 0 else None)
                      for k in keys}
        report = dict(status="completed", exact_all_command_saved_result_parity=True,
                      runner=assess_runner(metrics), legs=metrics, comparison=comparison,
                      scope="1040 FAX S0 + S1 W1-W5, 458 matches, 115 Saved commands; no Finals-era actual Restore")
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("PERCEPTION_FAX_RESULT " + json.dumps(report, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps(dict(status="failed", error_type=type(exc).__name__,
                                               legs=[r["metrics"] for r in legs]), indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
