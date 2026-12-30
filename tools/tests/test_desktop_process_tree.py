"""Job diagnostics. Run test_post_launch_membership with -s -ra on baseline and candidate."""
from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from ctypes import wintypes
from types import SimpleNamespace

import pytest

from tools.desktop import process_tree as jobs

windows = pytest.mark.skipif(sys.platform != "win32", reason="requires real Windows Job Objects")

# Use base CPython, not the Windows venv redirector which may add a second process.
_PYTHON = [sys._base_executable, "-I", "-S", "-c"]
_CHILD = """
import os, sys, time
from pathlib import Path
base, tag = Path(sys.argv[1]), sys.argv[2]
if tag == 'gated':
    end = time.monotonic() + 30
    while not (base / 'go').exists():
        if (base / 'stop').exists() or time.monotonic() >= end:
            raise SystemExit(0)
        time.sleep(.025)
tmp = base / (tag + '.tmp')
tmp.write_text(str(os.getpid()), encoding='ascii')
tmp.replace(base / tag)
end = time.monotonic() + 40
while not (base / 'stop').exists() and time.monotonic() < end:
    time.sleep(.025)
"""
_PARENT = """
import subprocess, sys, time
from pathlib import Path
base, code = Path(sys.argv[1]), sys.argv[2]
cmd = [sys.executable, '-I', '-S', '-c']
kids = []
try:
    end = time.monotonic() + 30
    def wait(name):
        while not (base/name).exists():
            if (base/'stop').exists() or time.monotonic() >= end:
                raise SystemExit(0)
            time.sleep(.025)
    for tag in ('before', 'after'):
        kids.append(subprocess.Popen(cmd + [code, str(base), tag]))
        wait('go-' + tag)
    quick = subprocess.run(cmd + ['raise SystemExit(37)'], timeout=5)
    (base/('exit-' + str(quick.returncode))).touch()
    wait('stop')
finally:
    (base/'stop').touch()
    for kid in kids:
        try:
            kid.wait(timeout=5)
        except subprocess.TimeoutExpired:
            kid.terminate()
            kid.wait(timeout=5)
"""


@contextmanager
def _running(base, code, argument):
    proc = subprocess.Popen([*_PYTHON, code, str(base), argument])
    try:
        yield proc
    finally:
        (base / "stop").touch()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)
            raise


def _wait(proc, path):
    deadline = time.monotonic() + 10
    while not path.exists():
        if proc.poll() is not None or time.monotonic() >= deadline:
            pytest.fail(f"Incomplete probe waiting for {path.name}, root exit {proc.poll()}")
        time.sleep(.025)


def _membership(tree, pid):
    # Independent API check works on the unmodified baseline too.
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    wait = api.WaitForSingleObject
    wait.argtypes, wait.restype = (wintypes.HANDLE, wintypes.DWORD), wintypes.DWORD
    member = api.IsProcessInJob
    member.argtypes = wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)
    member.restype = wintypes.BOOL
    handle = tree._checked(tree._api.OpenProcess(0x00100000 | 0x1000, False, pid))
    try:
        assert wait(handle, 0) == 258, "not live before query"
        answer = wintypes.BOOL()
        tree._checked(member(handle, tree._job, ctypes.byref(answer)))
        listed = pid in tree.alive()
        assert wait(handle, 0) == 258, "not live after query"
        return bool(answer.value), listed
    finally:
        tree._checked(tree._api.CloseHandle(handle))


def _counts(tree):
    class BasicAccounting(ctypes.Structure):
        _fields_ = [("times", ctypes.c_int64 * 4), ("faults", wintypes.DWORD),
                    ("total", wintypes.DWORD), ("active", wintypes.DWORD), ("terminated", wintypes.DWORD)]

    info = tree._query(1, BasicAccounting())
    return info.total, info.active


