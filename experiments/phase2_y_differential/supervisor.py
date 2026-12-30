"""Bounded subprocess diagnostics for one private, disposable experiment directory.

The directory budget is sampled logical size, not an OS quota. RSS is the largest
observed *concurrent* sum, counting shared pages per process. Resource accounting
on POSIX assumes serial legs whose workers remain in the original process group.
"""

from __future__ import annotations

import math
import os
import signal
import stat
import subprocess
import sys
import threading
import time
from contextlib import contextmanager, closing
from pathlib import Path
from time import perf_counter as clock

INTERVAL = 0.05
TAIL = 4096


class _ProcessGroup:
    options = {"start_new_session": True}
    backend = "linux-proc" if sys.platform == "linux" else "posix"

    def __init__(self):
        import resource

        self._usage = lambda: resource.getrusage(resource.RUSAGE_CHILDREN)
        self._before = self._usage()
        if self.backend == "linux-proc":
            from tools.measure_gen2_integration import tree

            self._tree = tree

    def attach(self, proc):
        self.pid = proc.pid

    def sample(self):
        if self.backend == "linux-proc":
            mib, count = self._tree(self.pid)
            return mib << 20, count
        return 0, 0

    def stop(self):
        try:
            os.killpg(self.pid, signal.SIGKILL)
            return True
        except ProcessLookupError:
            return False

    def totals(self):
        a, b = self._before, self._usage()
        result = {
            "tree_cpu_s": b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime,
            "io_basis": "unavailable",
        }
        if self.backend == "linux-proc":
            result.update(
                io_basis="waited children, Linux rusage block counts x 512",
                read_bytes=(b.ru_inblock - a.ru_inblock) * 512,
                write_bytes=(b.ru_oublock - a.ru_oublock) * 512,
            )
        return result

    def close(self):
        pass


if os.name == "nt":
    from .winjob import Job as _Tree
else:
    _Tree = _ProcessGroup


@contextmanager
def _cancellation():
    """Defer signals through launch and containment, restore caller's handlers."""
    event = threading.Event()
    previous = {}
    try:
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGINT, signal.SIGTERM):
                previous[sig] = signal.signal(sig, lambda *_: event.set())
        yield event
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def _bytes(directory):
    total = 0
    with os.scandir(directory) as entries:
        for entry in entries:
            try:
                info = entry.stat(follow_symlinks=False)
                if (
                    getattr(info, "st_file_attributes", 0)
                    & stat.FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    continue
                if stat.S_ISDIR(info.st_mode):
                    total += _bytes(entry.path)
                elif stat.S_ISREG(info.st_mode):
                    total += info.st_size
            except FileNotFoundError:
                # A concurrent SQLite transaction can remove its journal.
                continue
    return total


def _drain(stream, tail):
    with stream:
        while chunk := stream.read(16384):
            tail.extend(chunk)
            del tail[:-TAIL]


def _monitor(proc, tree, directory, budget, deadline, cancelled, metrics):
    while True:
        if cancelled.is_set():
            return "cancel"
        if clock() >= deadline:
            return "timeout"
        start, cpu = clock(), time.thread_time()
        rss, count = tree.sample()
        metrics["sample_count"] += 1
        metrics["tree_peak_rss_bytes"] = (
            max(metrics["tree_peak_rss_bytes"] or 0, rss) or None
        )
        metrics["processes_peak"] = max(metrics["processes_peak"] or 0, count) or None
        metrics["disk_peak_bytes"] = max(metrics["disk_peak_bytes"], _bytes(directory))
        metrics["sample_cpu_s"] += time.thread_time() - cpu
        metrics["sample_wall_s"] += clock() - start
        if metrics["disk_peak_bytes"] > budget:
            return "disk"
        try:
            proc.wait(timeout=max(0, min(INTERVAL, deadline - clock())))
        except subprocess.TimeoutExpired:
            continue
        return "exit" if clock() <= deadline else "timeout"


def _leg(argv, directory, env, budget, deadline, cancelled, metrics, tail, tree):
    proc = subprocess.Popen(
        argv,
        cwd=directory,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        **tree.options,
    )
    reader = threading.Thread(target=_drain, args=(proc.stdout, tail), daemon=True)
    try:
        reader.start()
        tree.attach(proc)
        try:
            reason = _monitor(
                proc, tree, directory, budget, deadline, cancelled, metrics
            )
        finally:
            killed = tree.stop()
    finally:
        # Also handles setup failures before Job assignment.
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=3)
        if reader.ident is not None:
            reader.join(timeout=3)
        else:
            proc.stdout.close()
    metrics.update(tree.totals())
    metrics["disk_peak_bytes"] = max(metrics["disk_peak_bytes"], _bytes(directory))
    if cancelled.is_set():
        reason = "cancel"
    elif metrics["disk_peak_bytes"] > budget:
        reason = "disk"
    elif reader.is_alive() or (reason == "exit" and killed):
        reason = "error"
        tail.extend(b"\nworker left descendants or log pipe open")
    return reason, proc.returncode


def run_process(
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: float,
    disk_limit: int,
) -> dict:
    """Run one leg. Only reason=exit AND exit_code=0 can permit artifact checks."""
    start = clock()
    tail = bytearray()
    reason, code = "error", None
    metrics = {
        "backend": _Tree.backend,
        "interval_s": INTERVAL,
        "sample_count": 0,
        "sample_wall_s": 0.0,
        "sample_cpu_s": 0.0,
        "tree_cpu_s": None,
        "tree_peak_rss_bytes": None,
        "tree_peak_commit_bytes": None,
        "processes_peak": None,
        "processes_total": None,
        "disk_peak_bytes": 0,
        "read_bytes": None,
        "write_bytes": None,
        "io_basis": "unavailable",
    }
    try:
        if not argv or not math.isfinite(timeout) or timeout <= 0 or disk_limit < 0:
            raise ValueError("invalid command or budget")
        metrics["disk_peak_bytes"] = _bytes(cwd)
        if metrics["disk_peak_bytes"] > disk_limit:
            reason = "disk"
        else:
            with _cancellation() as cancelled, closing(_Tree()) as tree:
                reason, code = _leg(
                    argv,
                    cwd,
                    env,
                    disk_limit,
                    start + timeout,
                    cancelled,
                    metrics,
                    tail,
                    tree,
                )
    except KeyboardInterrupt:
        reason = "cancel"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        reason = "error"
        tail.extend(f"\n{type(error).__name__}: {error}".encode("utf-8", "replace"))
    metrics["wall_s"] = clock() - start
    return {
        "exit_code": code,
        "reason": reason,
        "metrics": metrics,
        "excerpt": tail[-TAIL:].decode("utf-8", "replace"),
    }
