"""Memory and survivors of the Windows application together with all its helper processes.

Use ProcessTree.spawn for measurements. Attaching to an already running
process is only a diagnostic and cannot capture existing descendants.
"""
from __future__ import annotations

import ctypes
import functools
import subprocess
import sys
import threading
import time
from ctypes import wintypes

EXTENDED_LIMITS, PROCESS_IDS = 9, 3
BASIC_AND_IO_ACCOUNTING = 8
LIMIT_JOB_MEMORY, KILL_ON_JOB_CLOSE = 0x200, 0x2000
ERROR_MORE_DATA, WAIT_TIMEOUT, WAIT_FAILED = 234, 258, 0xFFFFFFFF
SYNCHRONIZE = 0x00100000
QUERY_LIMITED_INFORMATION = 0x1000
MIB = 2**20
CREATE_SUSPENDED = 0x4
SNAP_THREAD, ERROR_NO_MORE_FILES = 0x4, 18
THREAD_SUSPEND_RESUME, THREAD_QUERY_LIMITED_INFORMATION = 0x2, 0x800


class _ThreadEntry(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("tid", wintypes.DWORD),
                ("owner", wintypes.DWORD), ("base_priority", wintypes.LONG),
                ("delta_priority", wintypes.LONG), ("flags", wintypes.DWORD)]


class _BasicLimits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", wintypes.DWORD),
                ("minimum_working_set", ctypes.c_size_t), ("maximum_working_set", ctypes.c_size_t),
                ("active_processes", wintypes.DWORD), ("affinity", ctypes.c_size_t),
                ("priority_class", wintypes.DWORD), ("scheduling_class", wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("basic", _BasicLimits), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                ("job_memory", ctypes.c_size_t), ("peak_process_memory", ctypes.c_size_t),
                ("peak_job_memory", ctypes.c_size_t)]


class _Accounting(ctypes.Structure):
    _fields_ = [(name, ctypes.c_int64) for name in ("user", "kernel", "period_user", "period_kernel")] + [
        (name, wintypes.DWORD) for name in ("faults", "total", "active", "terminated")] + [
        (name, ctypes.c_uint64) for name in ("reads", "writes", "other", "read_bytes", "write_bytes", "other_bytes")]


class _SystemPerformance(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD),
                *((name, ctypes.c_size_t) for name in (
                    "commit", "limit", "peak", "physical", "available", "cache", "kernel",
                    "paged", "nonpaged", "page_size")),
                ("handles", wintypes.DWORD), ("processes", wintypes.DWORD), ("threads", wintypes.DWORD)]


@functools.lru_cache(maxsize=8)
def _process_ids(capacity):
    class ProcessIds(ctypes.Structure):
        _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("ids", ctypes.c_size_t * capacity)]

    return ProcessIds


class _MemoryCounters(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("page_faults", wintypes.DWORD),
                *((name, ctypes.c_size_t) for name in (
                    "peak_working_set", "working_set", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool",
                    "nonpaged_pool", "pagefile", "peak_pagefile"))]