@windows
def test_post_launch_membership(tmp_path):
    """Prove or refute coverage with a forced ordering. A missing live child is HOLD."""
    tree = None
    try:
        with _running(tmp_path, _PARENT, _CHILD) as proc:
            _wait(proc, tmp_path / "before")
            tree = jobs.ProcessTree(proc)
            (tmp_path / "go-before").touch()
            _wait(proc, tmp_path / "after")
            pids = {"root": proc.pid, **{tag: int((tmp_path / tag).read_text(encoding="ascii"))
                                          for tag in ("before", "after")}}
            first = _counts(tree)
            (tmp_path / "go-after").touch()
            _wait(proc, tmp_path / "exit-37")
            time.sleep(.65)  # let the baseline's 500 ms watcher sample the two live controls
            last = _counts(tree)
            membership = {tag: _membership(tree, pid) for tag, pid in pids.items()}
            print(json.dumps({"pids": pids, "in_job_and_listed": membership,
                              "total_active": [first, last], "quick_exit": 37}), flush=True)
    finally:
        if tree is not None:
            print(json.dumps(tree.finish()), flush=True)
    assert proc.returncode == 0
    assert membership["root"] == membership["after"] == (True, True)
    assert last == (first[0] + 1, first[1])
    assert first[1] == 2 + int(membership["before"][0])
    if membership["before"] == (False, False):
        pytest.xfail("HOLD: the live child started before assignment is outside this Job")
    assert membership["before"] == (True, True)


@windows
@pytest.mark.parametrize("ready", [False, True])
def test_nested_abort_only_own_job(tmp_path, ready):
    # The test runner (possibly already in a host Job) stays outside both Jobs.
    outer = inner = None
    try:
        with _running(tmp_path, _CHILD, "gated") as proc:
            outer = jobs.ProcessTree(proc)
            inner = jobs.ProcessTree(proc)
            if ready:
                (tmp_path / "go").touch()
                _wait(proc, tmp_path / "gated")
            else:
                assert not (tmp_path / "gated").exists()
            assert _membership(outer, proc.pid) == _membership(inner, proc.pid) == (True, True)
            inner.terminate(exit_code=29)
            assert proc.wait(timeout=5) == 29
    finally:
        try:
            if inner is not None:
                stats = inner.finish()
        finally:
            if outer is not None:
                outer.finish()
    assert stats["processes_total"] == 1 and stats["processes_active"] == 0
    assert stats["samples"] and stats["coverage"].startswith("INCOMPLETE")
    assert stats["working_sets_mib"] == round(stats["working_sets_bytes"] / jobs.MIB)
    assert stats["system_limit_at_peak_bytes"] >= stats["system_peak_sampled_commit_bytes"] > 0
    with pytest.raises(RuntimeError, match="closed"):
        inner.terminate()


@windows
def test_assignment_denied_without_quota_rights(tmp_path):
    api = jobs._kernel32()
    with _running(tmp_path, _CHILD, "ready") as proc:
        _wait(proc, tmp_path / "ready")
        handle = jobs.ProcessTree._checked(api.OpenProcess(jobs.QUERY_LIMITED_INFORMATION, False, proc.pid))
        try:
            with pytest.raises(OSError) as exc:
                jobs.ProcessTree(SimpleNamespace(_handle=handle))
            assert exc.value.winerror == 5
            assert proc.poll() is None
        finally:
            jobs.ProcessTree._checked(api.CloseHandle(handle))


@windows
def test_restricted_nested_job_is_not_bypassed(tmp_path):
    with _running(tmp_path, _CHILD, "ready") as proc:
        _wait(proc, tmp_path / "ready")
        outer = jobs.ProcessTree(proc)
        try:
            api = outer._api
            restricted = outer._checked(api.CreateJobObjectW(None, None))
            try:
                # A nested assignment cannot introduce UI restrictions (JobObjectBasicUIRestrictions).
                flags = wintypes.DWORD(1)
                outer._checked(api.SetInformationJobObject(restricted, 4, ctypes.byref(flags), ctypes.sizeof(flags)))
                with pytest.raises(OSError) as exc:
                    outer._checked(api.AssignProcessToJobObject(restricted, int(proc._handle)))
                assert exc.value.winerror == 5
                assert _membership(outer, proc.pid) == (True, True)
            finally:
                outer._close(restricted)
        finally:
            (tmp_path / "stop").touch()
            outer.finish()


