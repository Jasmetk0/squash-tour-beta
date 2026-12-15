"""Compare fixed-start job budgets. No CI output is accepted by this offline report."""

import json
import math
import statistics
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WIDTH = 13


def read(name):
    return json.loads((ROOT / name).read_bytes())


def seconds(before, after):
    return (datetime.fromisoformat(after) - datetime.fromisoformat(before)).total_seconds()


def check(value, expected):
    if not math.isclose(value, expected, rel_tol=0, abs_tol=0.0006):
        raise ValueError(f"Measured {value}, expected {expected}")


def time_slot(run, job, observed):
    eligible = seconds(run["created"], job["created"])
    started = seconds(run["created"], job["started"])
    check(started - eligible, job["wait_s"])
    check(seconds(job["started"], job["ended"]), job["job_s"])
    check(job["phases_s"], observed[job["partition"]])
    gap = job["job_s"] - job["phases_s"]
    removable = job["collection_s"] + job["install_s"]
    if min(gap, removable, job["wait_s"]) < 0 or gap + 1 < removable:
        raise ValueError("Unexpected overlapping times")
    return {
        "released": eligible,
        "finish": started + job["job_s"],
        "no_shard_wait": eligible + job["job_s"],
        "no_collection_install": started + job["job_s"] - removable,
        "fixed": started + gap,
        "collection_install": removable,
    }


def schedule_bounds(slots, loads):
    """Minimum and maximum makespan if the same loads could be permuted freely."""
    fixed = [slot["fixed"] for slot in slots]
    observed = max(a + b for a, b in zip(fixed, loads, strict=True))
    best = max(a + b for a, b in zip(sorted(fixed), sorted(loads, reverse=True), strict=True))
    return best, observed, max(fixed) + max(loads)


def partition_jobs(run):
    jobs = sorted(
        (job for job in run["jobs"] if "partition" in job),
        key=lambda job: job["partition"],
    )
    if [job["partition"] for job in jobs] != list(range(WIDTH)):
        raise ValueError("Expected all 13 partitions exactly once")
    return jobs


def checked_slots(run, jobs, replay):
    check(seconds(run["created"], run["completed"]), run["elapsed_s"])
    slots = [time_slot(run, job, replay["observed"]["loads_s"]) for job in jobs]
    check(sum(job["job_s"] for job in jobs), run["shard_sums"]["job_s"])
    check(sum(job["wait_s"] for job in jobs), run["shard_sums"]["wait_s"])
    return slots


def slot_scenarios(slots, tail):
    return {
        "no_shard_wait_s": max(s["no_shard_wait"] for s in slots) + tail,
        "no_collection_install_s": round(max(s["no_collection_install"] for s in slots) + tail, 3),
        "collection_install_job_s": round(sum(s["collection_install"] for s in slots), 3),
    }


def model(run, replay):
    jobs = partition_jobs(run)
    plan = replay["scenarios"][str(WIDTH)]
    check(run["cases"], plan["cases"])
    slots = checked_slots(run, jobs, replay)
    tail = run["critical_path"]["tail_s"]
    elapsed = max(item["finish"] for item in slots) + tail
    check(elapsed, run["elapsed_s"])
    earliest = min(item["released"] for item in slots)
    budget = 1200 - tail - earliest
    lower_bound = None if budget <= 0 else math.ceil(run["shard_sums"]["job_s"] / budget)
    best, unchanged, worst = schedule_bounds(slots, plan["loads_s"])
    return {
        "pr": run["pr"], "elapsed_s": elapsed, "eligible_s": earliest,
        "tail_s": tail, "largest_shard_job_s": run["max_shard_job_s"],
        "aggregate_job_s": run["sum_all_job_s"], "aggregate_wait_s": run["sum_all_wait_s"],
        "shard_job_s": run["shard_sums"]["job_s"], "shard_wait_s": run["shard_sums"]["wait_s"],
        **slot_scenarios(slots, tail),
        "minimum_slots_for_1200s_by_work_only": lower_bound,
        "largest_job_alone_exceeds_budget": run["max_shard_job_s"] > budget,
        "replay_best_permutation_s": round(best + tail, 3),
        "replay_same_partition_indices_s": round(unchanged + tail, 3),
        "replay_worst_permutation_s": round(worst + tail, 3),
    }


def median_delta(rows, field):
    return round(statistics.median(r[field] - r["elapsed_s"] for r in rows), 3)


def under_budget(rows, field):
    return sum(row[field] < 1200 for row in rows)


def job_totals(rows):
    return {
        "runs": len(rows), "job_s": sum(x["aggregate_job_s"] for x in rows),
        "wait_s": sum(x["aggregate_wait_s"] for x in rows),
        "collection_install_job_s": round(sum(x["collection_install_job_s"] for x in rows), 3),
        "shard_job_s": sum(x["shard_job_s"] for x in rows),
    }


def summarize(rows):
    return {
        **job_totals(rows),
        "actual_under_1200s": under_budget(rows, "elapsed_s"),
        "no_shard_wait_under_1200s": under_budget(rows, "no_shard_wait_s"),
        "no_collection_install_under_1200s": under_budget(rows, "no_collection_install_s"),
        "fixed_start_replay_under_1200s": under_budget(rows, "replay_same_partition_indices_s"),
        "fixed_start_replay_wins": sum(x["replay_same_partition_indices_s"] < x["elapsed_s"] for x in rows),
        "fixed_start_replay_regressions": sum(x["replay_same_partition_indices_s"] > x["elapsed_s"] for x in rows),
        "fixed_start_replay_worst_delta_s": max(
            round(x["replay_same_partition_indices_s"] - x["elapsed_s"], 3) for x in rows
        ),
        "no_shard_wait_median_delta_s": median_delta(rows, "no_shard_wait_s"),
        "no_collection_install_median_delta_s": median_delta(rows, "no_collection_install_s"),
        "fixed_start_replay_median_delta_s": median_delta(rows, "replay_same_partition_indices_s"),
    }


def summarize_groups(rows, groups):
    results = {
        key: summarize([rows[str(run)] for run in group["runs"]])
        for key, group in groups.items()
    }
    results["night"] = summarize([row for row in rows.values() if row["pr"] >= 2216])
    return results


def main():
    sources = read("archive.json")
    replays = read("replay.json")
    if sources.keys() != replays.keys():
        raise ValueError("Inconsistent run sets")
    rows = {run: model(source, replays[run]) for run, source in sources.items()}
    results = summarize_groups(rows, read("comparison.json")["cohorts"])
    print(json.dumps({"groups": results, "rows": rows}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
