"""Run several partitions of the PR-critical selection side by side on one runner.

Every partition stays exactly what it was on a runner of its own: a separate
``run_pr_critical_shard.py`` process that qualifies the runner, checks the
audited plan and writes its own telemetry artifact. Only the waiting changes:
one such process keeps one of the runner's four CPUs busy.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
import json
import os
import signal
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


def stop_unfinished(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def show_log(partition, path, code):
    print(f"::group::Critical partition {partition}, exit code {code}")
    try:
        with path.open(encoding="utf-8", errors="replace") as log:
            for line in log:
                print(line, end="")
    except OSError as error:
        print(f"Cannot read partition {partition} log: {error}", file=sys.stderr)
        return False
    finally:
        print("\n::endgroup::", flush=True)
    return True


@contextmanager
def sigterm_checkpoints():
    """Defer SIGTERM until no child can be lost between launch and registration."""
    if os.name != "posix":
        yield None
        return

    requested = False

    def request_stop(_signum, _frame):
        nonlocal requested
        requested = True

    def check():
        if requested:
            raise SystemExit(128 + signal.SIGTERM)

    previous = signal.signal(signal.SIGTERM, request_stop)
    try:
        yield check
        check()
    finally:
        signal.signal(signal.SIGTERM, previous)


def wait_partition(process, check_cancelled):
    if check_cancelled is None:
        return process.wait()
    while True:
        check_cancelled()
        try:
            return process.wait(timeout=0.25)
        except subprocess.TimeoutExpired:
            continue


def _launch_partitions(partitions, telemetry, reference, check_cancelled, cleanup, running):
    for partition in partitions:
        if check_cancelled is not None:
            check_cancelled()
        path = telemetry / f"partition-{partition}.log"
        with path.open("wb") as log:
            process = start(partition, telemetry, reference, log)
            cleanup.callback(stop_unfinished, process)
            running[partition] = path, process


def _show_partition_logs(running, codes):
    complete = True
    for partition, (path, _) in running.items():
        if not show_log(partition, path, codes.get(partition, "none")):
            complete = False
    return complete


def run_partitions(partitions, telemetry, reference, *, check_cancelled=None):
    running = {}
    codes = {}
    try:
        with ExitStack() as cleanup:
            _launch_partitions(partitions, telemetry, reference, check_cancelled, cleanup, running)
            for partition, (_, process) in running.items():
                codes[partition] = wait_partition(process, check_cancelled)
    finally:
        # Even a partial launch must stop all writers before reading any log.
        logs_complete = _show_partition_logs(running, codes)
    if not logs_complete:
        raise OSError("Incomplete critical partition logs")
    return codes


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--partitions", required=True, help="JSON list of the partitions of this runner")
    parser.add_argument("--telemetry-root", type=Path, required=True)
    parser.add_argument("--collection-reference", type=Path, required=True)
    args = parser.parse_args()
    partitions = checked_partitions(args.partitions)
    args.telemetry_root.mkdir(parents=True)

    with sigterm_checkpoints() as check_cancelled:
        codes = run_partitions(
            partitions, args.telemetry_root, args.collection_reference, check_cancelled=check_cancelled,
        )
    failed = sorted(partition for partition, code in codes.items() if code)
    if failed:
        print(f"Failed critical partitions: {failed}. Open their groups above.")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
