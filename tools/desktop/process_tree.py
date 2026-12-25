"""Memory and survivors of the Windows application together with all its helper processes.

The application joins a job object right after its start. Every process that it
starts later belongs to the same job, also after its parent has ended.
"""
from __future__ import annotations

import ctypes
import threading
import time
from ctypes import wintypes

EXTENDED_LIMITS, PROCESS_IDS = 9, 3
LIMIT_JOB_MEMORY = 0x200
QUERY_LIMITED_INFORMATION = 0x1000
MIB = 2**20


class _BasicLimits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", wintypes.DWORD),
                ("minimum_working_set", ctypes.c_size_t), ("maximum_working_set", ctypes.c_size_t),
                ("active_processes", wintypes.DWORD), ("affinity", ctypes.c_size_t),
                ("priority_class", wintypes.DWORD), ("scheduling_class", wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("basic", _BasicLimits), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                ("job_memory", ctypes.c_size_t), ("peak_process_memory", ctypes.c_size_t),
                ("peak_job_memory", ctypes.c_size_t)]


class _ProcessIds(ctypes.Structure):
    _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("ids", ctypes.c_size_t * 256)]


class _MemoryCounters(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("page_faults", wintypes.DWORD),
                *((name, ctypes.c_size_t) for name in (
                    "peak_working_set", "working_set", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool",
                    "nonpaged_pool", "pagefile", "peak_pagefile"))]


def _kernel32():
    library = ctypes.WinDLL("kernel32", use_last_error=True)
    pointer = ctypes.c_void_p
    for name, result, arguments in (
        ("CreateJobObjectW", wintypes.HANDLE, (pointer, wintypes.LPCWSTR)),
        ("AssignProcessToJobObject", wintypes.BOOL, (wintypes.HANDLE, wintypes.HANDLE)),
        ("SetInformationJobObject", wintypes.BOOL, (wintypes.HANDLE, ctypes.c_int, pointer, wintypes.DWORD)),
        ("QueryInformationJobObject", wintypes.BOOL,
         (wintypes.HANDLE, ctypes.c_int, pointer, wintypes.DWORD, pointer)),
        ("OpenProcess", wintypes.HANDLE, (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)),
        ("K32GetProcessMemoryInfo", wintypes.BOOL, (wintypes.HANDLE, pointer, wintypes.DWORD)),
        ("CloseHandle", wintypes.BOOL, (wintypes.HANDLE,)),
    ):
        function = getattr(library, name)
        function.restype, function.argtypes = result, arguments
    return library


class ProcessTree:
    """Watch a process that has just been started. Shared pages count once for each process."""

    def __init__(self, process):
        self._api = _kernel32()
        self._job = self._checked(self._api.CreateJobObjectW(None, None))
        # Windows records the peak of a job only under a limit; this one is never reached.
        limits = _ExtendedLimits()
        limits.basic.flags, limits.job_memory = LIMIT_JOB_MEMORY, 2**40
        self._checked(self._api.SetInformationJobObject(
            self._job, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)))
        self._checked(self._api.AssignProcessToJobObject(self._job, int(process._handle)))
        self._working_sets = self._processes = 0
        self._closed = threading.Event()
        self._watcher = threading.Thread(target=self._watch, daemon=True, name="process-tree")
        self._watcher.start()

    @staticmethod
    def _checked(result):
        if not result:
            raise ctypes.WinError(ctypes.get_last_error())
        return result

    def _query(self, kind, answer):
        self._checked(self._api.QueryInformationJobObject(
            self._job, kind, ctypes.byref(answer), ctypes.sizeof(answer), None))
        return answer

    def alive(self):
        answer = self._query(PROCESS_IDS, _ProcessIds())
        return list(answer.ids[:answer.listed])

    def _working_set(self, pid):
        handle = self._api.OpenProcess(QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return 0  # it has just ended
        try:
            counters = _MemoryCounters(size=ctypes.sizeof(_MemoryCounters))
            known = self._api.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size)
            return counters.working_set if known else 0
        finally:
            self._api.CloseHandle(handle)

    def _watch(self):
        while not self._closed.wait(0.5):
            pids = self.alive()
            self._working_sets = max(self._working_sets, sum(map(self._working_set, pids)))
            self._processes = max(self._processes, len(pids))

    def peak(self):
        """Peaks in MiB: working sets sampled twice a second, committed memory exactly."""
        limits = self._query(EXTENDED_LIMITS, _ExtendedLimits())
        return {"working_sets_mib": round(self._working_sets / MIB),
                "committed_mib": round(limits.peak_job_memory / MIB), "processes": self._processes}

    def finish(self, *, timeout=30):
        """Peaks of the ended application. A helper that outlives it is an error."""
        deadline = time.monotonic() + timeout
        while (left := self.alive()) and time.monotonic() < deadline:
            time.sleep(0.2)
        peak = self.peak()
        self._closed.set()
        self._watcher.join()
        self._api.CloseHandle(self._job)
        assert not left, f"Processes left after the application ended: {left}"
        assert peak["processes"], "The application was not observed"
        return peak
