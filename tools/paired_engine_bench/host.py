"""Host description, memory/disk/IO counters and short calibration probes.

No host name, user name, serial number, path or arbitrary environment value is
collected. Probe times flag drift between legs. They never scale engine times.
"""

from __future__ import annotations

import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import ssl
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
MIB = 1024 * 1024


def _process_measurement():
    # Load this checkout's helper by path: engine trees carry their own copy.
    spec = importlib.util.spec_from_file_location(
        "_bench_process_measurement", ROOT / "scripts" / "process_measurement.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_measure = _process_measurement()


def memory_mib() -> dict:
    values = _measure.memory_kib()
    return {"rss_mib": round(values.get("VmRSS", 0) / 1024, 1) or None,
            "peak_rss_mib": round(values["VmHWM"] / 1024, 1)}


def available_memory_mib():
    """Physical memory the OS can hand out now, or None when it is unknown."""
    if sys.platform == "win32":
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in
                ("total", "available", "page_total", "page_available", "virtual", "virtual_available", "extended")]
        status = Status()
        status.length = ctypes.sizeof(Status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return status.available / MIB
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return None


def busy_cpu_s():
    """CPU seconds every program of this host has used since boot, or None."""
    if sys.platform == "win32":
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        return (kernel.value + user.value - idle.value) / 1e7  # kernel time includes idle time
    try:
        values = [int(v) for v in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
        return (sum(values) - values[3] - values[4]) / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError):
        return None


def io_counters() -> dict | None:
    """Bytes this process asked the OS to read and write so far."""
    if sys.platform == "win32":
        class Counters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_ulonglong) for name in
                        ("reads", "writes", "others", "read_bytes", "write_bytes", "other_bytes")]
        counters = Counters()
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.GetProcessIoCounters.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters)]
        if not kernel.GetProcessIoCounters(kernel.GetCurrentProcess(), ctypes.byref(counters)):
            return None
        return {"read_bytes": counters.read_bytes, "write_bytes": counters.write_bytes}
    try:
        rows = dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
        return {"read_bytes": int(rows["rchar"]), "write_bytes": int(rows["wchar"])}
    except (OSError, KeyError, ValueError):
        return None


def database_bytes(path: Path) -> dict:
    wal = path.with_name(path.name + "-wal")
    return {"db_bytes": path.stat().st_size, "wal_bytes": wal.stat().st_size if wal.exists() else 0}


def installed_packages() -> dict[str, str]:
    from importlib.metadata import distributions
    return {d.metadata["Name"].lower().replace("_", "-"): d.version for d in distributions()}


def describe(folder: Path) -> dict:
    available = available_memory_mib()
    return {**_measure.machine(), "available_memory_mib": round(available) if available else None,
            "free_disk_mib": shutil.disk_usage(folder).free // MIB,
            "sqlite": sqlite3.sqlite_version, "openssl": ssl.OPENSSL_VERSION,
            "python_implementation": sys.implementation.name}


STABLE_FIELDS = ("os", "machine", "cpu_model", "logical_cpus", "total_memory_mib", "python",
                 "sqlite", "openssl")


def _arithmetic(_folder):
    x = 0xC0FFEE
    for i in range(1_000_000):
        x = ((x * 1664525 + 1013904223) ^ i) & 0xFFFFFFFF
    return x


def _encoding(_folder):
    rows = [{"player": f"P-{i:05d}", "values": list(range(i % 40))} for i in range(4000)]
    out = b""
    for _ in range(5):
        out = hashlib.sha256(json.dumps(rows, sort_keys=True).encode() + out).digest()
    return out.hex()


def _sqlite(folder):
    from contextlib import closing
    with tempfile.TemporaryDirectory(prefix="bench-probe-", dir=folder) as temp:
        with closing(sqlite3.connect(Path(temp) / "probe.sqlite", isolation_level=None)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY, body BLOB)")
            for i in range(48):
                db.execute("INSERT INTO probe VALUES (?, ?)", (i, b"\x5a" * 65536))
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
            return db.execute("SELECT count(*) FROM probe").fetchone()[0]


PROBES = {"arithmetic": _arithmetic, "encoding": _encoding, "sqlite": _sqlite}


def probe(folder: Path, repeats: int = 3) -> dict:
    """Median wall seconds of fixed work, measured outside every engine timer."""
    result = {}
    for name, work in PROBES.items():
        samples = []
        for _ in range(repeats):
            started = time.perf_counter()
            work(folder)
            samples.append(time.perf_counter() - started)
        result[name] = round(statistics.median(samples), 5)
    return result


def clean_environment(extra: dict[str, str]) -> dict[str, str]:
    """Pass only what a process needs to start, so host settings cannot leak in."""
    keep = ("PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "TEMP", "TMP", "TMPDIR",
            "HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "NUMBER_OF_PROCESSORS", "LANG",
            "LD_LIBRARY_PATH", "VIRTUAL_ENV")
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    return env | extra
