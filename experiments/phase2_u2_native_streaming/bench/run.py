"""U2 Linux codec-only experiment. One Python worker at a time, JSON on stdout."""

from __future__ import annotations

import argparse
import cProfile
import hashlib
import json
import lzma
import math
import os
import platform
import resource
import sqlite3
import statistics
import subprocess
import sys
import time
import tracemalloc
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import corpus
from corpus import MAX_BODY, MAX_COUNT, MAX_RAW, MIB, digest, file_digest, require

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
CANDIDATES = ("legacy", "wide", "adaptive")
SAMPLE_SECONDS = 0.025
MAX_WALL = 3600
MAX_WORKER = 600
MAX_SERIES_BYTES = 16 * MAX_RAW
# No staging DB or Python bytecode. The result is a single bounded JSON document.
MAX_OUTPUT = 4 * MIB
MAX_CHILD_OUTPUT = 64 * 1024
XZ = b"\xfd7zXZ\x00"


def schedule(modes, repeats, profile):
    for candidate in modes:
        groups = ("AB",) if profile else ("AA",) + ("ABBA", "BAAB") * repeats
        for seq, group in enumerate(groups):
            for index, arm in enumerate(group):
                yield {
                    "candidate": candidate, "block": seq, "group": group,
                    "position": index, "arm": arm, "mode": "stock" if arm == "A" else candidate,
                }


def stats(values):
    count = len(values)
    return {
        "n": count, "median": statistics.median(values),
        "sample_variance": statistics.variance(values) if count > 1 else None,
        "min": min(values), "max": max(values),
        "p95_nearest_rank": sorted(values)[math.ceil(count * .95) - 1] if count >= 20 else None,
    }


class Timers:
    def __init__(self):
        self.wall = Counter()
        self.cpu = Counter()
        self.calls = Counter()

    def __call__(self, label, fn, *args):
        start = time.perf_counter_ns()
        cpu = time.process_time_ns()
        value = fn(*args)
        self.cpu[label] += time.process_time_ns() - cpu
        self.wall[label] += time.perf_counter_ns() - start
        self.calls[label] += 1
        return value

    def report(self):
        return {
            k: {"wall_ns": self.wall[k], "cpu_ns": self.cpu[k], "calls": self.calls[k]}
            for k in sorted(self.calls)
        }


def unpack_stock(body, size):
    """Independent, bounded one-member decoder for real and synthetic originals."""
    if body.startswith(XZ):
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 * MIB)
    else:
        decoder = zlib.decompressobj()
    raw = decoder.decompress(body, size + 1)
    require(decoder.eof and len(raw) == size and not decoder.unused_data, "stock bounds")
    return raw


