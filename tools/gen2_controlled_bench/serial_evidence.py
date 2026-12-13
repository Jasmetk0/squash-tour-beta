"""Audit serial reuse, elapsed and CPU times, and the interval through SQLite commit."""

from collections import defaultdict
import json
from math import ceil, isclose
from statistics import mean, median


def require_serial(arm, play, replay):
    for sample in play, replay:
        if any(sample.get(key, 0) for key in ("matches", "transfer_bytes", "input_transfer_bytes",
                                              "restarts", "parent_fallback")):
            raise RuntimeError("Unexpected use of workers")
        for counter in "reused_results", "composed_slots":
            value = sample.get(counter, 0)
            if value < 0 or (value > 0) != (arm == "C") or value != replay.get(counter, 0):
                raise RuntimeError(f"Unexpected {counter} for {arm} in play or replay")


def checked_saves(week):
    saves = week["save_latencies"]
    if [row["revision"] for row in saves] != [pair[0] for pair in week["saved"]]:
        raise RuntimeError("Missing or reordered Save samples")
    if not isclose(sum(row["wall"] for row in saves), week["times"].get("save", 0)):
        raise RuntimeError("Save latency total disagrees with trace")
    for row in saves:
        if not isclose(row["wall"], row["through_commit"] + row["entry_and_gap"] + row["after_save"] + row["tail"]):
            raise RuntimeError("Save split disagrees with wall time")
        if not (0 <= row["through_commit"] <= row["wall"] and row["cpu"] >= 0):
            raise RuntimeError("Unusable Save timers")
    return saves


def distribution(rows):
    samples = sorted(r["wall"] for r in rows)
    extra = {key: sum(row[key] for row in rows) for key in
             ("entry_and_gap", "after_save", "tail", "pending_count", "pending_utf8",
              "pending_text_memory", "stored_bytes")}
    extra["max_pending_utf8"] = max(row["pending_utf8"] for row in rows)
    return dict(count=len(rows), wall=sum(samples), cpu=sum(r["cpu"] for r in rows), **extra,
                through_commit=sum(r["through_commit"] for r in rows), median=median(samples),
                p95=samples[ceil(len(samples) * 0.95) - 1], maximum=samples[-1])


def evidence(arm, weeks, openings, play, replay):
    require_serial(arm, play, replay)
    rows = [r for week in weeks for r in checked_saves(week)]
    groups = defaultdict(list)
    for row in rows:
        groups[row["action"]].append(row)
    return dict(save_all=distribution(rows), save_by_action={k: distribution(v) for k, v in groups.items()},
                cold_reopen_cpu=[event["cpu"] for event in openings[1:]])


def comparison(trial):
    saves = trial["save_all"]
    slots = trial["save_by_action"]["next-slot"]
    return dict(total=trial["total_wall"], play=trial["play_wall"],
                slots=trial["times"]["next-slot"], replay=trial["replay"],
                cpu=trial["parent_cpu"] + trial["child_cpu"], rss_mib=trial["tree_peak_kib"] / 1024,
                save=saves["wall"], save_cpu=saves["cpu"], save_commit=saves["through_commit"],
                save_slots=slots["wall"], save_slot_cpu=slots["cpu"],
                save_other=saves["wall"] - slots["wall"], p95_ms=saves["p95"] * 1000,
                median_ms=saves["median"] * 1000, reopen=trial["cold_reopen"][-1],
                reopen_cpu=trial["cold_reopen_cpu"][-1])


def report(directory, order):
    """Report unrounded observations and spread without assuming independent Save calls."""
    groups = defaultdict(list)
    for i, arm in enumerate(order, 1):
        trial = json.loads((directory / f"{i}{arm}.json").read_text())
        groups[arm].append(comparison(trial))
    summaries = {}
    for arm, trials in groups.items():
        by_metric = {metric: [r[metric] for r in trials] for metric in trials[0]}
        summaries[arm] = {"samples": trials, "mean": {k: mean(v) for k, v in by_metric.items()},
                          "range": {k: max(v) - min(v) for k, v in by_metric.items()}}
    payload = json.dumps(summaries, sort_keys=True)
    (directory / "serial_summary.json").write_text(payload + "\n")
    for arm, statistics in summaries.items():
        print("SERIAL", arm, json.dumps(statistics["mean"]), flush=True)
