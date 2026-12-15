"""Replay the cost forecasts with retained samples and the planner on the documented pin."""

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from tools import critical_costs as costs

ROOT = Path(sys.argv[1])
manifest = costs.read_json(ROOT / "study.json")
costs.validate_sources(manifest)
records = costs.read_json(ROOT / "archive.json")
captures = costs.replay_samples(ROOT, manifest)
groups = {name: set(paths) for name, paths in manifest["consumers"].items()}
hints = costs.calibrate(
    captures[manifest["reference"]], [captures[k] for k in manifest["training"]], groups
)
recorded = costs.read_json(ROOT / "replay.json")
assert {int(k) for k in records} == set(captures) == {int(k) for k in recorded}
assert len(hints) == 573
original = "d1c21c6c72e57820b435f493928f9cbaf699ab59"
planner = "tools/run_pr_critical_shard.py"
weights = "tools/fast_ci_observed_module_seconds.json"
oldweights = "760de5f41f57e4f883c5c9aee25be4d8729a946e"
rows = {}
cohorts = defaultdict(list)


def med(values):
    return round(statistics.median(values), 3)


def estimate(arm, n, overhead):
    return round(arm["phases_s"] + n * overhead, 3)


for run, cap in captures.items():
    r = records[str(run)]
    case = recorded[str(run)]
    assert costs.observed_load(cap) == case["observed"]
    assert (
        r["cases"] == sum(cap.case_counts().values())
        and len(cap.modules) == r["modules"]
    )
    assert len(r["artifacts"]) == 15
    assert len(r["skips"]) + r["passed"] == r["cases"]
    assert len(case["scenarios"]) == 10
    for number, arm in case["scenarios"].items():
        assert arm == costs.replay(cap, int(number), hints, groups)
    if r["pr"] < 2216:
        continue
    assert r["base"] == "642e209574408af660c8c44713e6e6133812aad9"
    assert r["retained_order"] and not r["base_missing"] and len(r["skips"]) == 5
    if r["pr"] == 2216:
        cohorts["schedule"].append(run)
    else:
        assert r["blobs"][planner] == original and r["blobs"][weights] == oldweights
        cohorts["original"].append(run)
        if r["pr"] != 2219:
            cohorts["without_fifa"].append(run)
    shards = [job for job in r["jobs"] if "partition" in job]
    setup = r["shard_sums"]
    assert len(shards) == 13
    overhead = (setup["job_s"] - setup["phases_s"]) / 13
    assert overhead > 0
    critical = r["critical_path"]
    ancillary = critical["pre_shards_s"] + critical["tail_s"]
    old = case["observed"]
    at_13 = case["scenarios"]["13"]
    times = {}
    for width, arm in case["scenarios"].items():
        n = int(width)
        times[width] = {
            "model_peak_s": arm["maximum_s"],
            "peak_change_from_actual_s": round(arm["maximum_s"] - old["maximum_s"], 3),
            "phase_change_from_actual_s": round(arm["phases_s"] - old["phases_s"], 3),
            "modeled_shard_job_s_with_average_overhead": estimate(arm, n, overhead),
            "job_change_from_13_s": round(
                estimate(arm, n, overhead) - estimate(at_13, 13, overhead), 3
            ),
            "model_no_wait_wall_s": round(ancillary + arm["maximum_s"] + overhead, 3),
        }
    rows[run] = {
        "pr": r["pr"],
        "per_shard_non_phase_s": round(overhead, 3),
        "observed_peak_s": old["maximum_s"],
        "observed_job_s": r["sum_all_job_s"],
        "observed_workflow_s": r["elapsed_s"],
        "observed_critical_path": critical,
        "model": times,
    }
most_recent = {}
for key in cohorts["original"]:
    most_recent[rows[key]["pr"]] = key
cohorts["one_per_pr"] = list(most_recent.values())


def summarize(runs):
    members = [rows[k] for k in runs]
    by_width = {}
    for w in members[0]["model"]:
        scenario = [d["model"][w] for d in members]
        diffs = [r["peak_change_from_actual_s"] for r in scenario]
        by_width[w] = {
            "peak_wins": sum(x < 0 for x in diffs),
            "ties": sum(x == 0 for x in diffs),
            "peak_regressions": sum(x > 0 for x in diffs),
            "peak_change_median_s": med(diffs),
            "largest_peak_increase_s": max(diffs),
            "peak_median_s": med(d["model_peak_s"] for d in scenario),
            "phase_change_median_s": med(
                d["phase_change_from_actual_s"] for d in scenario
            ),
            "job_change_from_13_median_s": med(
                d["job_change_from_13_s"] for d in scenario
            ),
            "modeled_under_20min_no_wait": sum(
                d["model_no_wait_wall_s"] < 1200 for d in scenario
            ),
        }
    return {
        "runs": runs,
        "actual_peak_median_s": med(m["observed_peak_s"] for m in members),
        "actual_under_20min": sum(m["observed_workflow_s"] < 1200 for m in members),
        "widths": by_width,
    }


out = {
    "method": "Measured phase sums, matched by module and ordered IDs. Each forecast uses the same run's paid outer session fixture mean per target shard. Non-phase time uses observed shard job seconds less pytest phases divided by 13. Keep the lag before the last-finishing shard became eligible and the final tail. Assume no queue in the wall illustration. Treat placement and different shard counts as scenarios only.",
    "counts": {
        "matrices": len(records),
        "archives": sum(len(v["artifacts"]) for v in records.values()),
        "module_samples": sum(len(v.modules) for v in captures.values()),
        "cases": sum(r["cases"] for r in records.values()),
        "phase_invocations": sum(
            1 for r in records.values() for j in r["jobs"] if "partition" in j
        ),
    },
    "cohorts": {key: summarize(runs) for key, runs in cohorts.items()},
    "observations": rows,
}
print(json.dumps(out, indent=2))