def _kernel32():
    library = ctypes.WinDLL("kernel32", use_last_error=True)
    pointer = ctypes.c_void_p
    for name, result, arguments in (
        ("CreateToolhelp32Snapshot", wintypes.HANDLE, (wintypes.DWORD, wintypes.DWORD)),
        ("Thread32First", wintypes.BOOL, (wintypes.HANDLE, pointer)),
        ("Thread32Next", wintypes.BOOL, (wintypes.HANDLE, pointer)),
        ("OpenThread", wintypes.HANDLE, (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)),
        ("GetProcessIdOfThread", wintypes.DWORD, (wintypes.HANDLE,)),
        ("ResumeThread", wintypes.DWORD, (wintypes.HANDLE,)),
        ("CreateJobObjectW", wintypes.HANDLE, (pointer, wintypes.LPCWSTR)),
        ("AssignProcessToJobObject", wintypes.BOOL, (wintypes.HANDLE, wintypes.HANDLE)),
        ("SetInformationJobObject", wintypes.BOOL, (wintypes.HANDLE, ctypes.c_int, pointer, wintypes.DWORD)),
        ("QueryInformationJobObject", wintypes.BOOL,
         (wintypes.HANDLE, ctypes.c_int, pointer, wintypes.DWORD, pointer)),
        ("OpenProcess", wintypes.HANDLE, (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)),
        ("K32GetProcessMemoryInfo", wintypes.BOOL, (wintypes.HANDLE, pointer, wintypes.DWORD)),
        ("K32GetPerformanceInfo", wintypes.BOOL, (pointer, wintypes.DWORD)),
        ("WaitForSingleObject", wintypes.DWORD, (wintypes.HANDLE, wintypes.DWORD)),
        ("IsProcessInJob", wintypes.BOOL, (wintypes.HANDLE, wintypes.HANDLE, pointer)),
        ("TerminateJobObject", wintypes.BOOL, (wintypes.HANDLE, wintypes.UINT)),
        ("CloseHandle", wintypes.BOOL, (wintypes.HANDLE,)),
    ):
        function = getattr(library, name)
        function.restype, function.argtypes = result, arguments
    return library


