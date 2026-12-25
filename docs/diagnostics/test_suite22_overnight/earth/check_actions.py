"""Verify the focused module and fixture observations against the pinned captures."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from closure_schedule import HINTS, STUDY, checksum, require

from tools import critical_costs as costs


def timing(receipts, records, fixtures, partitions):
    for record in records:
        if record["kind"] == "phase":
            receipts[record["node_id"]] += costs.seconds(record)
        elif record["kind"] == "fixture_setup" and record["fixture"] in fixtures:
            fixtures[record["fixture"]].append(
                [partitions, round(costs.seconds(record), 4)]
            )


def recorded_totals(directory, pin, selected):
    fixtures = {name: [] for name in selected}
    receipts = Counter()
    for n in range(pin["shards"]):
        path = directory / f"pytest-shard-{n}-attempt-{pin['attempt']}"
        summary, events = costs.read_telemetry(path, pin)
        require(summary["partition"] == n, "Different partition")
        timing(receipts, events, fixtures, n)
    return receipts, fixtures


def by_module(observed, capture, receipts, results):
    count = 0
    for path, row in observed["modules"].items():
        actual = capture.modules[path]
        require(actual.shard == row["partition"], "Different placement")
        require(
            actual.cases == row["count"] == len(row["nodes"]),
            "Different number of cases",
        )
        require(
            round(actual.phase_seconds, 4) == row["phase_seconds"], "Different duration"
        )
        ids = [f"{path}::{test}" for test in row["nodes"]]
        require(
            costs.module_ids_digest(ids) == actual.ids, "Different order or node IDs"
        )
        for node, value in zip(ids, row["nodes"].values(), strict=True):
            require(results[node] == "passed", "Missing outcome")
            require(round(receipts[node], 4) == value, "Different timing")
            count += 1
    return count


def confirm(pin, row, origin, groups):
    require(
        pin["head"] == row["pr_head"] and pin["checkout"] == row["sha"],
        "Unexpected commit",
    )
    require(pin["environment"] == row["runner"], "Unexpected runner")
    require(
        row["matrix_results_sha256"] == pin["results_sha256"],
        "Different outcome digest",
    )
    outcomes = costs.read_json(
        origin / f"critical-results-attempt-{pin['attempt']}" / "results.json"
    )
    require(
        row["critical_outcomes"] == dict(Counter(outcomes.values())),
        "Different outcomes",
    )
    source = costs.read_capture(origin, pin, groups)
    selected = row["fixture_setup_partition_seconds"]
    measured, fixtures = recorded_totals(origin, pin, selected)
    require(fixtures == selected and all(fixtures.values()), "Broken setup assignment")
    return by_module(row, source, measured, outcomes)


def audit(manifest, archives, actions):
    spec = costs.read_json(manifest)
    study = costs.read_json(STUDY / "study.json")
    require(checksum(HINTS) == spec["hints_sha256"], "Use the pinned scheduler")
    groups = {key: set(values) for key, values in study["consumers"].items()}
    records = costs.read_json(actions)
    first = records[0]
    focus = first["modules"]
    fixtures = first["fixture_setup_partition_seconds"]
    require(len(focus) == 15 and len(fixtures) == 10, "Different scope")
    count = 0
    for pin, row in zip(spec["captures"], records, strict=True):
        require(row["run_id"] == pin["run"], "Wrong order")
        require(row["modules"].keys() == focus.keys(), "Changed module list")
        require(
            row["fixture_setup_partition_seconds"].keys() == fixtures.keys(),
            "Different fixture scope",
        )
        require(
            all(
                v["nodes"].keys() == focus[k]["nodes"].keys()
                for k, v in row["modules"].items()
            ),
            "Different focus",
        )
        directory = archives / str(pin["run"]) / "unpacked"
        n = confirm(pin, row, directory, groups)
        require(n == 95, "Missing observations")
        count += n
    print(
        f"Verified {count} passed node observations, {len(fixtures)} fixture definitions and {len(records)} captures"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("archives", type=Path)
    parser.add_argument("actions", type=Path)
    args = parser.parse_args()
    audit(args.manifest, args.archives, args.actions)
