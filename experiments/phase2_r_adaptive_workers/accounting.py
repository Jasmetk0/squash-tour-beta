"""R lab only. Contain one Windows Python leg and observe its whole process tree."""

from __future__ import annotations

import ctypes as ct
import math
import os
import subprocess
import sys
import threading
import time
from contextlib import closing, contextmanager
from ctypes import wintypes as wt
from pathlib import Path
from time import perf_counter as clock

from tools.desktop.process_tree import (
    EXTENDED_LIMITS,
    LIMIT_JOB_MEMORY,
    QUERY_LIMITED_INFORMATION,
    ProcessTree,
    _ExtendedLimits,
    _MemoryCounters,
    _kernel32,
)

KILL_ON_JOB_CLOSE = 0x2000
BASIC_ACCOUNTING = 1
ATTRIBUTE_JOB_LIST = 0x2000D
ATTRIBUTE_HANDLE_LIST = 0x20002
STARTF_USESTDHANDLES = 0x100
STARTUPINFO_PRESENT = 0x80000
UNICODE_ENVIRONMENT = 0x400
NO_WINDOW = 0x8000000
WAIT_TIMEOUT = 258
TAIL = 4096


class _Accounting(ct.Structure):
    _fields_ = [
        ("user", ct.c_int64),
        ("kernel", ct.c_int64),
        ("period", ct.c_int64 * 2),
        ("faults", wt.DWORD),
        ("total", wt.DWORD),
        ("active", wt.DWORD),
        ("terminated", wt.DWORD),
    ]


class _Memory(_MemoryCounters):
    _fields_ = [("private", ct.c_size_t)]


class _Startup(ct.Structure):
    """STARTUPINFOEXW with an embedded STARTUPINFOW."""

    _fields_ = [
        ("cb", wt.DWORD),
        ("reserved", wt.LPWSTR),
        ("desktop", wt.LPWSTR),
        ("title", wt.LPWSTR),
        ("position_size_and_fill", wt.DWORD * 7),
        ("flags", wt.DWORD),
        ("show_window", wt.WORD),
        ("reserved_count", wt.WORD),
        ("reserved_data", ct.c_void_p),
        ("stdin", wt.HANDLE),
        ("stdout", wt.HANDLE),
        ("stderr", wt.HANDLE),
        ("attributes", ct.c_void_p),
    ]


class _Process(ct.Structure):
    _fields_ = [
        ("handle", wt.HANDLE),
        ("thread", wt.HANDLE),
        ("pid", wt.DWORD),
        ("tid", wt.DWORD),
    ]


def _api():
    lib = _kernel32()
    p, size, h, d = ct.c_void_p, ct.c_size_t, wt.HANDLE, wt.DWORD
    for name, result, args in (
        ("InitializeProcThreadAttributeList", wt.BOOL, (p, d, d, p)),
        ("UpdateProcThreadAttribute", wt.BOOL, (p, d, size, p, size, p, p)),
        ("DeleteProcThreadAttributeList", None, (p,)),
        (
            "CreateProcessW",
            wt.BOOL,
            (wt.LPCWSTR, wt.LPWSTR, p, p, wt.BOOL, d, p, wt.LPCWSTR, p, p),
        ),
        ("WaitForSingleObject", d, (h, d)),
        ("GetExitCodeProcess", wt.BOOL, (h, p)),
        ("GetProcessTimes", wt.BOOL, (h, p, p, p, p)),
        ("GetSystemTimes", wt.BOOL, (p, p, p)),
        ("GetConsoleCP", wt.UINT, ()),
        ("IsProcessInJob", wt.BOOL, (h, h, p)),
        ("TerminateJobObject", wt.BOOL, (h, wt.UINT)),
    ):
        f = getattr(lib, name)
        f.restype, f.argtypes = result, args
    return lib


def _launch_args(argv, env):
    """Keep the Windows venv launcher shim out of the parent CPU measurement."""
    exe = Path(argv[0])
    if not exe.is_absolute() or exe.name.lower() != "python.exe":
        raise ValueError("specify an absolute Python interpreter")
    env = {k: v for k, v in env.items() if k.upper() != "__PYVENV_LAUNCHER__"}
    cfg = exe.parent.parent / "pyvenv.cfg"
    if exe.parent.name.lower() == "scripts" and cfg.is_file():
        settings = dict(
            (k.strip(), v.strip())
            for line in cfg.read_text(encoding="utf-8").splitlines()
            for k, sep, v in [line.partition("=")]
            if sep
        )
        base = Path(settings.get("home", "")) / "python.exe"
        if not exe.is_file() or not base.samefile(sys._base_executable):
            raise ValueError("use a venv of the supervisor's Python")
        env["__PYVENV_LAUNCHER__"] = str(exe)
        exe = base
    if any(not k or "=" in k or "\0" in k + v for k, v in env.items()):
        raise ValueError("invalid environment")
    if any("\0" in str(arg) for arg in argv):
        raise ValueError("invalid argument")
    command = ct.create_unicode_buffer(subprocess.list2cmdline(argv))
    block = "\0".join(f"{key}={env[key]}" for key in sorted(env, key=str.upper))
    return str(exe), command, ct.create_unicode_buffer(block + "\0")


