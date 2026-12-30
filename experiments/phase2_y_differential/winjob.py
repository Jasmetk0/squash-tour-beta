"""Windows containment and accounting for one lab leg, including worker processes."""

from __future__ import annotations

import ctypes as ct
import time
from ctypes import wintypes as wt

from tools.desktop.process_tree import (
    EXTENDED_LIMITS,
    LIMIT_JOB_MEMORY,
    ProcessTree,
    _ExtendedLimits,
    _kernel32,
)

CREATE_SUSPENDED = 0x4
KILL_ON_JOB_CLOSE = 0x2000
ACCOUNTING_WITH_IO = 8
SNAP_THREADS = 0x4
THREAD_SUSPEND_RESUME = 0x2


class _Accounting(ct.Structure):
    _fields_ = [
        ("user", ct.c_int64),
        ("kernel", ct.c_int64),
        ("period", ct.c_int64 * 2),
        ("faults", wt.DWORD),
        ("total", wt.DWORD),
        ("active", wt.DWORD),
        ("terminated", wt.DWORD),
        ("io", ct.c_uint64 * 6),
    ]


class _ThreadEntry(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD),
        ("usage", wt.DWORD),
        ("tid", wt.DWORD),
        ("pid", wt.DWORD),
        ("base", wt.LONG),
        ("delta", wt.LONG),
        ("flags", wt.DWORD),
    ]


def _api():
    lib = _kernel32()
    for name, result, args in (
        ("CreateToolhelp32Snapshot", wt.HANDLE, (wt.DWORD, wt.DWORD)),
        ("Thread32First", wt.BOOL, (wt.HANDLE, ct.POINTER(_ThreadEntry))),
        ("Thread32Next", wt.BOOL, (wt.HANDLE, ct.POINTER(_ThreadEntry))),
        ("OpenThread", wt.HANDLE, (wt.DWORD, wt.BOOL, wt.DWORD)),
        ("ResumeThread", wt.DWORD, (wt.HANDLE,)),
        ("TerminateJobObject", wt.BOOL, (wt.HANDLE, wt.UINT)),
    ):
        f = getattr(lib, name)
        f.restype, f.argtypes = result, args
    return lib


def _resume(api, pid):
    """Popen closes its primary thread handle. Only resume an unambiguous owner."""
    snapshot = api.CreateToolhelp32Snapshot(SNAP_THREADS, 0)
    if snapshot == wt.HANDLE(-1).value:
        raise ct.WinError(ct.get_last_error())
    tids = []
    try:
        row = _ThreadEntry(size=ct.sizeof(_ThreadEntry))
        ok = api.Thread32First(snapshot, ct.byref(row))
        while ok:
            if row.pid == pid:
                tids.append(row.tid)
            ok = api.Thread32Next(snapshot, ct.byref(row))
    finally:
        api.CloseHandle(snapshot)
    if len(tids) != 1:
        raise OSError("ambiguous suspended process")
    thread = api.OpenThread(THREAD_SUSPEND_RESUME, False, tids[0])
    if not thread:
        raise ct.WinError(ct.get_last_error())
    try:
        if api.ResumeThread(thread) != 1:
            raise OSError("cannot resume worker")
    finally:
        api.CloseHandle(thread)


class Job(ProcessTree):
    """Use desktop Job queries without its polling thread or launch/attach race."""

    backend = "windows-job"
    options = {"creationflags": CREATE_SUSPENDED}

    def __init__(self):
        self._api = _api()
        self._job = self._checked(self._api.CreateJobObjectW(None, None))

    def attach(self, proc):
        limits = _ExtendedLimits()
        limits.basic.flags = KILL_ON_JOB_CLOSE
        if ct.sizeof(ct.c_size_t) == 8:
            # Same unreachable limit as tools.desktop.process_tree to enable commit peak.
            limits.basic.flags |= LIMIT_JOB_MEMORY
            limits.job_memory = 2**40
        self._checked(
            self._api.SetInformationJobObject(
                self._job, EXTENDED_LIMITS, ct.byref(limits), ct.sizeof(limits)
            )
        )
        self._checked(self._api.AssignProcessToJobObject(self._job, int(proc._handle)))
        _resume(self._api, proc.pid)

    def sample(self):
        pids = self.alive()
        return sum(map(self._working_set, pids)), len(pids)

    def stop(self):
        if not self.alive():
            return False
        self._checked(self._api.TerminateJobObject(self._job, 1))
        deadline = time.monotonic() + 3
        while self.alive():
            if time.monotonic() > deadline:
                raise OSError("Job did not drain")
            time.sleep(0.01)
        return True

    def totals(self):
        usage = self._query(ACCOUNTING_WITH_IO, _Accounting())
        limits = self._query(EXTENDED_LIMITS, _ExtendedLimits())
        return {
            "tree_cpu_s": (usage.user + usage.kernel) / 10**7,
            "tree_peak_commit_bytes": limits.peak_job_memory or None,
            "processes_total": usage.total,
            "read_bytes": usage.io[3],
            "write_bytes": usage.io[4],
            "io_basis": "job transfer bytes (includes non-disk I/O)",
        }

    def close(self):
        self._checked(self._api.CloseHandle(self._job))
