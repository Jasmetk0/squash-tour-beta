"""Ensure the focused job is a fail-closed prerequisite of the backend matrix."""

import json
import os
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


FINAL_ID = "fast-ci-final"
FINAL_BACKEND_JOBS = (
    "backend-preflight", "focused-backend-contracts", "backend-critical-shards", "backend-tests",
)
FAST_CI_IDS = (
    "changes", *FINAL_BACKEND_JOBS, "python312-world-package-security", "frontend-checks", "docs-only-check",
)


@pytest.fixture(scope="module")
def ci():
    return yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )


def test_required_gate_is_unconditional_and_owns_every_fast_ci_result(ci):
    assert ci["on"] == {"pull_request": ""}
    jobs = ci["jobs"]
    final = jobs[FINAL_ID]
    assert final["name"] == "Fast CI Final"
    assert final["if"] == "always()"
    assert set(final["needs"]) == set(jobs) - {FINAL_ID} == set(FAST_CI_IDS)
    assert final["permissions"] == {"contents": "read", "pull-requests": "read"}
    assert all(not {"uses", "if", "continue-on-error"} & set(step) for step in final["steps"])
    assert all(
        "continue-on-error" not in job
        and all("continue-on-error" not in step for step in job.get("steps", []))
        for job in jobs.values()
    )
    assert final["steps"][0]["env"] == {"JOB_RESULTS": "${{ toJSON(needs) }}"}
    freshness, = [step for step in jobs["changes"]["steps"] if step.get("name", "").startswith("Require this PR")]
    assert final["steps"][1] is freshness


def final_results(ci, scope):
    jobs = {k: {"result": "skipped", "outputs": {}} for k in FAST_CI_IDS}
    flags = {k: "false" for k in ci["jobs"]["changes"]["outputs"]}

    def selected(flags_to_set, jobs_to_run):
        flags.update({k: "true" for k in flags_to_set})
        for name in jobs_to_run:
            jobs[name]["result"] = "success"

    jobs["changes"] = {"result": "success", "outputs": flags}
    if scope in ("backend", "mixed"):
        selected(("backend", "backend_core"), FINAL_BACKEND_JOBS)
    if scope in ("frontend", "frontend-doc", "mixed"):
        selected(("frontend",), ("frontend-checks",))
    if scope == "mixed":
        selected(
            ("world_package_security", "python_environment", "earth_realism", "earth_data", "fifa_calibration"),
            ("python312-world-package-security",),
        )
    if scope in ("docs", "frontend-doc"):
        selected(("docs_only",), ("docs-only-check",) if scope == "docs" else ())
    return jobs


def run_final(ci, jobs):
    check = ci["jobs"][FINAL_ID]["steps"][0]["run"]
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", check],
        env={"PATH": os.environ["PATH"], "JOB_RESULTS": json.dumps(jobs)},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("scope", ["backend", "frontend", "frontend-doc", "mixed", "docs"])
def test_final_passes_only_successful_selected_and_skipped_unselected_jobs(ci, scope):
    proc = run_final(ci, final_results(ci, scope))
    assert proc.returncode == 0, proc.stderr


@pytest.mark.parametrize("name", FAST_CI_IDS)
@pytest.mark.parametrize("status", ["failure", "cancelled", "skipped", "neutral", "", None])
def test_final_rejects_bad_results_from_each_selected_job(ci, name, status):
    jobs = final_results(ci, "docs" if name == "docs-only-check" else "mixed")
    if status is None:
        del jobs[name]["result"]
    else:
        jobs[name]["result"] = status
    proc = run_final(ci, jobs)
    assert proc.returncode == 1
    assert ("scope" if name == "changes" else name) in proc.stderr


@pytest.mark.parametrize("name", FAST_CI_IDS)
def test_final_rejects_missing_dependencies(ci, name):
    jobs = final_results(ci, "mixed")
    del jobs[name]
    assert run_final(ci, jobs).returncode == 1


@pytest.mark.parametrize("fault", ["missing", "unknown", "bad-value", "conflict", "backend-dependent", "job-shape"])
def test_final_rejects_corrupted_scope_even_if_other_jobs_look_green(ci, fault):
    jobs = final_results(ci, "mixed")
    flags = jobs["changes"]["outputs"]
    match fault:
        case "missing":
            del flags["frontend"]
        case "unknown":
            flags["typo"] = "true"
        case "bad-value":
            flags["backend"] = True
        case "conflict":
            flags["backend"] = "false"
        case "backend-dependent":
            flags.update(backend="false", backend_core="false")
        case "job-shape":
            jobs["changes"] = "success"
    assert run_final(ci, jobs).returncode == 1


@pytest.mark.parametrize("status", ["success", "failure", "cancelled"])
def test_final_requires_an_unselected_job_to_be_skipped(ci, status):
    jobs = final_results(ci, "docs")
    jobs["backend-tests"]["result"] = status
    assert run_final(ci, jobs).returncode == 1


def test_final_does_not_report_success_for_unverified_empty_scope(ci):
    proc = run_final(ci, final_results(ci, "empty"))
    assert proc.returncode == 1
    assert "no applicable gate" in proc.stderr