class _Job(ProcessTree):
    """Reuse the pinned W Job diagnostics, adding atomic assignment and CPU counters."""

    def __init__(self):
        if sys.platform != "win32" or ct.sizeof(ct.c_size_t) != 8:
            raise OSError("requires x64 Windows 10+")
        self._api = _api()
        self.console_flags = 0 if self._api.GetConsoleCP() else NO_WINDOW
        self._job = self._checked(self._api.CreateJobObjectW(None, None))
        try:
            limits = _ExtendedLimits()
            limits.basic.flags = KILL_ON_JOB_CLOSE | LIMIT_JOB_MEMORY
            # Same unreachable threshold used by W to enable the kernel commit peak.
            limits.job_memory = 2**40
            self._checked(
                self._api.SetInformationJobObject(
                    self._job, EXTENDED_LIMITS, ct.byref(limits), ct.sizeof(limits)
                )
            )
        except BaseException:
            self.close()
            raise

    @contextmanager
    def _attributes(self, handles):
        size = ct.c_size_t()
        self._api.InitializeProcThreadAttributeList(None, 2, 0, ct.byref(size))
        attributes = ct.create_string_buffer(size.value)
        self._checked(
            self._api.InitializeProcThreadAttributeList(
                attributes, 2, 0, ct.byref(size)
            )
        )
        jobs = (wt.HANDLE * 1)(self._job)
        try:
            for tag, values in (
                (ATTRIBUTE_JOB_LIST, jobs),
                (ATTRIBUTE_HANDLE_LIST, handles),
            ):
                self._checked(
                    self._api.UpdateProcThreadAttribute(
                        attributes, 0, tag, values, ct.sizeof(values), None, None
                    )
                )
            yield ct.addressof(attributes)
        finally:
            self._api.DeleteProcThreadAttributeList(attributes)

    @contextmanager
    def launch(self, argv, cwd, env, output):
        import msvcrt

        exe, command, block = _launch_args(argv, env)
        proc = _Process()
        try:
            with open(os.devnull, "rb") as null:
                inp = msvcrt.get_osfhandle(null.fileno())
                out = msvcrt.get_osfhandle(output.fileno())
                handles = (wt.HANDLE * 2)(inp, out)
                with self._attributes(handles) as attrs:
                    startup = _Startup(
                        cb=ct.sizeof(_Startup),
                        flags=STARTF_USESTDHANDLES,
                        stdin=inp,
                        stdout=out,
                        stderr=out,
                        attributes=attrs,
                    )
                    try:
                        os.set_handle_inheritable(inp, True)
                        os.set_handle_inheritable(out, True)
                        self._checked(
                            self._api.CreateProcessW(
                                exe,
                                command,
                                None,
                                None,
                                True,
                                self.console_flags
                                | STARTUPINFO_PRESENT
                                | UNICODE_ENVIRONMENT,
                                block,
                                str(cwd),
                                ct.byref(startup),
                                ct.byref(proc),
                            )
                        )
                    finally:
                        os.set_handle_inheritable(out, False)
            yield proc
        finally:
            for handle in (proc.thread, proc.handle):
                if handle:
                    self._api.CloseHandle(handle)

    def close(self):
        self._checked(self._api.CloseHandle(self._job))

    def stop(self):
        if not self.alive():
            return
        self._checked(self._api.TerminateJobObject(self._job, 1))
        deadline = clock() + 3
        while self.alive():
            if clock() >= deadline:
                raise TimeoutError("Job did not drain")
            time.sleep(0.01)

    def busy(self):
        idle, kernel, user = (ct.c_uint64() for _ in range(3))
        self._checked(
            self._api.GetSystemTimes(ct.byref(idle), ct.byref(kernel), ct.byref(user))
        )
        return user.value + kernel.value - idle.value

    def _memory(self, handle):
        mem = _Memory(size=ct.sizeof(_Memory))
        if self._api.K32GetProcessMemoryInfo(handle, ct.byref(mem), mem.size):
            return mem
        return None

    def _owned_memory(self, pid):
        handle = self._api.OpenProcess(QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return None
        try:
            owned = wt.BOOL()
            if (
                self._api.IsProcessInJob(handle, self._job, ct.byref(owned))
                and owned.value
            ):
                return self._memory(handle)
            return None
        finally:
            self._api.CloseHandle(handle)

    def sample(self, proc, metrics):
        start = clock()
        pids = self.alive()
        metrics["samples"] += 1
        metrics["processes_peak"] = max(metrics["processes_peak"] or 0, len(pids))
        ws = private = child_ws = child_private = 0
        for pid in pids:
            mem = self._owned_memory(pid)
            if mem is None:
                metrics["missed_process_samples"] += 1
                continue
            ws += mem.working_set
            private += mem.private
            if pid != proc.pid:
                child_ws += mem.working_set
                child_private += mem.private
        for name, amount in (
            ("tree_peak_ws_bytes", ws),
            ("tree_peak_private_bytes", private),
            ("children_peak_ws_bytes", child_ws),
            ("children_peak_private_bytes", child_private),
        ):
            metrics[name] = max(metrics[name] or 0, amount)
        metrics["sample_wall_ms"] += (clock() - start) * 1000

    def _wait(self, handle, ms):
        value = self._api.WaitForSingleObject(handle, ms)
        if value not in (0, WAIT_TIMEOUT):
            raise ct.WinError(ct.get_last_error())
        return value == 0

    def monitor(self, proc, deadline, metrics):
        interval = metrics["interval_ms"]
        metrics["hidden_console"] = bool(self.console_flags)
        while True:
            if interval:
                self.sample(proc, metrics)
            left = math.ceil((deadline - clock()) * 1000)
            if left <= 0:
                return "timeout"
            if self._wait(proc.handle, min(interval or 100, left)):
                if clock() > deadline:
                    return "timeout"
                # A fresh hidden console can briefly retain conhost.exe.
                left = self.alive()
                metrics["at_exit"] = len(left)
                drain = min(deadline, clock() + 0.1)
                while left and clock() < drain:
                    time.sleep(0.005)
                    left = self.alive()
                return "orphan" if left else "exit"

    def finish(self, proc, metrics):
        self.stop()
        if not self._wait(proc.handle, 3000):
            raise TimeoutError("parent did not exit")
        metrics["survivors"] = len(self.alive())
        usage = self._query(BASIC_ACCOUNTING, _Accounting())
        limits = self._query(EXTENDED_LIMITS, _ExtendedLimits())
        create, end, kernel, user = (ct.c_uint64() for _ in range(4))
        self._checked(
            self._api.GetProcessTimes(
                proc.handle,
                ct.byref(create),
                ct.byref(end),
                ct.byref(kernel),
                ct.byref(user),
            )
        )
        parent = user.value + kernel.value
        tree = usage.user + usage.kernel
        mem = self._memory(proc.handle)
        metrics.update(
            parent_cpu_ms=parent / 10000,
            tree_cpu_ms=tree / 10000,
            children_cpu_ms=(tree - parent) / 10000,
            parent_peak_ws_bytes=mem.peak_working_set if mem else None,
            parent_peak_private_bytes=mem.peak_pagefile if mem else None,
            tree_peak_commit_bytes=limits.peak_job_memory or None,
            processes_total=usage.total,
        )
        if usage.active or usage.total < 1 or tree < parent or metrics["survivors"]:
            raise OSError("incomplete Job accounting")
        code = wt.DWORD()
        self._checked(self._api.GetExitCodeProcess(proc.handle, ct.byref(code)))
        return code.value


@contextmanager
def _capture(tail):
    """Continuously drain both streams, retaining only a bounded local excerpt."""
    reader, writer = os.pipe()

    def drain():
        with os.fdopen(reader, "rb", buffering=0) as src:
            while chunk := src.read(16384):
                tail.extend(chunk)
                del tail[:-TAIL]

    thread = threading.Thread(target=drain, daemon=True)
    with os.fdopen(writer, "wb", buffering=0) as dst:
        thread.start()
        yield dst
    thread.join(timeout=3)
    if thread.is_alive():
        raise OSError("output pipe did not drain")


def run_process(
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: float,
    interval_ms: int = 20,
) -> dict:
    """Only reason='exit' and exit_code=0 permit subsequent result validation.

    Use a private, disposable cwd and a serial supervisor. The excerpt is local only.
    A zero interval disables process memory sampling for observer-effect controls.
    """
    if not argv or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("invalid command or deadline")
    if type(interval_ms) is not int or not 0 <= interval_ms <= 1000:
        raise ValueError("invalid sampling interval")
    metrics = dict(
        backend="windows-job",
        interval_ms=interval_ms,
        samples=0,
        missed_process_samples=0,
        sample_wall_ms=0.0,
        processes_peak=None,
        tree_peak_ws_bytes=None,
        tree_peak_private_bytes=None,
        children_peak_ws_bytes=None,
        children_peak_private_bytes=None,
        survivors=None,
    )
    reason, code, excerpt = "error", None, ""
    start = clock()
    cpu_start = time.process_time()
    try:
        tail = bytearray()
        with _capture(tail) as output, closing(_Job()) as job:
            busy_start = job.busy()
            with job.launch(argv, cwd, env, output) as proc:
                try:
                    reason = job.monitor(proc, start + timeout, metrics)
                except KeyboardInterrupt:
                    reason = "cancel"
                code = job.finish(proc, metrics)
            metrics["host_busy_ms"] = (job.busy() - busy_start) / 10000
        excerpt = tail.decode("utf-8", "replace")
    except (OSError, ValueError) as error:
        reason, excerpt = "error", f"{type(error).__name__}: {error}"
    metrics["supervisor_cpu_ms"] = (time.process_time() - cpu_start) * 1000
    metrics["wall_ms"] = (clock() - start) * 1000
    return {
        "reason": reason,
        "exit_code": code,
        "metrics": metrics,
        "excerpt": excerpt[-TAIL:],
    }
