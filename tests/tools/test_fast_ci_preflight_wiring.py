"""Ensure the focused job is a fail-closed prerequisite of the backend matrix."""

import shlex
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


PLANNER_CASES = (
    "tests/tools/test_run_pr_critical_shard.py",
    "tests/tools/test_pytest_telemetry.py",
    "tests/tools/test_verify_critical_matrix.py",
    "tests/tools/test_fast_ci_checkout.py",
    "tests/tools/test_fast_ci_evidence.py",
    "tests/tools/test_fast_ci_scope.py",
    "tests/application/test_ci_acceptance_phase_policy.py",
)


def require_planner(step, condition):
    """The separate focused job still runs when a planner input or step disappears."""
    assert step["if"] == condition
    assert set(step) == {"name", "if", "run"}
    # This reviewed invocation is one simple command. Reject a selector,
    # collect-only mode, an echo-only replacement or a trailing success.
    command = step["run"].replace("\\\n", " ").strip()
    assert "\n" not in command
    assert shlex.split(command) == [
        "GITHUB_EVENT_NAME=critical_partition_acceptance", "python", "-m", "pytest", *PLANNER_CASES, "--maxfail=1",
    ]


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
    steps = jobs["backend-preflight"]["steps"]
    planner, = [step for step in steps if step.get("name") == "Verify the critical partition planner"]
    require_planner(planner, shards["if"])
    audit, = [step for step in steps if step.get("id") == "critical-plan"]
    assert steps.index(planner) < steps.index(audit)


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
