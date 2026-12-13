"""Ensure the focused job is a fail-closed prerequisite of the backend matrix."""

from pathlib import Path
import subprocess

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_focused_workflow_precedes_every_critical_shard():
    jobs = yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )["jobs"]
    focused = jobs["focused-backend-contracts"]
    shards = jobs["backend-critical-shards"]
    assert focused["uses"] == "./.github/workflows/test-suite-preflight.yml"
    assert focused["if"] == shards["if"]
    assert "focused-backend-contracts" in shards["needs"]
    assert "always(" not in shards["if"]
    assert "continue-on-error" not in focused


@pytest.mark.parametrize("focused, critical, expected", [
    ("success", "true", 0),
    ("failure", "true", 1),
    ("cancelled", "true", 1),
    ("skipped", "true", 1),
    ("skipped", "false", 0),
])
def test_backend_result_reports_failed_preflight(focused, critical, expected):
    gate = yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )["jobs"]["backend-tests"]
    assert "focused-backend-contracts" in gate["needs"]
    result = subprocess.run(
        ["bash", "-e", "-c", gate["steps"][0]["run"]],
        env={"PREFLIGHT_RESULT": "success", "FOCUSED_RESULT": focused,
             "CRITICAL_NEEDED": critical, "CRITICAL_RESULT": "success"},
        check=False,
    )
    assert result.returncode == expected
