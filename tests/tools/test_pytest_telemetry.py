"""Exercise pytest itself and read the emitted telemetry files."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("audit", [False, True])
def test_telemetry_records_selection_phases_fixture_cache_and_exit_code(tmp_path, audit):
    (tmp_path / "test_sample.py").write_text(
        """
import pytest

@pytest.fixture(scope="module")
def shared():
    yield 42

@pytest.fixture(scope="session")
def prepared_slots():
    return "seed"

@pytest.fixture
def broken():
    pytest.fail("fixture failed")

@pytest.mark.parametrize("expected", [42, 0])
def test_value(shared, prepared_slots, expected):
    assert prepared_slots == 'seed'
    assert shared == expected

def test_setup_error(broken):
    pass
""",
        encoding="utf-8",
    )
    script = """
import sys
from pathlib import Path
from tools.pytest_telemetry import PytestTelemetry

audit = sys.argv[1] == "True"
args = ["-q", "test_sample.py"]
if audit:
    args.append("--collect-only")
sys.exit(PytestTelemetry(Path("out"), partition=1, partitions=5, audit=audit).run(args, plugins=[]))
"""
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    result = subprocess.run(
        [sys.executable, "-c", script, str(audit)],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == (0 if audit else 1), result.stdout + result.stderr
    summary = json.loads((tmp_path / "out" / "summary.json").read_text())
    events = [
        json.loads(line)
        for line in (tmp_path / "out" / "events.jsonl").read_text().splitlines()
    ]
    assert summary["events_sha256"] == hashlib.sha256((tmp_path / "out" / "events.jsonl").read_bytes()).hexdigest()
    check_linux_usage(summary)
    assert summary["exit_code"] == result.returncode
    assert summary["selected_cases"] == 3
    assert 0 < summary["collection_seconds"] <= summary["test_process_wall_seconds"]
    assert summary["test_process_runner_minutes"] * 60 == pytest.approx(
        summary["test_process_wall_seconds"]
    )
    assert events[0]["node_ids"] == [
        "test_sample.py::test_value[42]", "test_sample.py::test_value[0]",
        "test_sample.py::test_setup_error",
    ]

    if audit:
        assert len(events) == 1
        assert summary["partition"] is None
        assert summary["time_to_first_failure_seconds"] is None
        assert summary["module_measurements"] == {"test_sample.py": [3, 0, 0]}
        assert summary["shared_seed_setups"] == []
        return

    assert summary["partition"] == 1
    assert summary["cases_with_teardown_report"] == 3
    assert 0 < summary["time_to_first_failure_seconds"] <= summary["test_process_wall_seconds"]
    check_failed_execution(events)
    selected, completed, seconds = summary["module_measurements"]["test_sample.py"]
    assert (selected, completed) == (3, 3)
    assert seconds == pytest.approx(sum(summary["phase_seconds"].values()))
    seed, = summary["shared_seed_setups"]
    assert seed["fixture"].endswith("::prepared_slots")
    assert seed["case_id"] == "test_sample.py::test_value[42]"
    assert seed["seconds"] >= 0


def check_failed_execution(events):
    phases = {(row["node_id"], row["phase"]): row for row in events if row["kind"] == "phase"}
    assert phases["test_sample.py::test_value[0]", "call"]["outcome"] == "failed"
    assert phases["test_sample.py::test_setup_error", "setup"]["outcome"] == "failed"
    assert ("test_sample.py::test_setup_error", "call") not in phases
    for phase in ("setup", "call", "teardown"):
        assert phases["test_sample.py::test_value[42]", phase]["seconds"] >= 0
    shared = [row for row in events if row.get("fixture", "").endswith("::shared")]
    assert len(shared) == 1
    assert shared[0]["scope"] == "module"


def check_linux_usage(summary):
    if sys.platform.startswith("linux"):
        usage = summary["linux_rusage"]
        assert set(usage) == {"process", "waited_children"}
        assert usage["process"]["ru_maxrss"] > 0
        assert all(value >= 0 for group in usage.values() for value in group.values())
