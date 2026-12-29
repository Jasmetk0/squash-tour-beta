"""Sample a Linux lab command including helpers, with optional psutil in the observer only.

The tree's CPU total comes from wait accounting. Separate child durations and CPU
are samples of the W52 campaign's segment and audit processes, not exact boundaries.
No injection into the profiled interpreter, and no publication of command lines.
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path


def _stage(argv):
    if (
        argv[1:3] == ["-m", "tests.support.ordinary_template_season_runner"]
        and len(argv) == 10
        and all(value.isdecimal() and len(value) <= 5 for value in argv[7:9])
    ):
        return "play-{}-{}".format(*argv[7:9])
    if argv[1:4] == ["-m", "beta_engine.experiment_gen2.internal", "audit"]:
        return "audit"
    return None


def _sample(psutil, pid, elapsed, stages):
    try:
        root = psutil.Process(pid)
        members = [root, *root.children(recursive=True)]
    except psutil.NoSuchProcess:
        return 0, 0, 0, 0
    active = []
    rss = pss = spawned = observed = 0
    for process in members:
        try:
            argv = process.cmdline()
            memory = process.memory_full_info()
            label = _stage(argv)
            if label:
                cpu = process.cpu_times()
                key = (process.pid, process.create_time())
                row = stages.setdefault(
                    key, {"stage": label, "first_s": elapsed, "samples": 0}
                )
                active.append(row)
                row["last_s"] = elapsed
                row["samples"] += 1
                row["cpu_process_s"] = cpu.user + cpu.system
                row["rss_kib"] = max(row.get("rss_kib", 0), memory.rss // 1024)
                row["pss_kib"] = max(row.get("pss_kib", 0), memory.pss // 1024)
        except (psutil.NoSuchProcess, FileNotFoundError):
            continue
        observed += 1
        spawned += int(
            process.pid != pid
            and "-c" in argv
            and "--multiprocessing-fork" in argv
            and any("spawn_main(" in arg for arg in argv)
        )
        rss += memory.rss // 1024
        pss += memory.pss // 1024
    for row in active:
        row["tree_rss_kib"] = max(row.get("tree_rss_kib", 0), rss)
        row["tree_pss_kib"] = max(row.get("tree_pss_kib", 0), pss)
    return observed, spawned, rss, pss


def _stop(process):
    # Keep the leader unreaped until after the last group signal. Even if it
    # exits on SIGTERM, the group can still contain a busy helper.
    try:
        os.killpg(process.pid, signal.SIGTERM)
        time.sleep(1)
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    finally:
        process.wait()


@contextmanager
def _command(command):
    # Handle a stop request even during Popen. Only signal this new group.
    interrupted = []

    def cancel(signum, frame):
        interrupted.append(signum)

    previous = signal.signal(signal.SIGTERM, cancel)
    try:
        process = subprocess.Popen(command, start_new_session=True)
        try:
            yield process, interrupted
        finally:
            if process.returncode is None:
                _stop(process)
    finally:
        signal.signal(signal.SIGTERM, previous)
    if interrupted:
        raise SystemExit(128 + interrupted[0])


def observe(command, *, interval_ms=250, on_sample=None):
    """Run once in a fresh observer. on_sample may enforce local capacity limits."""
    if not sys.platform.startswith("linux"):
        raise RuntimeError("The tree probe requires Linux")
    if not 10 <= interval_ms <= 60000 or not command:
        raise ValueError("Expected a command and an interval from 10 to 60000 ms")
    import resource

    import psutil

    def usage():
        return resource.getrusage(resource.RUSAGE_CHILDREN)

    stages = {}
    peaks = (0, 0, 0, 0)
    before = usage()
    if before.ru_maxrss:
        raise RuntimeError(
            "Start this probe in a fresh process for an independent peak"
        )
    start = time.perf_counter()
    with _command(command) as (process, interrupted):
        while not interrupted and process.poll() is None:
            elapsed = time.perf_counter() - start
            values = _sample(psutil, process.pid, elapsed, stages)
            peaks = tuple(map(max, peaks, values))
            if on_sample is not None:
                on_sample(elapsed, *values)
            try:
                process.wait(timeout=interval_ms / 1000)
            except subprocess.TimeoutExpired:
                continue
    elapsed = time.perf_counter() - start
    after = usage()
    user = after.ru_utime - before.ru_utime
    system = after.ru_stime - before.ru_stime
    return {
        "status": process.returncode,
        "elapsed": elapsed,
        "tree_cpu_s": user + system,
        "user": user,
        "sys": system,
        "largest_process_peak_kib": after.ru_maxrss,
        "sampled_procs": peaks[0],
        "sampled_spawns": peaks[1],
        "sampled_rss_kib": peaks[2],
        "sampled_pss_kib": peaks[3],
        "requested_interval_s": interval_ms / 1000,
        "psutil": psutil.__version__,
        "sampled_stages": list(stages.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path, required=True)
    parser.add_argument("--interval-ms", type=int, default=250)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("Provide the lab command after --")
    with args.json_out.open("x", encoding="utf-8") as out:
        report = observe(command, interval_ms=args.interval_ms)
        json.dump(report, out, indent=2)
    return report["status"]


if __name__ == "__main__":
    sys.exit(main())
