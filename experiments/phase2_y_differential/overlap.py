"""Read existing Windows process handles. No waiting, polling IPC or changing priority."""

import ctypes
import sys


def snapshot(workers):
    """CPU in 100 ns units. None means unavailable, an empty map means no helpers."""
    if sys.platform != "win32":
        return None
    get_times = ctypes.windll.kernel32.GetProcessTimes
    values = {}
    for child in getattr(workers, "children", ()):
        try:
            process = child.process
            times = [ctypes.c_uint64() for _ in range(4)]
            if not get_times(
                ctypes.c_void_p(process.sentinel), *(ctypes.byref(t) for t in times)
            ):
                return None
            # Include creation time to disambiguate PID reuse.
            values[(process.pid, times[0].value)] = times[2].value + times[3].value
        except (OSError, ValueError):
            return None
    return values


def delta(before, after):
    """Only matched lifetimes. Do not impute CPU when a helper came or went."""
    if before is None or after is None or before.keys() != after.keys():
        return None
    if any(n < before[key] for key, n in after.items()):
        return None
    return (sum(after.values()) - sum(before.values())) / 10_000_000


def host_cpu():
    if sys.platform != "win32":
        return None
    idle, kernel, user = (ctypes.c_uint64() for _ in range(3))
    if ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
    ):
        return (kernel.value + user.value - idle.value) / 10_000_000
    return None
