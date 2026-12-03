"""04D: one real global-slot replay, observation only."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

pytestmark = [pytest.mark.pr_critical, pytest.mark.skipif(sys.platform != "linux", reason="Linux RSS")]


def test_experiment04d_result_hash_observation(capsys):
    root = Path(__file__).resolve().parents[2]
    completed = subprocess.run(
        [sys.executable, str(root / "scripts/observe_result_hash_experiment04d.py")],
        cwd=root, env={**os.environ, "PYTHONHASHSEED": "0"},
        text=True, capture_output=True, timeout=240, check=False,
    )
    with capsys.disabled():
        print(completed.stdout, flush=True)
        if completed.stderr:
            print(completed.stderr, flush=True)
    assert completed.returncode == 0
    rows = [line for line in completed.stdout.splitlines()
            if line.startswith("EXPERIMENT04D_RESULT_HASH_OBSERVATION ")]
    assert len(rows) == 1
    result = json.loads(rows[0].split(" ", 1)[1])
    assert result["status"] == 0
    assert result["phases"]["call"]["calls"] > 0
    for phase in result["phases"].values():
        assert phase.get("calls", 0) == phase.get("verified", 0)
        assert phase.get("repeat_digest_calls", 0) + phase.get("first_digest_calls", 0) == phase.get("calls", 0)
        assert phase.get("repeat_digest_cpu_ns", 0) <= phase.get("cpu_ns", 0)
