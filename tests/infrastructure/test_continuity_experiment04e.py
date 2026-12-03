"""04E: one unchanged real global-slot acceptance, diagnostic only."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

pytestmark = [pytest.mark.pr_critical, pytest.mark.skipif(sys.platform != "linux", reason="Linux RSS")]


def test_experiment04e_continuity_observation(capsys):
    root = Path(__file__).resolve().parents[2]
    completed = subprocess.run(
        [sys.executable, str(root / "scripts/observe_continuity_experiment04e.py")],
        cwd=root, env={**os.environ, "PYTHONHASHSEED": "0"},
        text=True, capture_output=True, timeout=240, check=False,
    )
    with capsys.disabled():
        print(completed.stdout, flush=True)
        if completed.stderr:
            print(completed.stderr, flush=True)
    assert completed.returncode == 0
    rows = [line for line in completed.stdout.splitlines()
            if line.startswith("EXPERIMENT04E_CONTINUITY_OBSERVATION ")]
    assert len(rows) == 1
    result = json.loads(rows[0].split(" ", 1)[1])
    assert result["status"] == 0
    assert result["phases"]["call"]["inspect"]["hash_calls"] > 0
    for phase in result["phases"].values():
        for route in phase.values():
            assert route.get("eligible", 0) == route.get("hash_calls", 0)
            assert route.get("same_object_and_head", 0) == route.get("equal_duplicate", 0) + route.get("changed_digest", 0)
            assert route.get("duplicate_cpu_ns", 0) <= route.get("hash_cpu_ns", 0)
