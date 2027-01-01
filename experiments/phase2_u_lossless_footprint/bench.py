"""Serial paired fixture benchmark. Timers exclude preflight, process startup and oracle."""

import json
import os
import platform
import resource
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
import zlib
from collections import defaultdict
from contextlib import closing
from pathlib import Path

import account
import capsule as c
import oracle


def measure(action):
    start = time.perf_counter_ns()
    cpu = time.process_time_ns()
    output = action()
    return output, {
        "wall_ms": (time.perf_counter_ns() - start) / 1e6,
        "cpu_ms": (time.process_time_ns() - cpu) / 1e6,
    }


def read_stock(db, key):
    # Preflight already bounded these exact immutable, generated inputs.
    raw = account.stock._authenticated_bytes(key, c.body(db, "l5_blobs", key))
    raw.decode("utf8")
    return raw


def select_slots(db):
    return [
        k
        for k in c.keys(db, "l5_blobs")
        if read_stock(db, k).startswith(b'{"accepted":[')
    ]


def run(source, work, mode, digest):
    c.check(c.checksum(source) == digest, "changed input")
    archive, restored = work / "lab.ulab", work / "restored.sqlite"
    with closing(c.connect(source)) as db:
        slots = select_slots(db)
    c.check(len(slots) >= 3, "use W52/W61")
    result, encode = measure(lambda: c.pack(source, archive, mode, verified=digest))
    stock = mode == "stock"
    with closing(c.connect(source if stock else archive)) as db:
        if not stock:
            c.check(c.info(db) == mode, "mode")

        def read(k):
            return read_stock(db, k) if stock else c.read(db, k, mode)

        def batch(seq):
            return sum(len(read(k)) for k in seq)

        keys = c.keys(db, "l5_blobs" if stock else "u_bodies")
        one_size, one = measure(lambda: batch(slots[:1]))
        batch_size, many = measure(lambda: batch(slots[:3]))
        size, decode = measure(lambda: batch(keys))
    rebuilt, restore = measure(lambda: c.unpack(archive, restored, result["sha256"]))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    exact = oracle.compare(source, restored)
    c.check(size == exact["canonical_bytes"] and exact["repacked"] == 0, "roundtrip")
    return {
        "mode": mode,
        "times": {
            "encode": encode,
            "read_one": one,
            "read_three": many,
            "decode": decode,
            "reconstruct": restore,
        },
        "canonical_bytes": size,
        "one_bytes": one_size,
        "batch_bytes": batch_size,
        "closed_bytes": source.stat().st_size if stock else result["bytes"],
        "capsule_bytes": result["bytes"],
        "restored_bytes": rebuilt["bytes"],
        "wal_closed_bytes": 0,
        "rss_peak_kib": peak,
        "transformed": result["transformed"],
    }


def resources(pid, work):
    # The worker is single-process. The parent only coordinates and samples.
    try:
        lines = Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines()
        mem = {
            l.split(":")[0].lower() + "_kib": int(l.split()[1])
            for l in lines
            if l.startswith(("Rss:", "Pss:"))
        }
        files = [p for p in work.rglob("*") if p.is_file()]
        return dict(
            **mem,
            cgroup_bytes=int(Path("/sys/fs/cgroup/memory.current").read_text()),
            work_bytes=sum(p.stat().st_size for p in files),
            wal_bytes=sum(p.stat().st_size for p in files if p.name.endswith("-wal")),
            journal_bytes=sum(
                p.stat().st_size for p in files if p.name.endswith("-journal")
            ),
        )
    except (OSError, ValueError):
        return {}


def worker(source, mode, digest):
    with tempfile.TemporaryDirectory() as tmp:
        peak = defaultdict(int)
        args = [sys.executable, __file__, "worker", str(source), tmp, mode, digest]
        with subprocess.Popen(args, stdout=subprocess.PIPE, text=True) as child:
            while child.poll() is None:
                for key, value in resources(child.pid, Path(tmp)).items():
                    peak[key] = max(peak[key], value)
                time.sleep(0.05)
            out = child.stdout.read()
            if child.returncode:
                raise RuntimeError(f"worker exit {child.returncode}")
            return dict(**json.loads(out), sampled_peaks=peak, exit=child.returncode)


def stats(values):
    return {
        "n": len(values),
        "median": statistics.median(values),
        "sd": statistics.stdev(values),
        "low": min(values),
        "high": max(values),
    }


def series(source, modes):
    digest = c.validate(source)
    rows = []
    for mode in modes:
        c.check(mode in ("columns", "token", "wide", "hybrid"), "unexpected candidate")
        for group in ("AA", "ABBA", "BAAB"):
            for arm in group:
                record = worker(source, mode if arm == "B" else "stock", digest)
                rows.append(dict(candidate=mode, group=group, arm=arm, **record))
                print(mode, group, arm, len(rows), file=sys.stderr, flush=True)
    summary = {}
    for mode in modes:
        for label in ("AA", "A", "B"):
            subset = [
                r
                for r in rows
                if r["candidate"] == mode
                and ("AA" if r["group"] == "AA" else r["arm"]) == label
            ]
            summary[mode + "_" + label] = {
                name: stats([r["times"][name]["wall_ms"] for r in subset])
                for name in subset[0]["times"]
            }
    return {
        "schema": "u.bench.v1",
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "kernel": platform.release(),
        "native": bool(os.getenv("U_NATIVE")),
        "encoder": bool(os.getenv("U_ENCODER")),
        "cpu": next(
            line.split(":")[1].strip()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name")
        ),
        "cgroup": {
            k: Path("/sys/fs/cgroup", k).read_text().strip()
            for k in ("cpu.max", "memory.max")
        },
        "sha256": digest,
        "summary": summary,
        "observations": rows,
    }


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        print(json.dumps(run(Path(sys.argv[2]), Path(sys.argv[3]), *sys.argv[4:])))
    else:
        print(
            json.dumps(
                series(Path(sys.argv[1]), sys.argv[2:] or ["columns", "token"]),
                indent=2,
            )
        )
