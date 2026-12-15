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


def check_replay(record, case, capture):
    assert costs.observed_load(capture) == case["observed"]
    assert record["cases"] == sum(capture.case_counts().values())
    assert len(capture.modules) == record["modules"]
    assert len(record["artifacts"]) == 15
    assert len(record["skips"]) + record["passed"] == record["cases"]
    assert len(case["scenarios"]) == 10
    for number, arm in case["scenarios"].items():
        assert arm == costs.replay(capture, int(number), hints, groups)


def add_to_cohorts(cohorts, run, record):
    assert record["base"] == "642e209574408af660c8c44713e6e6133812aad9"
    assert record["retained_order"]
    assert not record["base_missing"]
    assert len(record["skips"]) == 5
    if record["pr"] == 2216:
        cohorts["schedule"].append(run)
    else:
        assert record["blobs"][planner] == original
        assert record["blobs"][weights] == oldweights
        cohorts["original"].append(run)
        if record["pr"] != 2219:
            cohorts["without_fifa"].append(run)


def med(values):
    return round(statistics.median(values), 3)


def estimate(arm, n, overhead):
    return round(arm["phases_s"] + n * overhead, 3)


def shard_overhead(record):
    shards = [job for job in record["jobs"] if "partition" in job]
    setup = record["shard_sums"]
    assert len(shards) == 13
    overhead = (setup["job_s"] - setup["phases_s"]) / 13
    assert overhead > 0
    return overhead


def model_widths(case, overhead, ancillary):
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
    return times


def observation(record, case):
    overhead = shard_overhead(record)
    critical = record["critical_path"]
    ancillary = critical["pre_shards_s"] + critical["tail_s"]
    times = model_widths(case, overhead, ancillary)
    return {
        "pr": record["pr"],
        "per_shard_non_phase_s": round(overhead, 3),
        "observed_peak_s": case["observed"]["maximum_s"],
        "observed_job_s": record["sum_all_job_s"],
        "observed_workflow_s": record["elapsed_s"],
        "observed_critical_path": critical,
        "model": times,
    }


def compare(records, captures, recorded):
    rows = {}
    cohorts = defaultdict(list)
    for run, capture in captures.items():
        record = records[str(run)]
        case = recorded[str(run)]
        check_replay(record, case, capture)
        if record["pr"] < 2216:
            continue
        add_to_cohorts(cohorts, run, record)
        rows[run] = observation(record, case)
    most_recent = {rows[key]["pr"]: key for key in cohorts["original"]}
    cohorts["one_per_pr"] = list(most_recent.values())
    return rows, cohorts


def peak_changes(diffs):
    return {
        "peak_wins": sum(x < 0 for x in diffs),
        "ties": sum(x == 0 for x in diffs),
        "peak_regressions": sum(x > 0 for x in diffs),
        "peak_change_median_s": med(diffs),
        "largest_peak_increase_s": max(diffs),
    }


def summarize_width(scenario):
    diffs = [r["peak_change_from_actual_s"] for r in scenario]
    return {
        **peak_changes(diffs),
        "peak_median_s": med(d["model_peak_s"] for d in scenario),
        "phase_change_median_s": med(d["phase_change_from_actual_s"] for d in scenario),
        "job_change_from_13_median_s": med(d["job_change_from_13_s"] for d in scenario),
        "modeled_under_20min_no_wait": sum(d["model_no_wait_wall_s"] < 1200 for d in scenario),
    }


def summarize(runs):
    members = [rows[k] for k in runs]
    by_width = {}
    for width in members[0]["model"]:
        by_width[width] = summarize_width([row["model"][width] for row in members])
    return {
        "runs": runs,
        "actual_peak_median_s": med(m["observed_peak_s"] for m in members),
        "actual_under_20min": sum(m["observed_workflow_s"] < 1200 for m in members),
        "widths": by_width,
    }


def study_counts(records, captures):
    return {
        "matrices": len(records),
        "archives": sum(len(v["artifacts"]) for v in records.values()),
        "module_samples": sum(len(v.modules) for v in captures.values()),
        "cases": sum(r["cases"] for r in records.values()),
        "phase_invocations": sum(
            1 for r in records.values() for j in r["jobs"] if "partition" in j
        ),
    }


rows, cohorts = compare(records, captures, recorded)
out = {
    "method": "Measured phase sums, matched by module and ordered IDs. Each forecast uses the same run's paid outer session fixture mean per target shard. Non-phase time uses observed shard job seconds less pytest phases divided by 13. Keep the lag before the last-finishing shard became eligible and the final tail. Assume no queue in the wall illustration. Treat placement and different shard counts as scenarios only.",
    "counts": study_counts(records, captures),
    "cohorts": {key: summarize(runs) for key, runs in cohorts.items()},
    "observations": rows,
}
print(json.dumps(out, indent=2))
