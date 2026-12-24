"""Run several partitions of the PR-critical selection side by side on one runner.

Every partition stays exactly what it was on a runner of its own: a separate
``run_pr_critical_shard.py`` process that qualifies the runner, checks the
audited plan and writes its own telemetry artifact. Only the waiting changes:
one such process keeps one of the runner's four CPUs busy.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SHARD = Path(__file__).with_name("run_pr_critical_shard.py")


def runner_groups(partitions, lanes):
    """Spread the audited partitions over as few runners as ``lanes`` allows."""
    if lanes < 1:
        raise ValueError("At least one lane is required")
    runners = -(-len(partitions) // lanes)
    return [partitions[index::runners] for index in range(runners)]


def checked_partitions(text):
    partitions = json.loads(text)
    if (type(partitions) is not list or not partitions
            or any(type(index) is not int or index < 0 for index in partitions)
            or len(set(partitions)) != len(partitions)):
        raise ValueError("Expected a JSON list of distinct partition indices")
    return partitions


def start(partition, telemetry, reference, log):
    return subprocess.Popen(
        [sys.executable, str(SHARD), "--partition", str(partition),
         "--telemetry-dir", str(telemetry / f"pytest-shard-{partition}"),
         "--collection-reference", str(reference)],
        env={**os.environ, "CRITICAL_PARTITION": str(partition)},
        stdout=log, stderr=subprocess.STDOUT,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--partitions", required=True, help="JSON list of the partitions of this runner")
    parser.add_argument("--telemetry-root", type=Path, required=True)
    parser.add_argument("--collection-reference", type=Path, required=True)
    args = parser.parse_args()
    partitions = checked_partitions(args.partitions)
    args.telemetry_root.mkdir(parents=True)

    running = {}
    for partition in partitions:
        path = args.telemetry_root / f"partition-{partition}.log"
        with path.open("wb") as log:
            running[partition] = path, start(partition, args.telemetry_root, args.collection_reference, log)
    codes = {}
    try:
        for partition, (_, process) in running.items():
            codes[partition] = process.wait()
    finally:
        # A cancelled or timed-out runner still shows what every partition did.
        for partition, (path, process) in running.items():
            if process.poll() is None:
                process.terminate()
            print(f"::group::Critical partition {partition}, exit code {codes.get(partition, 'none')}")
            print(path.read_text(encoding="utf-8", errors="replace"))
            print("::endgroup::", flush=True)
    failed = sorted(partition for partition, code in codes.items() if code)
    if failed:
        print(f"Failed critical partitions: {failed}. Open their groups above.")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
