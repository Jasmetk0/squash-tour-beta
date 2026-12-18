"""Best-effort Linux RSS/WAL sampling for owned generated performance trials."""

import os
import threading
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path


def tree_sample(pid, proc=Path("/proc"), *, detail=False):
    """Read process PPids: sandboxed Linux need not expose per-thread child files."""
    rss_by_pid, children = {}, {}
    with suppress(OSError):
        for process in proc.iterdir():
            if not process.name.isdecimal():
                continue
            with suppress(OSError):
                rows = (process / "status").read_text().splitlines()
                current = int(process.name)
                for row in rows:
                    if row.startswith("PPid:"):
                        children.setdefault(int(row.split()[1]), []).append(current)
                    elif row.startswith("VmRSS:"):
                        rss_by_pid[current] = int(row.split()[1])
    todo, seen = [pid], set()
    while todo:
        current = todo.pop()
        if current not in seen:
            seen.add(current)
            todo.extend(children.get(current, ()))
    if detail:
        return [{"pid": current, "rss_kib": rss_by_pid[current]} for current in sorted(seen)
                if current in rss_by_pid]
    observed = [rss_by_pid[current] for current in seen if current in rss_by_pid]
    return (sum(observed), len(observed)) if observed else None


@dataclass
class Peaks:
    samples: int = 0
    sampled_tree_peak_rss_kib: int | None = None
    sampled_peak_processes: int | None = None
    sampled_peak_sqlite_bytes: int = 0
    sampled_peak_wal_bytes: int = 0
    min_host_available_kib: int | None = None

    def sample(self, database, pid, proc=Path("/proc")):
        tree = tree_sample(pid, proc)
        if tree is not None:
            rss, observed = tree
            self.samples += 1
            self.sampled_tree_peak_rss_kib = max(self.sampled_tree_peak_rss_kib or 0, rss)
            self.sampled_peak_processes = max(self.sampled_peak_processes or 0, observed)
        with suppress(OSError):
            self.sampled_peak_sqlite_bytes = max(self.sampled_peak_sqlite_bytes, database.stat().st_size)
        with suppress(OSError):
            wal = database.with_name(f"{database.name}-wal")
            self.sampled_peak_wal_bytes = max(self.sampled_peak_wal_bytes, wal.stat().st_size)
        with suppress(OSError, StopIteration):
            free_line = next(s for s in (proc / "meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))
            free_kib = int(free_line.split()[1])
            self.min_host_available_kib = min(self.min_host_available_kib or free_kib, free_kib)


@contextmanager
def observe(database):
    """Report observed peaks, not exact instantaneous maxima or physical disk I/O."""
    peaks = Peaks()
    stop = threading.Event()
    pid = os.getpid()
    peaks.sample(database, pid)

    def poll():
        while not stop.wait(0.25):
            peaks.sample(database, pid)

    sampler = threading.Thread(target=poll, name="owned-auto-entry-observer", daemon=True)
    sampler.start()
    try:
        yield peaks
    finally:
        stop.set()
        sampler.join()
        peaks.sample(database, pid)
