"""Run one runner's part of the backend suite in several pytest processes.

A standard CI runner has four CPUs, but one pytest process keeps only one of
them busy. This runner collects the complete selection once, spreads whole test
files over every lane of every runner by measured duration, and starts the lanes
of this runner side by side. Each lane is an ordinary, separate pytest process.

The estimates decide only where a file runs. Nothing is left out because of
them: each lane compares the test IDs it collected with the complete collection
and writes a manifest with every outcome. ``tools/diagnostics/
check_test_partition.py`` accepts the run only if the manifests of all lanes
together name every collected test exactly once.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = Path(__file__).with_name("test_file_seconds.json")
PLUGIN = "tools.test_lanes_plugin"
# A new file has no measurement. Two seconds per test is above the usual cost,
# so an unknown file is placed early instead of being added to a full lane.
UNKNOWN_TEST_SECONDS = 2.0
# A pytest process that has run for an hour holds up to 4.5 GB by itself. Only a
# file clearly above that is large for a reason of its own.
LARGE_FILE_MIB = 5000


def digest(node_ids):
    return hashlib.sha256("\n".join(sorted(node_ids)).encode()).hexdigest()


def by_file(node_ids):
    files = defaultdict(list)
    for node_id in node_ids:
        files[node_id.split("::", 1)[0]].append(node_id)
    return dict(files)


def estimate(files, weights):
    return {name: max(float(weights.get(name, len(nodes) * UNKNOWN_TEST_SECONDS)), 0.01)
            for name, nodes in files.items()}


def assign(costs, lanes):
    """Longest file first, always to the lane with the least estimated work."""
    if lanes < 1:
        raise ValueError("At least one lane is required")
    plan, load = [[] for _ in range(lanes)], [0.0] * lanes
    for name in sorted(costs, key=lambda item: (-costs[item], item)):
        target = min(range(lanes), key=lambda index: (load[index], index))
        plan[target].append(name)
        load[target] += costs[name]
    return [sorted(files) for files in plan], load


def lanes_of_runners(plan, peaks, runners):
    """Spread the lanes with the largest files, so that one runner's memory lasts.

    Lanes of a runner reach their peaks at unknown times, hence the sum counts.
    Without measured peaks the longest lanes go to different runners.
    """
    need = [max((peaks.get(name, 0) for name in files), default=0) for files in plan]
    owned, total = [[] for _ in range(runners)], [0] * runners
    room = -(-len(plan) // runners)
    for lane in sorted(range(len(plan)), key=lambda index: (-need[index], index)):
        target = min((index for index in range(runners) if len(owned[index]) < room),
                     key=lambda index: (total[index], len(owned[index]), index))
        owned[target].append(lane)
        total[target] += need[lane]
    return [sorted(lanes) for lanes in owned]


def checked_paths(paths):
    """Only existing files and directories of this checkout, never a pytest option."""
    known = []
    for name in paths:
        path = (ROOT / name).resolve()
        if not path.exists() or not path.is_relative_to(ROOT):
            raise SystemExit(f"Not a path of this checkout: {name}")
        known.append(path.relative_to(ROOT).as_posix())
    return known


def largest_first(files, peaks):
    """A large file runs before the other lanes of its runner have grown.

    A pytest process keeps growing for as long as it runs, so the same file at
    the end of its lane would need its memory when the neighbours hold the most.
    """
    return sorted(files, key=lambda name: (-peaks.get(name, 0), name))


def pytest_command(marker, *extra):
    return [sys.executable, "-m", "pytest", "-p", PLUGIN, "-o", "addopts=", "-m", marker, *extra]


def collect(marker, paths, output):
    environment = {**os.environ, "TEST_LANES_COLLECTION": str(output)}
    result = subprocess.run(pytest_command(marker, "--collect-only", "-qq", "-p", "no:cacheprovider", *paths),
                            cwd=ROOT, env=environment, capture_output=True, text=True, check=False)
    if result.returncode:
        raise SystemExit(f"Collection failed:\n{result.stdout[-20000:]}\n{result.stderr[-20000:]}")
    return json.loads(output.read_text(encoding="utf-8"))


def tree_mib(roots, proc=Path("/proc")):
    """Resident memory of every root process with all its descendants, in MiB."""
    parents, resident = {}, {}
    page = os.sysconf("SC_PAGE_SIZE")
    for entry in proc.iterdir():
        if entry.name.isdigit():
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            except (OSError, IndexError):
                continue  # the process has just ended
            parents[int(entry.name)], resident[int(entry.name)] = int(fields[1]), int(fields[21]) * page
    total = dict.fromkeys(roots, 0)
    for pid, size in resident.items():
        while pid in parents:
            if pid in total:
                total[pid] += size
                break
            pid = parents[pid]
    return {pid: size // 2**20 for pid, size in total.items()}


class MemoryWatch(threading.Thread):
    """Sample every lane's process tree and remember the peak of each test file."""

    def __init__(self, seconds=1.0, report_seconds=300.0):
        super().__init__(daemon=True)
        self.lanes, self.peaks, self.total = {}, {}, 0
        self.seconds, self.ended = seconds, threading.Event()
        self.report_seconds = report_seconds

    def report(self, lanes, sizes):
        """A runner that runs out of memory disappears with every file it wrote.
        Only what the job log already holds then tells what was running."""
        state = {}
        for pid, folder in lanes.items():
            try:
                name = (folder / "current").read_text(encoding="utf-8")
            except OSError:
                name = ""
            state[folder.name] = [name, sizes[pid]]
        print("TEST_LANE_MEMORY", json.dumps({"mib": state, "peak_total_mib": self.total}), flush=True)

    def run(self):
        reported = time.monotonic()
        while not self.ended.wait(self.seconds):
            lanes = dict(self.lanes)
            sizes = tree_mib(lanes)
            self.total = max(self.total, sum(sizes.values()))
            if lanes and time.monotonic() - reported >= self.report_seconds:
                reported = time.monotonic()
                self.report(lanes, sizes)
            for pid, folder in lanes.items():
                try:
                    name = (folder / "current").read_text(encoding="utf-8")
                except OSError:
                    continue  # still collecting
                if name:
                    peaks = self.peaks.setdefault(folder, {})
                    peaks[name] = max(peaks.get(name, 0), sizes[pid])


