"""Real process tests, no simulation or production database involved."""

import _thread
import json
import os
import signal
import sys
import time
from pathlib import Path

import pytest

from experiments.phase2_y_differential import supervisor


def _run(folder, command, timeout=5.0, budget=8192):
    return supervisor.run_process(
        [sys.executable, "-B", "-c", command],
        cwd=folder,
        env=os.environ.copy(),
        timeout=timeout,
        disk_limit=budget,
    )


def test_drain_large_combined_output_and_account_for_entire_leg(tmp_path):
    result = _run(
        tmp_path,
        """
import sys, time
sys.stdout.buffer.write(b'x' * 500000)
sys.stdout.flush()
sys.stderr.buffer.write(b'\\xffend')
open('written', 'wb').write(b'X' * 144)
time.sleep(.25)
""",
    )
    json.dumps(result, allow_nan=False)
    assert (result["reason"], result["exit_code"]) == ("exit", 0), result
    assert len(result["excerpt"]) <= supervisor.TAIL
    assert result["excerpt"].endswith("�end")
    metrics = result["metrics"]
    assert metrics["wall_s"] > 0.2
    assert metrics["sample_count"] >= 2
    assert metrics["sample_wall_s"] > 0
    assert metrics["disk_peak_bytes"] == 144
    assert metrics["tree_cpu_s"] >= 0
    if sys.platform in ("win32", "linux"):
        assert metrics["tree_peak_rss_bytes"] > 0
        assert metrics["processes_peak"] >= 1
    if os.name == "nt":
        assert metrics["tree_peak_commit_bytes"] > 0
        assert metrics["processes_total"] >= metrics["processes_peak"]
        assert metrics["write_bytes"] >= 144


@pytest.mark.parametrize("wait", ["", "; import time; time.sleep(20)"])
def test_disk_budget_on_terminal_and_active_writes(tmp_path, wait):
    result = _run(tmp_path, "open('db','wb').write(bytes(20480))" + wait)
    assert result["reason"] == "disk", result
    assert result["metrics"]["disk_peak_bytes"] == 20480
    preflight = _run(tmp_path, "open('unwanted','w')")
    assert preflight["reason"] == "disk"
    assert preflight["exit_code"] is None
    assert not (tmp_path / "unwanted").exists()


def test_nonzero_and_launch_error_are_distinct(tmp_path):
    result = _run(tmp_path, "import os; os._exit(7)")
    assert (result["reason"], result["exit_code"]) == ("exit", 7)
    missing = supervisor.run_process(
        [str(tmp_path / "missing.exe")],
        cwd=tmp_path,
        env={},
        timeout=1,
        disk_limit=1,
    )
    assert missing["reason"] == "error"
    assert missing["exit_code"] is None


@pytest.mark.skipif(os.name != "nt", reason="Windows suspended launch")
def test_job_setup_error_never_starts_uncontained_code(tmp_path, monkeypatch):
    observed = []

    def fail_before_assign(tree, proc):
        observed.append(proc)
        time.sleep(0.2)
        raise OSError("test job assignment failure")

    monkeypatch.setattr(supervisor._Tree, "attach", fail_before_assign)
    result = _run(tmp_path, "open('escaped','w')")
    assert result["reason"] == "error"
    assert "test job assignment failure" in result["excerpt"]
    assert not (tmp_path / "escaped").exists()
    assert observed[0].poll() is not None


def _alive(pid):
    if os.name == "nt":
        import ctypes as ct
        from ctypes import wintypes as wt

        kernel = ct.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wt.HANDLE
        handle = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return False
        try:
            return kernel.WaitForSingleObject(wt.HANDLE(handle), 0) == 258
        finally:
            kernel.CloseHandle(wt.HANDLE(handle))
    try:
        os.kill(pid, 0)
        if sys.platform == "linux":
            # A reparented zombie awaiting init is no longer executing.
            return (
                Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
                != "Z"
            )
        return True
    except (ProcessLookupError, FileNotFoundError):
        return False


@pytest.mark.parametrize("mode", ["timeout", "error", "cancel"])
def test_whole_tree_stopped_even_on_parent_exit(tmp_path, monkeypatch, mode):
    ready = tmp_path / "ready"
    if mode == "cancel":
        original = supervisor._Tree.sample

        def interrupt_after_ready(tree):
            if ready.exists():
                _thread.interrupt_main()
            return original(tree)

        monkeypatch.setattr(supervisor._Tree, "sample", interrupt_after_ready)
    child = "import os,time; open('ready','w').write(str(os.getpid())); time.sleep(20)"
    before = signal.getsignal(signal.SIGINT)
    result = _run(
        tmp_path,
        f"""
import os, subprocess, sys, time
subprocess.Popen([sys.executable, '-B', '-c', {child!r}])
while not os.path.isfile('ready'):
    time.sleep(.01)
time.sleep({0.2 if mode == "error" else 20})
""",
        timeout=1.5 if mode == "timeout" else 5.0,
    )
    assert signal.getsignal(signal.SIGINT) == before
    assert result["reason"] == mode, result
    pid = int(ready.read_text())
    deadline = time.monotonic() + 2
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not _alive(pid)
    if sys.platform in ("win32", "linux"):
        assert result["metrics"]["processes_peak"] >= 2
    if mode == "error":
        assert result["exit_code"] == 0
        assert "descendants" in result["excerpt"]