class ProcessTree:
    """Shared pages count once for each process."""

    @classmethod
    def spawn(cls, args, *, cwd, env, stdout):
        """Keep Popen's handle list, command quoting, pipe, wait and exit semantics."""
        proc = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=stdout,
                                stderr=subprocess.STDOUT, creationflags=CREATE_SUSPENDED)
        try:
            return proc, cls(proc, _suspended=True)
        except BaseException as error:
            # Assignment may have failed before kill-on-close could protect us.
            for cleanup in (proc.kill, lambda: proc.wait(timeout=5), proc.stdin.close):
                try:
                    cleanup()
                except (OSError, subprocess.TimeoutExpired) as failure:
                    error.add_note(f"Suspended root cleanup failed: {failure}")
            raise

    def __init__(self, process, *, _suspended=False):
        self._api = _kernel32()
        self._init_samples()
        self._closed = threading.Event()
        self._watcher = threading.Thread(target=self._watch, daemon=True, name="process-tree")
        self._job = self._checked(self._api.CreateJobObjectW(None, None))
        try:
            # Keep the original accounting limit. On abort close only our own Job.
            limits = _ExtendedLimits()
            limits.basic.flags, limits.job_memory = LIMIT_JOB_MEMORY | KILL_ON_JOB_CLOSE, 2**40
            self._checked(self._api.SetInformationJobObject(
                self._job, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)))
            self._checked(self._api.AssignProcessToJobObject(self._job, int(process._handle)))
            self._coverage = "INCOMPLETE: attached after launch"
            # Never count the suspended root as a running application sample.
            with self._sampling:
                self._watcher.start()
                if _suspended:
                    self._resume(process)
                    self._coverage = "root assigned before resume"
                self._sample()
        except BaseException:
            self._closed.set()
            if self._watcher.is_alive():
                self._watcher.join()
            job, self._job = self._job, None
            self._close(job)
            raise

    def _primary_thread(self, pid):
        # Popen closes the primary thread handle. Only accept one thread in the
        # suspended process. Never guess which thread to resume or retry launch.
        api = self._api
        snapshot = api.CreateToolhelp32Snapshot(SNAP_THREAD, 0)
        if snapshot == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry = _ThreadEntry(size=ctypes.sizeof(_ThreadEntry))
            self._checked(api.Thread32First(snapshot, ctypes.byref(entry)))
            tids = []
            while True:
                if entry.size < _ThreadEntry.owner.offset + ctypes.sizeof(wintypes.DWORD):
                    raise RuntimeError("INCOMPLETE: truncated thread entry")
                if entry.owner == pid:
                    tids.append(entry.tid)
                entry.size = ctypes.sizeof(entry)
                if not api.Thread32Next(snapshot, ctypes.byref(entry)):
                    error = ctypes.get_last_error()
                    if error != ERROR_NO_MORE_FILES:
                        raise ctypes.WinError(error)
                    break
            if len(tids) != 1:
                raise RuntimeError(f"INCOMPLETE: expected one suspended thread, found {len(tids)}")
            return tids[0]
        finally:
            self._close(snapshot)

    def _resume(self, process):
        tid = self._primary_thread(process.pid)
        rights = THREAD_SUSPEND_RESUME | THREAD_QUERY_LIMITED_INFORMATION
        thread = self._checked(self._api.OpenThread(rights, False, tid))
        try:
            # Check ownership on the opened handle and liveness on the original
            # process handle. A recycled TID or a mismatched Job is never resumed.
            owner = self._checked(self._api.GetProcessIdOfThread(thread))
            if (owner != process.pid or process.pid not in self.alive()
                    or not self._live_member(int(process._handle), process.pid)):
                raise RuntimeError("INCOMPLETE: suspended Job root not verified")
            count = self._api.ResumeThread(thread)
            if count == WAIT_FAILED:
                raise ctypes.WinError(ctypes.get_last_error())
            if count != 1:
                raise RuntimeError(f"INCOMPLETE: unexpected suspend count {count}")
        finally:
            self._close(thread)

    def _init_samples(self):
        self._sampling = threading.Lock()
        self._working_sets = self._processes = self._samples = self._exited = 0
        self._started = self._last = time.monotonic()
        self._largest_gap = self._system_commit = self._commit_limit = 0
        self._min_available = self._error = None

    @staticmethod
    def _checked(result):
        if not result:
            raise ctypes.WinError(ctypes.get_last_error())
        return result

    def _close(self, handle):
        prior = sys.exception()
        try:
            self._checked(self._api.CloseHandle(handle))
        except OSError as error:
            if prior is None:
                raise
            prior.add_note(f"CloseHandle failed: {error}")

    def _query(self, kind, answer):
        if self._job is None:
            raise RuntimeError("Job already closed")
        self._checked(self._api.QueryInformationJobObject(
            self._job, kind, ctypes.byref(answer), ctypes.sizeof(answer), None))
        return answer

    def alive(self):
        for power in range(8, 16):
            try:
                answer = self._query(PROCESS_IDS, _process_ids(2**power)())
            except OSError as error:
                if getattr(error, "winerror", None) != ERROR_MORE_DATA:
                    raise
            else:
                if answer.listed == answer.assigned and answer.listed <= len(answer.ids):
                    return list(answer.ids[:answer.listed])
        raise RuntimeError("INCOMPLETE: truncated Job process list")

    def _live_member(self, handle, pid):
        status = self._api.WaitForSingleObject(handle, 0)
        if status == WAIT_FAILED:
            raise ctypes.WinError(ctypes.get_last_error())
        if status == 0:
            return False
        if status != WAIT_TIMEOUT:
            raise RuntimeError(f"Unexpected process wait result: {status}")
        member = wintypes.BOOL()
        self._checked(self._api.IsProcessInJob(handle, self._job, ctypes.byref(member)))
        if not member.value and pid in self.alive():
            raise RuntimeError(f"INCOMPLETE: Job membership disagreement for {pid}")
        return bool(member.value)

    def _working_set(self, pid):
        handle = self._api.OpenProcess(QUERY_LIMITED_INFORMATION | SYNCHRONIZE, False, pid)
        if not handle:
            error = ctypes.WinError(ctypes.get_last_error())
            if pid in self.alive():
                raise error
            return None
        try:
            if not self._live_member(handle, pid):
                # The PID might have been recycled outside this Job.
                return None
            counters = _MemoryCounters(size=ctypes.sizeof(_MemoryCounters))
            if not self._api.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size):
                error = ctypes.WinError(ctypes.get_last_error())
                if self._live_member(handle, pid):
                    raise error
                return None
            return counters.working_set
        finally:
            self._close(handle)

    def observe_ready(self, pid):
        """Require a live sample of the actual server, including behind cmd.exe."""
        with self._sampling:
            self._sample(required=pid)

    def _sample(self, *, required=None):
        pids = self.alive()
        observed = {pid: size for pid in pids if (size := self._working_set(pid)) is not None}
        if required is not None and required not in observed:
            raise RuntimeError(f"INCOMPLETE: READY process {required} missing from live Job sample")
        sizes = observed.values()
        system = _SystemPerformance(size=ctypes.sizeof(_SystemPerformance))
        self._checked(self._api.K32GetPerformanceInfo(ctypes.byref(system), system.size))
        self._record(system, sizes, len(pids) - len(sizes), time.monotonic())

    def _record(self, system, sizes, exited, now):
        self._exited += exited
        self._working_sets = max(self._working_sets, sum(sizes))
        self._processes = max(self._processes, len(sizes))
        available = system.available * system.page_size
        self._min_available = available if self._min_available is None else min(self._min_available, available)
        if system.commit * system.page_size >= self._system_commit:
            self._system_commit = system.commit * system.page_size
            self._commit_limit = system.limit * system.page_size
        self._largest_gap = max(self._largest_gap, now - self._last)
        self._last = now
        self._samples += 1

    def _watch(self):
        try:
            while not self._closed.wait(0.5):
                with self._sampling:
                    self._sample()
        except BaseException as error:  # noqa: BLE001 - re-raised on the owner thread by peak()/finish()
            self._error = error

    def peak(self):
        """The Job records commit and cumulative I/O, working sets are sampled."""
        if self._error is not None:
            raise RuntimeError("INCOMPLETE: Job sampling failed") from self._error
        limits = self._query(EXTENDED_LIMITS, _ExtendedLimits())
        counts = self._query(BASIC_AND_IO_ACCOUNTING, _Accounting())
        now = time.monotonic()
        return {
            "coverage": self._coverage,
            "working_sets_mib": round(self._working_sets / MIB),
            "committed_mib": round(limits.peak_job_memory / MIB), "processes": self._processes,
            "working_sets_bytes": self._working_sets, "committed_bytes": limits.peak_job_memory,
            "processes_total": counts.total, "processes_active": counts.active,
            "samples": self._samples, "exited_during_sampling": self._exited,
            "largest_sample_gap_s": max(self._largest_gap, now - self._last), "wall_s": now - self._started,
            "cpu_user_s": counts.user / 10**7, "cpu_kernel_s": counts.kernel / 10**7,
            "io_read_bytes": counts.read_bytes, "io_write_bytes": counts.write_bytes,
            "system_min_available_bytes": self._min_available,
            "system_peak_sampled_commit_bytes": self._system_commit,
            "system_limit_at_peak_bytes": self._commit_limit,
        }

    def terminate(self, exit_code=1):
        """Abort this application by Job handle, even after its root has exited."""
        if self._job is None:
            raise RuntimeError("Job already closed")
        self._checked(self._api.TerminateJobObject(self._job, exit_code))

    def finish_process(self, process):
        """Reap the root and release this Job even when startup or abort failed."""
        failures = []
        try:
            if process.poll() is None:
                self.terminate()
        except OSError as error:
            failures.append(error)
        try:
            peak = self.finish()
        except (OSError, RuntimeError, AssertionError) as error:
            failures.append(error)
        for cleanup in (lambda: process.wait(timeout=60), process.stdin.close):
            try:
                cleanup()
            except (OSError, subprocess.TimeoutExpired) as error:
                failures.append(error)
        if failures:
            for extra in failures[1:]:
                failures[0].add_note(str(extra))
            raise failures[0]
        return peak

    def finish(self, *, timeout=30):
        """Check survivors before releasing the Job. Close it even on failure."""
        if self._job is None:
            raise RuntimeError("Job already closed")
        try:
            try:
                deadline = time.monotonic() + timeout
                while (left := self.alive()) and time.monotonic() < deadline:
                    time.sleep(0.2)
            finally:
                self._closed.set()
                self._watcher.join()
            if left:
                raise AssertionError(f"Processes left after the application ended: {left}") from self._error
            peak = self.peak()
            if peak["processes_active"]:
                raise AssertionError("INCOMPLETE: Job still reports active processes")
            if not peak["processes"]:
                raise AssertionError("The application was not observed")
            return peak
        finally:
            job, self._job = self._job, None
            self._close(job)
