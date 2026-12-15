"""Linux process-start estimates, separate from the direct pytest timer."""

from __future__ import annotations

import os
import resource
import time
from pathlib import Path


def through_pytest():
    """Called immediately after telemetry returns, before any database analysis."""
    stop = time.clock_gettime(time.CLOCK_BOOTTIME)
    cpu = time.process_time()
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    # Field 22 follows PID and the parenthesized comm, which may contain spaces.
    fields = (
        Path("/proc/self/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()
    )
    tick_rate = os.sysconf("SC_CLK_TCK")
    started = int(fields[19]) / tick_rate
    return {
        "wall_s": round(stop - started, 6),
        "start_tick_s": 1 / tick_rate,
        "cpu_s": round(cpu, 6),
        "exited_child_cpu_s": round(children.ru_utime + children.ru_stime, 6),
    }
