"""Experiment 04B: baseline profile only; no performance pass threshold."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

pytestmark = [
    pytest.mark.pr_critical,
    pytest.mark.skipif(sys.platform != "linux", reason="Linux thread CPU clocks"),
]


def test_baseline_global_slot_cpu_profile(capsys):
    root = Path(__file__).resolve().parents[2]
    completed = subprocess.run(
        [sys.executable, str(root / "scripts/profile_global_slot_experiment04b.py")],
        cwd=root, env={**os.environ, "PYTHONHASHSEED": "0"},
        text=True, capture_output=True, timeout=240, check=False,
    )
    with capsys.disabled():
        print(completed.stdout, flush=True)
        if completed.stderr:
            print(completed.stderr, flush=True)
    assert completed.returncode == 0
    lines = [line for line in completed.stdout.splitlines()
             if line.startswith("EXPERIMENT04B_CPU_PROFILE ")]
    assert len(lines) == 1
    result = json.loads(lines[0].split(" ", 1)[1])
    assert result["status"] == 0
    assert result["profiled_servers"] == 2
    assert set(result["routes"]) == {"inspect", "preview", "execute", "save"}
    assert all(row["requests"] > 0 and row["samples"] > 0
               for row in result["routes"].values())
