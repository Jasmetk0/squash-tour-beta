"""Experiment-only real domain replay observation; not a speed threshold."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

pytestmark = [
    pytest.mark.pr_critical,
    pytest.mark.skipif(sys.platform != "linux", reason="Linux peak RSS diagnostic"),
]


def test_real_birth_replay_observer_preserves_receipts(capsys):
    root = Path(__file__).resolve().parents[2]
    script = root / "scripts" / "observe_replay_fifo_experiment04.py"

    def run(*flags):
        output = subprocess.check_output(
            [sys.executable, str(script), *flags],
            cwd=root, env={**os.environ, "PYTHONHASHSEED": "0"},
            text=True, timeout=60,
        )
        return json.loads(output.strip().splitlines()[-1])

    plain = run()
    observed = run("--observe")
    assert plain["scenario"] == observed["scenario"] == "native-birth-replay"
    assert plain["module_sha256"] == observed["module_sha256"]
    assert plain["result_sha256"] == observed["result_sha256"]
    assert plain["counters"] is None
    assert observed["counters"]["identity"]["calls"] > 0
    assert set(observed["counters"]) == {"identity", "composite", "checked"}
    for row in observed["counters"].values():
        assert 0 <= row["peak_entries"] <= observed["cap"]
        assert 0 <= row["evictions"] <= row["calls"]
    # Timing and observations are evidence, not pass thresholds.
    with capsys.disabled():
        print("EXPERIMENT04_REAL_REPLAY " + json.dumps(
            {"plain": plain, "observed": observed}, sort_keys=True), flush=True)


def test_real_global_slot_fifo_activity(capsys):
    root = Path(__file__).resolve().parents[2]
    script = root / "scripts" / "observe_global_slot_fifo_experiment04.py"
    completed = subprocess.run(
        [sys.executable, str(script)], cwd=root,
        env={**os.environ, "PYTHONHASHSEED": "0"},
        text=True, capture_output=True, timeout=240, check=False,
    )
    with capsys.disabled():
        print(completed.stdout, flush=True)
        if completed.stderr:
            print(completed.stderr, flush=True)
    assert completed.returncode == 0
    lines = [line for line in completed.stdout.splitlines()
             if line.startswith("EXPERIMENT04_GLOBAL_SLOTS ")]
    assert len(lines) == 1
    result = json.loads(lines[0].split(" ", 1)[1])
    assert result["status"] == 0
    assert result["phases"]["setup"]["scopes"] > 0
    assert result["phases"]["call"]["scopes"] > 0
    for phase in result["phases"].values():
        assert set(phase["buckets"]) == {"identity", "composite", "checked"}
        for row in phase["buckets"].values():
            assert 0 <= row["peak_entries"] <= result["cap"]
            assert 0 <= row["evictions"] <= row["writes"]