def run_lane(index, total, files, collected, marker, output, extra, watch):
    """Run one lane to its end and return its exit code and resources."""
    folder = output / f"lane-{index}"
    folder.mkdir(parents=True)
    expected = [node for node in collected if node.split("::", 1)[0] in set(files)]
    selection = folder / "expected.json"
    selection.write_text(json.dumps({
        "all": len(collected), "all_digest": digest(collected), "shard": index, "shards": total,
        "expected": expected,
    }), encoding="utf-8")
    environment = {**os.environ, "TEST_LANES_EXPECTED": str(selection),
                   "TEST_LANES_MANIFEST": str(folder / "partition.json")}
    with TemporaryDirectory(prefix=f"lane-{index}-") as temporary, \
            (folder / "output.log").open("wb") as log:
        command = pytest_command(marker, "-q", "--tb=short", "-ra", "--durations=20",
                                 "-p", "no:cacheprovider", f"--basetemp={temporary}/pytest",
                                 f"--junitxml={folder / 'regression.xml'}", *extra, *files)
        started = time.monotonic()
        process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT)
        watch.lanes[process.pid] = folder
        if hasattr(os, "wait4"):
            _, status, usage = os.wait4(process.pid, 0)
            process.returncode = code = os.waitstatus_to_exitcode(status)
            cpu, peak = usage.ru_utime + usage.ru_stime, usage.ru_maxrss // 1024
        else:
            code, cpu, peak = process.wait(), None, None
        del watch.lanes[process.pid]
    selection.unlink()
    (folder / "peak_mib.json").write_text(json.dumps(watch.peaks.get(folder, {}), indent=1), encoding="utf-8")
    return {"lane": index, "exit_code": code, "files": len(files), "tests": len(expected),
            "wall_seconds": round(time.monotonic() - started, 1),
            "cpu_seconds": cpu and round(cpu, 1), "peak_rss_mib": peak}