class Trial:
    def __init__(self, codec, mode):
        self.codec, self.mode = codec, mode
        self.times = Timers()
        self.counts = Counter()
        self.by_kind = defaultdict(Counter)
        self.receipt = hashlib.sha256()
        self.selected = hashlib.sha256()
        self.probes = []

    def _trial_width(self, code):
        self.counts[f"trial_width_code_{code}"] += 1

    def choose(self, raw, original):
        # Common write comparison starts from canonical bytes. Store a stock copy
        # on incompatible envelopes. Include the regeneration charge in both arms.
        regenerated = self.codec.encode(raw, "stock")
        if regenerated != original:
            return "envelope", original
        if self.mode == "stock":
            return "baseline", original
        if len(raw) < 256:
            return "small", original
        proposed = self.codec.encode_candidate(raw, self.mode, len(original),
                                               on_width=self._trial_width)
        if proposed is None:
            return "size", original
        require(len(proposed) + 1 < len(original), "non-saving candidate")
        return "selected", b"U" + proposed

    def read(self, record):
        key, expected, stored, transformed = record
        if not transformed:
            actual = unpack_stock(stored, len(expected))
        elif self.mode == "legacy":
            import variants
            actual = variants.decode("wide", stored[1:], len(expected))
        else:
            actual = self.codec.decode(stored[1:], len(expected))
        require(actual == expected and digest(actual) == key, "canonical byte identity")
        return actual

    @staticmethod
    def reconstruct(actual, original, stored, transformed):
        restored = zlib.compress(actual, 6) if transformed else stored
        require(restored == original, "stock envelope identity")

    def batch(self):
        return sum(len(self.read(r)) for r in self.probes)

    def visit(self, kind, key, raw, original):
        require(0 < len(raw) <= MAX_BODY and digest(raw) == key, "invalid body")
        require(self.counts["records"] < MAX_COUNT, "count limit")
        require(self.counts["raw_bytes"] + len(raw) <= MAX_RAW, "total limit")
        # Corpus commitment includes exact order, authenticated body and envelope.
        self.receipt.update(bytes.fromhex(key))
        self.receipt.update(hashlib.sha256(original).digest())
        self.receipt.update(len(raw).to_bytes(4, "big") + len(original).to_bytes(4, "big"))
        reason, stored = self.times("encode", self.choose, raw, original)
        transformed = reason == "selected"
        record = (key, raw, stored, transformed)
        actual = self.times("decode_verified", self.read, record)
        self.times("envelope_restore", self.reconstruct, actual, original, stored, transformed)
        if kind == "slot" and len(self.probes) < 3:
            self.probes.append(record)
        self.selected.update(hashlib.sha256(stored).digest())
        fallback = self.mode != "stock" and not transformed
        for counts in (self.counts, self.by_kind[kind]):
            counts.update({
                "records": 1, "raw_bytes": len(raw), "stock_bytes": len(original),
                "stored_bytes": len(stored), "reason_" + reason: 1,
                "fallback_records": int(fallback),
                "fallback_stock_bytes": len(original) if fallback else 0,
            })

    def measure(self, args):
        rows = (corpus.real(args.source, args.receipt, self.times) if args.source
                else corpus.synthetic(args.partition, args.mib * MIB))
        for row in rows:
            self.visit(*row)
        require(len(self.probes) == 3, "need three slots")
        one = self.times("read_one", self.read, self.probes[0])
        batch = self.times("read_three", self.batch)
        return {
            "input_sha256": self.receipt.hexdigest(), "stored_sha256": self.selected.hexdigest(),
            "counts": self.counts, "by_kind": self.by_kind,
            "read_one_bytes": len(one), "read_three_bytes": batch, "times": self.times.report(),
        }


def profile_rows(profiler):
    def describe(entry):
        code = entry.code
        name = (code if isinstance(code, str) else Path(code.co_filename).name + ":" + code.co_name)
        return {
            "function": name, "calls": entry.callcount, "self_s": entry.inlinetime,
            "cumulative_s": entry.totaltime,
        }

    top = sorted(profiler.getstats(), key=lambda e: e.inlinetime, reverse=True)[:15]
    return [describe(e) for e in top]


def io_snapshot():
    try:
        lines = Path("/proc/self/io").read_text().splitlines()
        return {key: int(value) for key, value in (s.split(":") for s in lines)}
    except (OSError, ValueError):
        return {}


