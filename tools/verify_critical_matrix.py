"""Verify the executed critical matrix against its unpartitioned collection."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path


def latest(directory: Path, label: str) -> Path:
    artifacts = list(directory.glob(f"pytest-{label}-attempt-*"))
    if not artifacts:
        raise ValueError(f"Missing telemetry for {label}")
    # Re-running failed jobs retains the artifacts of successful partitions.
    return max(artifacts, key=lambda path: int(path.name.rsplit("-", 1)[1]))


def check_identity(summary, run, head, partition):
    mode = "collection" if partition is None else "execution"
    expected = {
        "schema_version": 1, "pr_head_sha": head, "mode": mode,
        "partition": partition, "exit_code": 0,
    }
    if summary["ci"]["run_id"] != run:
        raise ValueError("Unexpected workflow run")
    for field, value in expected.items():
        if summary[field] != value:
            raise ValueError(f"Unexpected {field} in {mode} telemetry for partition {partition}")


def read_events(path):
    selections = []
    phases = defaultdict(list)
    with path.open(encoding="utf-8") as events:
        for line in events:
            row = json.loads(line)
            if row["kind"] == "selection":
                selections.append(row["node_ids"])
            elif row["kind"] == "phase":
                phases[row["node_id"]].append((row["phase"], row["outcome"]))
    nodes, = selections
    return nodes, phases


def selected_nodes(path, nodes, expected_count):
    selected = set(nodes)
    if not selected:
        raise ValueError(f"Empty selection in {path.name}")
    if len(selected) != len(nodes):
        raise ValueError(f"Duplicate node ID within {path.name}")
    if len(nodes) != expected_count:
        raise ValueError(f"Expected {expected_count} cases in {path.name}, received {len(nodes)}")
    return selected


def read_artifact(path: Path, run: str, head: str, partition: int | None):
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    check_identity(summary, run, head, partition)
    raw_nodes, phases = read_events(path / "events.jsonl")
    nodes = selected_nodes(path, raw_nodes, summary["selected_cases"])
    if partition is not None:
        if set(phases) != nodes or summary["cases_with_teardown_report"] != len(nodes):
            raise ValueError(f"Incomplete execution in {path.name}")
    return nodes, phases, summary["partitions"]


def outcome(node, phases):
    match phases:
        case [("setup", "skipped"), ("teardown", "passed")]:
            return "skipped"
        case [("setup", "passed"), ("call", "passed" | "skipped" as result), ("teardown", "passed")]:
            return result
        case _:
            raise ValueError(f"Missing, duplicate or unsuccessful test phase for {node}: {phases}")


def add_partition(results, nodes, phases):
    overlap = nodes.intersection(results)
    if overlap:
        raise ValueError(f"Overlapping partitions: {sorted(overlap)[:5]}")
    for node in nodes:
        results[node] = outcome(node, phases[node])


def verify(directory: Path, run: str, head: str, partitions: list[int]):
    reference, _, count = read_artifact(latest(directory, "collection"), run, head, None)
    results = {}
    for index in partitions:
        path = latest(directory, f"shard-{index}")
        nodes, phases, shard_count = read_artifact(path, run, head, index)
        if shard_count != count or not 0 <= index < count:
            raise ValueError(f"Inconsistent partition plan for {path.name}")
        add_partition(results, nodes, phases)
    compare_selection(reference, results)
    return results


def compare_selection(reference, results):
    missing = reference.difference(results)
    extra = results.keys() - reference
    if missing or extra:
        raise ValueError(
            f"Critical node mismatch: {len(missing)} missing {sorted(missing)[:5]}, "
            f"{len(extra)} unexpected {sorted(extra)[:5]}"
        )


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--run", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--partitions", type=json.loads, required=True)
    return parser.parse_args()


def report(directory, results):
    payload = json.dumps(results, sort_keys=True, separators=(",", ":")).encode()
    (directory / "results.json").write_bytes(payload)
    print(f"Critical coverage: {len(results)} distinct nodes, 0 overlaps, {dict(Counter(results.values()))}")
    print(f"Node and outcome SHA-256: {sha256(payload).hexdigest()}")


if __name__ == "__main__":
    args = parse_args()
    report(args.directory, verify(args.directory, args.run, args.head, args.partitions))
