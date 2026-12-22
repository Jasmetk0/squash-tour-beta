"""A/A hosted runner reference: same code/workload, independent allocations.

Reuse the already verified 1040-player, target-66 exact-command workload.
Two jobs can run this script separately; the aggregate verifies SHA and
identity before reporting runner timing spread. No cross-runner speedup.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

if __package__:
    from .gen2_benchmark_runner import safe_probe, assess_runner
else:
    from gen2_benchmark_runner import safe_probe, assess_runner


def digest_identity(identity):
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


def child_cpu():
    import resource
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def measure(sample, expected_sha, output):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if actual != expected_sha:
        raise RuntimeError("Unexpected A/A reference source revision")
    before = safe_probe()
    with tempfile.TemporaryDirectory(prefix="gen2-runner-reference-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        result, log = Path(tmp) / "private.json", Path(tmp) / "private.log"
        script = Path(__file__).with_name("measure_gen2_frozen_slot_absence_20261222.py")
        wall, cpu = time.perf_counter(), child_cpu()
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run([sys.executable, str(script), "child", str(result)],
                                  stdout=stream, stderr=subprocess.STDOUT, timeout=3600, check=False)
        process_wall, process_cpu = time.perf_counter() - wall, child_cpu() - cpu
        if proc.returncode:
            raise RuntimeError(f"Generated runner reference failed: exit {proc.returncode}")
        raw = json.loads(result.read_text(encoding="utf-8"))
    metrics = raw["metrics"]
    config = raw["identity"]["config"]
    counts = metrics["sporting_counts"]
    if (config["players"], config["seed"], config["planned_seasons"], config["target_ordinal"],
            counts["total_matches_played"], metrics["all_saved_commands"]) != (
            1040, 2030001, 2, 66, 458, 115):
        raise RuntimeError("Unexpected A/A workload")
    # Publish only aggregate evidence and a digest over exact generated receipts,
    # roots and final state. The detailed commands/hashes remain temporary.
    measures = {key:metrics[key] for key in ("season1_wall_s", "total_wall_s", "slot_commands_s",
                                             "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")}
    measures.update(child_process_wall_s=process_wall, child_process_cpu_s=process_cpu)
    out = dict(schema="gen2.runner_reference.v1", sample=sample, tested_sha=actual,
               workload=dict(players=1040, seed=2030001, target_ordinal=66, matches=458, saved_commands=115),
               identity_digest=digest_identity(raw["identity"]), metrics=measures,
               runner_before=before, runner_after=safe_probe())
    out["within_runner"] = assess_runner([out])
    output.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("RUNNER_REFERENCE " + json.dumps(out, sort_keys=True), flush=True)


def compare(reports):
    if len(reports) != 2 or {r["sample"] for r in reports} != {"1", "2"}:
        raise ValueError("Require the two distinct A/A matrix samples")
    a, b = sorted(reports, key=lambda row: row["sample"])
    for key in ("schema", "tested_sha", "workload", "identity_digest"):
        if a[key] != b[key]:
            raise RuntimeError(f"Refuse timing comparison: A/A {key} differs")
    if a["schema"] != "gen2.runner_reference.v1":
        raise RuntimeError("Unknown reference schema")
    keys = ("season1_wall_s", "total_wall_s", "slot_commands_s", "child_process_wall_s",
            "child_process_cpu_s", "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")
    ranges = {}
    for key in keys:
        left, right = a["metrics"][key], b["metrics"][key]
        if not (left > 0 and right > 0):
            raise RuntimeError(f"Invalid A/A timing/metric: {key}")
        ranges[key] = dict(sample1=left, sample2=right, spread_pct=(max(left,right)/min(left,right)-1)*100)
    return dict(status="same_source_exact_identity", tested_sha=a["tested_sha"], workload=a["workload"],
                exact_generated_identity_digest=a["identity_digest"], samples=[a,b],
                between_runner_spread=ranges,
                interpretation="A/A variation between two allocations; not an engine optimization, "
                               "not a universal variance estimate and not a normalization factor.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--sample", choices=("1", "2"), required=True)
    m.add_argument("--expected-sha", required=True)
    m.add_argument("--output", type=Path, required=True)
    c = sub.add_parser("compare")
    c.add_argument("--input", type=Path, nargs=2, required=True)
    c.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.action == "measure":
        measure(args.sample, args.expected_sha, args.output)
    else:
        result = compare([json.loads(path.read_text(encoding="utf-8")) for path in args.input])
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print("RUNNER_AA_RESULT " + json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