def run_lanes(plan, indices, collected, marker, output, extra):
    results = {}
    watch = MemoryWatch()
    if Path("/proc/self/stat").is_file():
        watch.start()

    def work(index):
        result = run_lane(index, len(plan), plan[index], collected, marker, output, extra, watch)
        results[index] = result
        print("TEST_LANE", json.dumps(result), flush=True)

    # Threads only wait for their pytest processes.
    threads = [threading.Thread(target=work, args=(index,)) for index in indices if plan[index]]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    watch.ended.set()
    print("Peak resident memory of all lanes together", watch.total, "MiB", flush=True)
    if len(results) != len(threads):
        raise RuntimeError("A lane ended without a result")
    return [results[index] for index in sorted(results)]


def measured_files(reports):
    """Seconds of every test file from JUnit reports of complete lanes."""
    seconds = defaultdict(float)
    for report in reports:
        for case in ElementTree.parse(report).iter("testcase"):
            parts = case.get("classname").split(".")
            for size in range(len(parts), 0, -1):
                name = "/".join(parts[:size]) + ".py"
                if (ROOT / name).is_file():
                    seconds[name] += float(case.get("time"))
                    break
            else:
                raise ValueError(f"Unknown test file of {case.get('classname')}")
    return {name: round(value, 2) for name, value in sorted(seconds.items())}


def measured_peaks(reports):
    """Large files only: memory decides which lanes may share a runner."""
    peaks = {}
    for report in reports:
        for name, size in json.loads(report.read_text(encoding="utf-8")).items():
            if size >= LARGE_FILE_MIB:
                peaks[name] = max(peaks.get(name, 0), size)
    return dict(sorted(peaks.items()))


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--runner", type=int, default=0)
    parser.add_argument("--runners", type=int, default=1)
    parser.add_argument("--lanes", type=int, default=3, help="pytest processes on this runner")
    parser.add_argument("--output", type=Path, help="new directory for manifests and logs")
    parser.add_argument("--measure", type=Path, metavar="OUTPUT",
                        help="print the seconds of every test file from finished lanes and stop")
    parser.add_argument("--marker", default="not long_season")
    parser.add_argument("--weights", type=Path, default=WEIGHTS)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--pytest-arg", action="append", default=[], help="extra argument of every lane")
    parser.add_argument("paths", nargs="*", default=["tests"])
    args = parser.parse_args()
    if (args.output is None) == (args.measure is None):
        parser.error("Use either --output or --measure")
    if not (0 <= args.runner < args.runners and args.lanes > 0):
        parser.error("--runner must be below --runners and --lanes must be positive")
    return args


def main():
    args = parse_args()
    if args.measure is not None:
        seconds = measured_files(sorted(args.measure.rglob("regression.xml")))
        peaks = measured_peaks(sorted(args.measure.rglob("peak_mib.json")))
        print(json.dumps({"peak_mib": peaks, "seconds": seconds}, indent=1))
        return 0
    output = args.output.resolve()
    output.mkdir(parents=True)
    collected = collect(args.marker, checked_paths(args.paths), output / "collection.json")
    files = by_file(collected)
    weights = json.loads(args.weights.read_text(encoding="utf-8"))
    plan, load = assign(estimate(files, weights["seconds"]), args.runners * args.lanes)
    peaks = weights.get("peak_mib", {})
    owned = lanes_of_runners(plan, peaks, args.runners)
    plan = [largest_first(lane, peaks) for lane in plan]
    print(f"{len(collected)} tests in {len(files)} files, {len(plan)} lanes, estimated seconds",
          [round(value) for value in load], flush=True)
    if not all(plan):
        raise SystemExit(f"Only {len(files)} files for {len(plan)} lanes. Use fewer runners or lanes.")
    if args.plan_only:
        return 0
    results = run_lanes(plan, owned[args.runner],
                        collected, args.marker, output, args.pytest_arg)
    for result in results:
        log = (output / f"lane-{result['lane']}" / "output.log").read_text(encoding="utf-8", errors="replace")
        print(f"===== lane {result['lane']}, exit code {result['exit_code']} =====")
        # A failure is shown completely, a passing lane by its summary.
        print(log if result["exit_code"] else log[-4000:], flush=True)
    return int(any(result["exit_code"] for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
