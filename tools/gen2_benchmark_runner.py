"""Bounded host calibration for Gen II comparisons, not a normalization model.

No hostname, device serial, machine ID, IP or arbitrary environment values
are collected. Probes run outside timed simulation intervals, do not access
career files and use only a temporary SQLite database for the I/O anchor.
A/B legs in one process/job share the allocation; different jobs never
become an engine speedup claim merely because their CPU names match.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
import random
import shutil
import sqlite3
import statistics
import tempfile
import time
import zlib

SCHEMA = "gen2.runner_probe.v1"
REPEATS = 3
# Heuristics for marking suspect timing evidence, not acceptance thresholds.
CPU_DRIFT = 0.10
SQLITE_DRIFT = 0.25


def _read(path):
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None


def _cpu_models():
    text = _read("/proc/cpuinfo") or ""
    names = {line.split(":", 1)[1].strip() for line in text.splitlines()
             if ":" in line and line.split(":", 1)[0].strip() in {"model name", "Hardware"}}
    return sorted(names) or ([platform.processor()] if platform.processor() else [])


def _cgroup_dirs():
    # cgroup v2 on hosted Linux. Include explicit ancestor limits. Unknown
    # layouts (including v1) remain unknown rather than inventing a quota.
    root = Path("/sys/fs/cgroup").resolve()
    entry = next((line[3:] for line in (_read("/proc/self/cgroup") or "").splitlines()
                  if line.startswith("0::")), None)
    if entry is None:
        return ()
    leaf = (root / entry.lstrip("/")).resolve()
    if not leaf.is_relative_to(root) or not leaf.is_dir():
        # A mount namespace may expose only the current cgroup as its root.
        leaf = root
    return (leaf, *(p for p in leaf.parents if p.is_relative_to(root))) if root.is_dir() else ()


def _limits(dirs):
    quotas, memories = [], []
    for path in dirs:
        raw = (_read(path / "cpu.max") or "").split()
        if len(raw) == 2 and raw[0].isdigit() and raw[1].isdigit() and int(raw[1]) > 0:
            quotas.append(int(raw[0]) / int(raw[1]))
        value = _read(path / "memory.max")
        if value is not None and value.isdigit():
            memories.append(int(value))
    return (min(quotas) if quotas else None, min(memories) if memories else None)


def _memory_total():
    for line in (_read("/proc/meminfo") or "").splitlines():
        if line.startswith("MemTotal:"):
            value = line.split()[1]
            return int(value) * 1024 if value.isdigit() else None
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return None


def _cpu_stat(dirs):
    if not dirs:
        return None
    raw = _read(dirs[0] / "cpu.stat")
    if raw is None:
        return None
    allowed = {"usage_usec", "user_usec", "system_usec", "nr_periods",
               "nr_throttled", "throttled_usec"}
    values = {}
    for line in raw.splitlines():
        pair = line.split()
        if len(pair) == 2 and pair[0] in allowed and pair[1].isdigit():
            values[pair[0]] = int(pair[1])
    return values or None


def _numeric_env(name):
    value = os.environ.get(name, "")
    return int(value) if value.isascii() and value.isdigit() else None


def _hardware(dirs):
    quota, memory_limit = _limits(dirs)
    try:
        affinity = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        affinity = None
    return dict(cpu_models=_cpu_models(), logical_cpus=os.cpu_count(), affinity_cpus=affinity,
                cpu_quota_cores=quota, physical_memory_bytes=_memory_total(),
                cgroup_memory_limit_bytes=memory_limit, architecture=platform.machine(),
                system=platform.system(), kernel_release=platform.release(),
                python=platform.python_version(), zlib=zlib.ZLIB_RUNTIME_VERSION,
                sqlite=sqlite3.sqlite_version, runner_os=os.environ.get("RUNNER_OS"),
                runner_arch=os.environ.get("RUNNER_ARCH"), image_os=os.environ.get("ImageOS"),
                image_version=os.environ.get("ImageVersion"),
                github_run_id=_numeric_env("GITHUB_RUN_ID"),
                github_run_attempt=_numeric_env("GITHUB_RUN_ATTEMPT"))


def _python_kernel():
    # Fixed independent arithmetic, not random scheduling or match simulation.
    x = 0xC0FFEE
    for i in range(1_500_000):
        x = ((x * 1664525 + 1013904223) ^ i) & 0xFFFFFFFF
    return x


def _codec_kernel(payload):
    checksum = None
    for _ in range(3):
        packed = zlib.compress(payload, 6)
        raw = zlib.decompress(packed)
        if raw != payload:
            raise RuntimeError("Calibration compression round trip differs")
        checksum = (len(packed), hashlib.sha256(raw).hexdigest())
    return checksum


def _sqlite_kernel(directory, payload):
    from contextlib import closing

    with tempfile.TemporaryDirectory(prefix="gen2-runner-probe-", dir=directory) as tmp:
        with closing(sqlite3.connect(Path(tmp) / "probe.sqlite", isolation_level=None)) as db:
            if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                raise RuntimeError("SQLite calibration WAL unavailable")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE probe (seq INTEGER PRIMARY KEY, body BLOB)")
            for i in range(64):
                db.execute("BEGIN IMMEDIATE")
                db.execute("INSERT INTO probe VALUES (?,?)", (i, payload))
                db.execute("COMMIT")
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
            return db.execute("SELECT COUNT(*), SUM(length(body)) FROM probe").fetchone()


def _anchor(fn):
    samples, witness = [], None
    for _ in range(REPEATS):
        wall, cpu = time.perf_counter(), time.process_time()
        token = fn()
        samples.append(dict(wall_s=time.perf_counter() - wall, cpu_s=time.process_time() - cpu))
        if witness is not None and witness != token:
            raise RuntimeError("Calibration workload is not repeatable")
        witness = token
    return dict(samples=samples,
                median_wall_s=statistics.median(s["wall_s"] for s in samples),
                median_cpu_s=statistics.median(s["cpu_s"] for s in samples))


def probe(directory=None):
    """Gather allowlisted metadata and three repeatable independent anchors."""
    directory = Path(directory or tempfile.gettempdir())
    dirs = _cgroup_dirs()
    # Deterministic synthetic mixed entropy: no private data, no engine files.
    rng = random.Random(1601)
    payload = (b'{"player":"probe","value":[1,2,3]}\n' * 32768 + rng.randbytes(1024 * 1024)) * 2
    disk = shutil.disk_usage(directory)
    report = dict(schema=SCHEMA, hardware=_hardware(dirs),
                  disk_total_bytes=disk.total, disk_free_bytes=disk.free,
                  cgroup_cpu_before=_cpu_stat(dirs), anchors={})
    tasks = {"python": _python_kernel, "zlib": lambda: _codec_kernel(payload),
             "sqlite": lambda: _sqlite_kernel(directory, payload[:32768])}
    for name, fn in tasks.items():
        try:
            report["anchors"][name] = _anchor(fn)
        except (OSError, sqlite3.Error, RuntimeError) as exc:
            # A missing probe is reported as uncertain rather than disguising
            # otherwise valid sporting parity or throwing away a long run.
            report["anchors"][name] = {"error_type": type(exc).__name__}
    report["cgroup_cpu_after"] = _cpu_stat(dirs)
    return report


def safe_probe(directory=None):
    try:
        return probe(directory)
    except Exception as exc:
        return {"schema":SCHEMA, "error_type":type(exc).__name__}


def _spread(values):
    if not values or any(not isinstance(v, (int, float)) or v <= 0 for v in values):
        return None
    return (max(values) / min(values) - 1) * 100


def _counter_delta(before, after):
    start, stop = before.get("cgroup_cpu_after"), after.get("cgroup_cpu_before")
    if not start or not stop:
        return None
    common = start.keys() & stop.keys()
    return {key: stop[key] - start[key] for key in sorted(common)
            if stop[key] >= start[key]}


def assess_runner(legs):
    """Summarize within-job probe spread. Never scale measured engine times."""
    probes = [leg.get(key, {}) for leg in legs for key in ("runner_before", "runner_after")]
    hardware = [p.get("hardware") for p in probes]
    flags = []
    if not hardware or not all(hardware):
        flags.append("missing_hardware")
        consistent = None
    else:
        consistent = all(h == hardware[0] for h in hardware)
        if not consistent:
            flags.append("hardware_metadata_changed")
    spread = {}
    for name in ("python", "zlib", "sqlite"):
        times = {}
        for key in ("median_wall_s", "median_cpu_s"):
            values = [p.get("anchors", {}).get(name, {}).get(key) for p in probes]
            times[key] = _spread(values)
        spread[name] = times
        limit = (SQLITE_DRIFT if name == "sqlite" else CPU_DRIFT) * 100
        if times["median_wall_s"] is None or times["median_cpu_s"] is None:
            flags.append(f"{name}_probe_missing")
        elif times["median_wall_s"] > limit or times["median_cpu_s"] > limit:
            flags.append(f"{name}_probe_drift")
    return dict(hardware_metadata_consistent=consistent, probe_spread_pct=spread,
                flags=flags, cgroup_cpu_deltas=[
                    _counter_delta(leg.get("runner_before", {}), leg.get("runner_after", {}))
                    for leg in legs
                ],
                interpretation="same-job calibration only; no automatic normalization; "
                               "single A/B is not a variance estimate")
