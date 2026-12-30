"""Conservative upper bounds for disposable cold-history readers."""

import logging
import multiprocessing
import os
from contextlib import suppress
from pathlib import Path
import sys
import threading
import weakref


def _integer(path):
    try:
        return int(Path(path).read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None


def _quota():
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text(encoding="ascii").split()
        if quota != "max":
            return int(quota), int(period)
    except (ValueError, OSError):
        pass
    return (_integer("/sys/fs/cgroup/cpu/cpu.cfs_quota_us"),
            _integer("/sys/fs/cgroup/cpu/cpu.cfs_period_us"))


def _cpu_budget():
    count = os.cpu_count() or 1
    try:
        count = min(count, len(os.sched_getaffinity(0)))
    except (AttributeError, OSError):
        pass
    quota, period = _quota()
    if quota and quota > 0 and period and period > 0:
        count = min(count, max(1, quota // period))
    return max(1, count)


def _windows_free():
    import ctypes

    # MEMORYSTATUSEX has two DWORDs followed by seven 64-bit quantities.
    buf = (ctypes.c_uint64 * 8)()
    buf[0] = ctypes.sizeof(buf)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)):
        return buf[2]
    return None


def _windows_resident():
    import ctypes

    # PROCESS_MEMORY_COUNTERS on 64-bit Windows: two DWORDs, then eight SIZE_T.
    # The third 64-bit word is the current WorkingSetSize.
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        return None
    buf = (ctypes.c_uint64 * 9)()
    buf[0] = ctypes.sizeof(buf)
    query = ctypes.WinDLL("kernel32").K32GetProcessMemoryInfo
    query.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32)
    query.restype = ctypes.c_int
    current_process = ctypes.c_void_p(-1)
    return buf[2] if query(current_process, ctypes.byref(buf), ctypes.sizeof(buf)) else None


def resident_mib():
    """Memory this process holds now, or None where it is not cheaply known."""
    try:
        if sys.platform == "win32":
            memory = _windows_resident()
        else:
            pages = int(Path("/proc/self/statm").read_text(encoding="ascii").split()[1])
            memory = pages * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError, AttributeError):
        return None
    return memory // 1024**2 if memory else None


def _available():
    if sys.platform == "win32":
        return _windows_free()
    try:
        info = Path("/proc/meminfo").read_text(encoding="ascii")
        memory = next(int(s.split()[1]) * 1024 for s in info.splitlines()
                      if s.startswith("MemAvailable:"))
    except (OSError, StopIteration, IndexError, ValueError):
        return None
    limit = _integer("/sys/fs/cgroup/memory.max")
    used = _integer("/sys/fs/cgroup/memory.current")
    if limit is None:
        limit = _integer("/sys/fs/cgroup/memory/memory.limit_in_bytes")
        used = _integer("/sys/fs/cgroup/memory/memory.usage_in_bytes")
    return min(memory, max(0, limit - used)) if limit and used is not None else memory


# Readers that neither start nor finish an event for this long will not answer.
# One event takes seconds, the start of a process with its imports a few more.
STALL_SECONDS = 120

_KNOWN = weakref.WeakKeyDictionary()  # process -> MiB
_stalled = False


def register_helper(process, mib):
    """A child that never holds more than ``mib``, so others may run beside it."""
    _KNOWN[process] = mib


_ALONE = weakref.WeakSet()  # of head_check.py


def runs_alone(process):
    """A child with readers of its own. While it runs, no further helper starts."""
    _ALONE.add(process)


def other_helpers():
    """Running children whose memory nobody has counted."""
    return [child for child in multiprocessing.active_children() if child not in _KNOWN]


def held_mib():
    """Resident memory of this process and the known helpers, None if unknown."""
    held = resident_mib()
    return None if held is None else held + sum(_KNOWN.get(child, 0) for child in multiprocessing.active_children())


def end_process(child, *, patience=5):
    """End one read-only helper. A stuck one must never block the simulation or its shutdown."""
    for end in (child.terminate, child.kill):
        with suppress(OSError):  # Windows refuses to end a process that is already ending
            end()
        child.join(patience)
        if not child.is_alive():
            return True
    logging.getLogger(__name__).warning("Gen II helper process %s did not end", child.pid)
    return False


def end_readers(pool):
    """Kill every process of a pool that only reads, so that its shutdown never waits for a stuck one.

    The pool collects the ended processes itself. One may end in the middle of
    an answer. The thread of the pool that reads it sees that only once nobody
    can write the rest, so this process must not hold the other end either.
    Call it only right before the shutdown of the pool. A process forked while
    the pool lives would hold that end as well, so never fork beside readers.
    """
    writer = getattr(getattr(pool, "_result_queue", None), "_writer", None)
    for child in tuple((getattr(pool, "_processes", None) or {}).values()):
        with suppress(OSError):  # it has already ended
            child.kill()
    if writer is not None:
        with suppress(OSError):  # closed before
            writer.close()


def end_with_parent():
    """In a helper: a killed parent leaves no process behind that still uses a CPU and memory."""
    def wait_for_parent():
        multiprocessing.parent_process().join()
        os._exit(1)  # nobody reads the result of this process any more

    threading.Thread(target=wait_for_parent, daemon=True).start()


def helpers_stalled():
    """Use no more helpers until this program starts again.

    What holds a helper on this computer would hold the next one as well, and
    every read would first wait for ``STALL_SECONDS``.
    """
    global _stalled
    _stalled = True


def reader_limit(*, worker_mib=1280, reserve_mib=512):
    """Only reduce the earlier four-worker ceiling. Unknown memory stays serial.

    By default leave 512 MiB for the parent and budget 1.25 GiB per spawned process.
    This is admission control, not a hard memory guarantee for arbitrary worlds.
    """
    if (_stalled or multiprocessing.current_process().daemon
            or _ALONE and any(child in _ALONE for child in multiprocessing.active_children())):
        return 1
    try:
        requested = int(os.environ.get("SQUASH_GEN2_MAX_READERS", "4"))
    except ValueError:
        return 1
    memory = _available()
    if memory is None:
        return 1
    by_memory = (memory // (1024 * 1024) - reserve_mib) // worker_mib
    return max(1, min(4, requested, _cpu_budget(), by_memory))