def run_worker(args, mode):
    if mode == "preflight":
        return corpus.preflight(args.source, args.receipt, args.weeks)
    sys.path.insert(0, str(ROOT))
    sys.path.insert(1, str(corpus.U))
    from codec import Codec

    if args.library:
        require(file_digest(args.library) == args.library_sha, "library changed")
    native = args.library if mode in ("wide", "adaptive") else None
    codec = Codec(native, profile=args.profile)
    if mode == "legacy":
        import variants
        require(Path(variants.__file__).resolve() == corpus.U / "variants.py", "wrong U")
    noise = Timers()
    for _ in range(1000):
        noise("empty", lambda: None)
    trial = Trial(codec, mode)
    if args.profile:
        profiler = cProfile.Profile(timer=time.process_time)
        tracemalloc.start()
        profiler.enable()
    before = io_snapshot()
    tick, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = trial.measure(args)
    result["worker_cpu_ns"] = time.process_time_ns() - cpu
    result["worker_wall_ns"] = time.perf_counter_ns() - tick
    after = io_snapshot()
    if args.profile:
        profiler.disable()
        _, peak = tracemalloc.get_traced_memory()
        allocations = tracemalloc.take_snapshot().statistics("lineno")[:10]
        tracemalloc.stop()
        result["profile"] = {
            "top_cpu": profile_rows(profiler), "python_peak_bytes": peak,
            "codec_counters": dict(codec.counters),
            "live_at_end": [
                {"file": Path(a.traceback[0].filename).name, "line": a.traceback[0].lineno,
                 "bytes": a.size, "blocks": a.count}
                for a in allocations
            ],
        }
    result.update({
        "codec_version": codec.version(),
        "worker_io_delta": {k: after[k] - before[k] for k in before.keys() & after.keys()},
        "empty_clock_control": noise.report()["empty"],
        "worker_ru_maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    })
    return result


def read_value(path):
    try:
        return path.read_text().strip()
    except OSError:
        return None


def group_root():
    # The visible cgroup2 mount can itself be the delegated namespace root.
    mount = Path("/sys/fs/cgroup")
    lines = (read_value(Path("/proc/self/cgroup")) or "").splitlines()
    relative = next((s[3:].lstrip("/") for s in lines if s.startswith("0::")), "")
    candidate = mount / relative
    if ".." not in candidate.parts and (candidate / "memory.current").is_file():
        return candidate
    return mount


GROUP = group_root()


def resources(child_pid):
    sample = {}
    memory = read_value(GROUP / "memory.current")
    if memory and memory.isdecimal():
        sample["cgroup_current_bytes"] = int(memory)
    for role, pid in (("parent", os.getpid()), ("worker", child_pid)):
        data = read_value(Path(f"/proc/{pid}/smaps_rollup"))
        for line in (data or "").splitlines():
            if line.startswith(("Rss:", "Pss:")):
                sample[role + "_" + line[:3].lower() + "_kib"] = int(line.split()[1])
    for key in ("rss_kib", "pss_kib"):
        if "worker_" + key in sample and "parent_" + key in sample:
            sample["tree_" + key] = sample["parent_" + key] + sample["worker_" + key]
    return sample


def constrain(kind, ceiling):
    low, high = resource.getrlimit(kind)
    limit = min(v for v in (low, high, ceiling) if v != resource.RLIM_INFINITY)
    resource.setrlimit(kind, (limit, limit))
    return limit


def memory_limit():
    limits = [2 * 1024 * MIB]
    # Admit two processes with 20% headroom in a constrained cgroup. The RSS
    # sampler below observes combined usage without adding unrelated processes.
    maximum = read_value(GROUP / "memory.max")
    current = read_value(GROUP / "memory.current")
    if maximum and maximum.isdecimal() and current and current.isdecimal():
        limits.append((int(maximum) - int(current)) * 2 // 5)
    available = read_value(Path("/proc/meminfo"))
    for line in (available or "").splitlines():
        if line.startswith("MemAvailable:"):
            limits.append(int(line.split()[1]) * 1024 * 2 // 5)
    return min(limits)


def launch(args, mode, deadline):
    require(time.monotonic() < deadline, "series timeout")
    command = [sys.executable, "-B", str(HERE), *sys.argv[1:], "--worker", mode]
    if args.library:
        command.extend(["--library-sha", args.library_sha])
    peaks = {}
    count = 0
    start, cpu = time.monotonic(), time.process_time_ns()
    stop = min(deadline, start + args.worker_seconds)
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        try:
            while True:
                left = stop - time.monotonic()
                require(left > 0, "worker timeout")
                try:
                    output, _ = proc.communicate(timeout=min(SAMPLE_SECONDS, left))
                except subprocess.TimeoutExpired:
                    sample = resources(proc.pid)
                    count += 1
                    for k, v in sample.items():
                        peaks[k] = max(peaks.get(k, 0), v)
                    require(peaks.get("tree_rss_kib", 0) <= 5 * 1024 * 1024, "RSS limit")
                    continue
                break
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
        require(proc.returncode == 0, f"{mode} worker exit {proc.returncode}")
    require(len(output) <= MAX_CHILD_OUTPUT, "worker result limit")
    return {
        **json.loads(output), "exit": proc.returncode, "sampled_peaks": peaks,
        "samples": count, "parent_elapsed_s": time.monotonic() - start,
        "parent_monitor_cpu_ns": time.process_time_ns() - cpu,
    }


def summarize(rows, candidates):
    report = {}
    for mode in candidates:
        subset = [r for r in rows if r["candidate"] == mode]
        groups = {
            label: [r for r in subset if ("AA" if r["group"] == "AA" else r["arm"]) == label]
            for label in ("AA", "A", "B")
        }
        summaries = {}
        for label, series in groups.items():
            summaries[label] = {
                name: {
                    clock: stats([r["times"][name][clock] for r in series])
                    for clock in ("wall_ns", "cpu_ns")
                }
                for name in series[0]["times"]
            }
        candidate = groups["B"][0]["counts"]
        require(candidate["stock_bytes"] == groups["A"][0]["counts"]["stored_bytes"],
                "stock comparison")
        # Give each paired group equal weight, control for changing machine load.
        paired = {}
        for name in ("encode", "decode_verified", "read_one", "read_three"):
            ratios = []
            for block in sorted(set(r["block"] for r in subset if r["group"] != "AA")):
                sums = {
                    arm: sum(r["times"][name]["wall_ns"] for r in groups[arm] if r["block"] == block)
                    for arm in ("A", "B")
                }
                ratios.append(sums["B"] / sums["A"])
            paired[name] = stats(ratios)
        report[mode] = {
            "timings": summaries, "paired_wall_b_over_a": paired,
            "body_saving_fraction": 1 - candidate["stored_bytes"] / candidate["stock_bytes"],
            "fallback_record_fraction": candidate["fallback_records"] / candidate["records"],
            "fallback_weighted_by_stock": candidate["fallback_stock_bytes"] / candidate["stock_bytes"],
        }
    return report


def series(args, limits):
    deadline = time.monotonic() + args.seconds
    plan = list(schedule(args.candidate, args.repeats, args.profile))
    if args.source:
        origin = launch(args, "preflight", deadline)
        require(len(plan) * origin["raw_bytes"] <= MAX_SERIES_BYTES, "series work limit")
    else:
        origin = {"kind": "synthetic-v1", "partition": args.partition, "mib": args.mib}
        require(len(plan) * args.mib * MIB <= MAX_SERIES_BYTES, "series work limit")
    observations = []
    input_sha = None
    outputs = {}
    total = 0
    for item in plan:
        result = launch(args, item["mode"], deadline)
        if input_sha is None:
            input_sha = result["input_sha256"]
            require(len(plan) * result["counts"]["raw_bytes"] <= MAX_SERIES_BYTES, "series work limit")
        require(result["input_sha256"] == input_sha, "input changed across arms")
        expected = outputs.setdefault(item["mode"], result["stored_sha256"])
        require(expected == result["stored_sha256"], "nondeterministic output")
        total += result["counts"]["raw_bytes"]
        observations.append({**item, **result})
    same_uc4 = None
    if "wide" in outputs and "legacy" in outputs:
        same_uc4 = outputs["wide"] == outputs["legacy"]
        require(same_uc4, "UC4 selected envelopes differ across builds")
    return {
        "selected_uc4_equal": same_uc4,
        "schema": "u2.codec.profile.1" if args.profile else "u2.codec.bench.1",
        "scope": "verified in-memory codec calls only", "input": origin,
        "limits": limits, "aggregate_raw_work_bytes": total,
        "host": {
            "kernel": platform.release(), "machine": platform.machine(),
            "python": sys.version, "zlib_build": zlib.ZLIB_VERSION,
            "zlib_loaded": zlib.ZLIB_RUNTIME_VERSION, "sqlite": sqlite3.sqlite_version,
            "library_sha256": args.library_sha, "compiler_label": args.compiler,
            "source_sha256": {p.name: file_digest(p) for p in (
                HERE, HERE.with_name("corpus.py"), ROOT / "codec.py", corpus.U / "variants.py",
            )},
            "cpu_model": next((l.split(":", 1)[1].strip()
                               for l in (read_value(Path("/proc/cpuinfo")) or "").splitlines()
                               if l.startswith("model name")), None),
            "cgroup": {k: read_value(GROUP / k) for k in ("cpu.max", "memory.max")},
            "sampler_period_s": SAMPLE_SECONDS, "cache_controlled": False,
        },
        "summary": None if args.profile else summarize(observations, args.candidate),
        "observations": observations,
    }


def parse():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    pick = cli.add_mutually_exclusive_group(required=True)
    pick.add_argument("--source", type=Path)
    pick.add_argument("--mib", type=int)
    cli.add_argument("--receipt")
    cli.add_argument("--weeks", type=int, choices=(52, 61))
    cli.add_argument("--partition", choices=("heldout", "train"))
    cli.add_argument("--candidate", nargs="+", choices=CANDIDATES, default=list(CANDIDATES))
    cli.add_argument("--repeats", type=int, default=1)
    cli.add_argument("--profile", action="store_true")
    cli.add_argument("--library", type=Path)
    cli.add_argument("--compiler", help="operator-recorded compiler version of the native library")
    cli.add_argument("--seconds", type=int, default=900)
    cli.add_argument("--worker-seconds", type=int, default=180)
    cli.add_argument("--worker", choices=("preflight", "stock", *CANDIDATES), help=argparse.SUPPRESS)
    cli.add_argument("--library-sha", help=argparse.SUPPRESS)
    args = cli.parse_args()
    require(not any(k in os.environ for k in ("U_NATIVE", "U_ENCODER")), "unset U switches")
    require(len(args.candidate) == len(set(args.candidate)), "duplicate mode")
    require(0 < args.repeats <= 5 and (not args.profile or args.repeats == 1), "repeat limit")
    require(0 < args.seconds <= MAX_WALL and 0 < args.worker_seconds <= MAX_WORKER, "time limit")
    if args.source:
        require(args.receipt and args.weeks and args.partition is None, "supply receipt and weeks")
    else:
        require(args.weeks is None and args.receipt is None and args.partition, "supply partition")
        require(1 <= args.mib <= 1024, "workload limit")
    if args.library:
        require(args.library.is_absolute() and args.library.is_file(), "absolute trusted library only")
        require(args.library.stat().st_size <= 64 * MIB, "library limit")
        require(args.compiler and len(args.compiler) <= 200, "compiler label required")
        if not args.worker:
            args.library_sha = file_digest(args.library)
    else:
        require(not args.compiler and not args.library_sha, "unexpected library details")
    return args


def main():
    args = parse()
    require(sys.platform.startswith("linux"), "Linux resource controls required")
    available = memory_limit()
    require(available >= 256 * MIB, "insufficient memory headroom")
    limits = {
        "process_address_bytes": constrain(resource.RLIMIT_AS, available),
        "file_bytes": constrain(resource.RLIMIT_FSIZE, MAX_OUTPUT),
        "cpu_s": constrain(resource.RLIMIT_CPU, args.worker_seconds if args.worker else args.seconds),
        "series_wall_s": args.seconds, "worker_wall_s": args.worker_seconds,
        "series_raw_bytes": MAX_SERIES_BYTES, "worker_raw_bytes": MAX_RAW,
        "body_bytes": MAX_BODY, "count": MAX_COUNT, "codec_staging_bytes": 0,
    }
    require(limits["process_address_bytes"] >= 256 * MIB, "insufficient memory headroom")
    if args.worker:
        data = {**run_worker(args, args.worker), "worker_limits": limits}
    else:
        data = series(args, limits)
    payload = json.dumps(data, sort_keys=True, allow_nan=False)
    require(len(payload) + 1 <= (MAX_CHILD_OUTPUT if args.worker else MAX_OUTPUT), "JSON limit")
    print(payload)


if __name__ == "__main__":
    main()