@windows
def test_surviving_child_is_reported_after_root_exits(tmp_path):
    parent = """
from pathlib import Path
import subprocess, sys, time
base, code = Path(sys.argv[1]), sys.argv[2]
end = time.monotonic() + 10
while not (base / 'go').exists():
    if (base / 'stop').exists() or time.monotonic() >= end:
        raise SystemExit(1)
    time.sleep(.025)
subprocess.Popen([sys.executable, '-I', '-S', '-c', code, str(base), 'child'])
"""
    with _running(tmp_path, parent, _CHILD) as proc:
        tree = jobs.ProcessTree(proc)
        try:
            (tmp_path / "go").touch()
            assert proc.wait(timeout=5) == 0
            deadline = time.monotonic() + 10
            while not (tmp_path / "child").exists() and time.monotonic() < deadline:
                time.sleep(.025)
            pid = int((tmp_path / "child").read_text(encoding="ascii"))
            assert _membership(tree, pid) == (True, True)
            handle = tree._checked(tree._api.OpenProcess(jobs.SYNCHRONIZE, False, pid))
            try:
                with pytest.raises(AssertionError, match=str(pid)):
                    tree.finish(timeout=0)
                assert tree._api.WaitForSingleObject(handle, 5000) == 0
                assert tree._job is None and not tree._watcher.is_alive()
            finally:
                tree._close(handle)
        finally:
            if tree._job is not None:
                (tmp_path / "stop").touch()
                tree.finish()


@windows
def test_spawn_failure(tmp_path):
    with pytest.raises(FileNotFoundError):
        subprocess.Popen([str(tmp_path / "missing.exe")])


# Portable unit checks cover aggregation, retry and fault propagation only.
# They do not supply Windows evidence.
def test_working_sets_are_summed_per_sample():
    tree = object.__new__(jobs.ProcessTree)
    tree._init_samples()
    system = jobs._SystemPerformance(available=3, commit=6, limit=20, page_size=4096)
    tree._record(system, [100, 200], 1, tree._started + .5)
    system.available, system.commit, system.limit = 5, 5, 30
    tree._record(system, [210, 10], 0, tree._started + 1.5)
    assert (tree._working_sets, tree._processes, tree._samples, tree._exited) == (300, 2, 2, 1)
    assert tree._largest_gap == 1
    assert (tree._min_available, tree._system_commit, tree._commit_limit) == (3 * 4096, 6 * 4096, 20 * 4096)


@pytest.mark.parametrize("error_first", [False, True])
def test_pid_enumeration_retries_incomplete_results(error_first):
    def truncated(kind, info):
        assert kind == jobs.PROCESS_IDS
        if error_first and len(info.ids) == 256:
            error = OSError("more data")
            error.winerror = jobs.ERROR_MORE_DATA
            raise error
        info.assigned = 257
        info.listed = min(257, len(info.ids))
        info.ids[:info.listed] = range(1, info.listed + 1)
        return info

    tree = object.__new__(jobs.ProcessTree)
    tree._query = truncated
    assert tree.alive() == list(range(1, 258))


def test_truncated_pid_list_never_claims_empty_job():
    def truncated(kind, info):
        info.assigned = 1
        return info

    tree = object.__new__(jobs.ProcessTree)
    tree._query = truncated
    with pytest.raises(RuntimeError, match="truncated"):
        tree.alive()


def test_watcher_failure_reaches_owner_even_after_successful_sample():
    def denied():
        raise PermissionError("active process inaccessible")

    tree = object.__new__(jobs.ProcessTree)
    tree._init_samples()
    tree._record(jobs._SystemPerformance(), [123], 0, tree._started)
    tree._sample = denied
    tree._closed = threading.Event()
    watcher = threading.Thread(target=tree._watch, daemon=True)
    watcher.start()
    watcher.join(timeout=3)
    assert not watcher.is_alive()
    with pytest.raises(RuntimeError, match="sampling failed") as exc:
        tree.peak()
    assert isinstance(exc.value.__cause__, PermissionError)
