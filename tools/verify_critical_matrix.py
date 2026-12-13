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


def read_artifact(path: Path, run: str, head: str, partition: int | None):
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    mode = "collection" if partition is None else "execution"
    if (summary["schema_version"] != 1 or summary["ci"]["run_id"] != run
            or summary["pr_head_sha"] != head or summary["mode"] != mode
            or summary["partition"] != partition or summary["exit_code"] != 0):
        raise ValueError(f"Unexpected run, revision, partition or exit code in {path.name}")
    selections = []
    phases = defaultdict(list)
    with (path / "events.jsonl").open(encoding="utf-8") as events:
        for line in events:
            row = json.loads(line)
            if row["kind"] == "selection":
                selections.append(row["node_ids"])
            elif row["kind"] == "phase":
                phases[row["node_id"]].append((row["phase"], row["outcome"]))
    nodes, = selections
    if not nodes or len(nodes) != len(set(nodes)) or len(nodes) != summary["selected_cases"]:
        raise ValueError(f"Empty, duplicate or incomplete selection in {path.name}")
    if partition is not None and (set(phases) != set(nodes)
                                  or summary["cases_with_teardown_report"] != len(nodes)):
        raise ValueError(f"Incomplete execution in {path.name}")
    return set(nodes), phases, summary["partitions"]


def outcome(node, phases):
    if phases == [("setup", "skipped"), ("teardown", "passed")]:
        return "skipped"
    if (len(phases) == 3 and phases[0] == ("setup", "passed")
            and phases[1] in (("call", "passed"), ("call", "skipped"))
            and phases[2] == ("teardown", "passed")):
        return phases[1][1]
    raise ValueError(f"Missing, duplicate or unsuccessful test phase for {node}: {phases}")


def verify(directory: Path, run: str, head: str, partitions: list[int]):
    reference, _, count = read_artifact(latest(directory, "collection"), run, head, None)
    results = {}
    for index in partitions:
        path = latest(directory, f"shard-{index}")
        nodes, phases, shard_count = read_artifact(path, run, head, index)
        if shard_count != count or not 0 <= index < count:
            raise ValueError(f"Inconsistent partition plan for {path.name}")
        overlap = nodes.intersection(results)
        if overlap:
            raise ValueError(f"Overlapping partitions: {sorted(overlap)[:5]}")
        for node in nodes:
            results[node] = outcome(node, phases[node])
    if reference != results.keys():
        raise ValueError(f"Critical node mismatch: {sorted(reference.symmetric_difference(results))[:5]}")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--run", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--partitions", type=json.loads, required=True)
    args = parser.parse_args()
    results = verify(args.directory, args.run, args.head, args.partitions)
    payload = json.dumps(results, sort_keys=True, separators=(",", ":")).encode()
    (args.directory / "results.json").write_bytes(payload)
    print(f"Critical coverage: {len(results)} distinct nodes, 0 overlaps, {dict(Counter(results.values()))}")
    print(f"Node and outcome SHA-256: {sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
