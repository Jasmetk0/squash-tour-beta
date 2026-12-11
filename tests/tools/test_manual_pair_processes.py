"""Real short child-process checks for diagnostic cleanup, without product execution."""
from __future__ import annotations

import sys

import pytest

from tools import release_manual_pair_browser as browser
from tools import release_browser_processes as runtime
from tools.release_evidence import CommandSpec

pytestmark = pytest.mark.pr_critical
SHA = "a" * 40


def spawn(processes, root, label, script):
    processes.spawn(CommandSpec(
        argv=[sys.executable, "-c", script], cwd=root,
        label=label, timeout=30,
    ))
    return processes.children[-1][0]


def cleanup_live(processes, original_stop):
    for process, *_ in processes.children:
        if process.poll() is None:
            original_stop(process)


def test_late_server_exit_fails_and_still_cleans_the_other_child(tmp_path, monkeypatch):
    evidence = browser.ProbeEvidence(tmp_path, SHA)
    processes = browser.LocalProcesses(evidence)
    original_stop = runtime.stop_process_tree
    killed = []

    def recorded_stop(process):
        killed.append(process.pid)
        original_stop(process)

    monkeypatch.setattr(runtime, "stop_process_tree", recorded_stop)
    try:
        ended = spawn(processes, tmp_path, "backend", "print('unexpected early exit')")
        alive = spawn(processes, tmp_path, "frontend", "import time; time.sleep(60)")
        assert ended.wait(timeout=10) == 0
        with pytest.raises(ValueError):
            processes.stop()
        assert killed == [alive.pid]
        assert alive.poll() is not None
        assert all(stream.closed for _, stream, *_ in processes.children)
        assert {"backend_log", "frontend_log"} <= evidence.report["artifacts"].keys()
    finally:
        cleanup_live(processes, original_stop)


def test_intentional_cleanup_records_shutdown_without_claiming_restart(tmp_path):
    evidence = browser.ProbeEvidence(tmp_path, SHA)
    processes = browser.LocalProcesses(evidence)
    original_stop = runtime.stop_process_tree
    try:
        child = spawn(processes, tmp_path, "backend", "import time; time.sleep(60)")
        processes.stop()
        assert child.poll() is not None
        record = evidence.report["configuration"]["processes"][0]
        assert record["shutdown_completed"] is True
        assert record["status"] == "stopped"
        assert record["finished_at_utc"]
        assert evidence.rows["process_restart"]["status"] == "pending"
        assert evidence.report["acceptance_status"] == "pending"
        assert evidence.report["release_approved"] is False
    finally:
        cleanup_live(processes, original_stop)
