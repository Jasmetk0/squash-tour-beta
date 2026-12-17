"""Ensure the focused job is a fail-closed prerequisite of the backend matrix."""

import json
import os
import shlex
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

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
RUN_IDENTITY = {
    "GITHUB_RUN_ID": "1523", "GITHUB_RUN_ATTEMPT": "2",
    "GITHUB_SHA": "c" * 40, "HEAD_SHA": "a" * 40, "BASE_SHA": "b" * 40,
}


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
    assert final["permissions"] == {"actions": "read", "contents": "read", "pull-requests": "read"}
    assert all(not {"uses", "if", "continue-on-error"} & set(step) for step in final["steps"][:2])
    assert len(final["steps"]) == 3
    assert final["steps"][2] == {
        "name": "Reject cancellation even after dependencies finish", "if": "cancelled()", "run": "exit 1",
    }
    assert subprocess.run(["bash", "-ec", final["steps"][2]["run"]], check=False).returncode == 1
    assert all(
        "continue-on-error" not in job
        and all("continue-on-error" not in step for step in job.get("steps", []))
        for job in jobs.values()
    )
    assert final["steps"][0]["env"] == {
        "JOB_RESULTS": "${{ toJSON(needs) }}", "GH_TOKEN": "${{ github.token }}",
        "HEAD_SHA": "${{ github.event.pull_request.head.sha }}",
        "BASE_SHA": "${{ github.event.pull_request.base.sha }}",
    }
    freshness, = [step for step in jobs["changes"]["steps"] if step.get("name", "").startswith("Require this PR")]
    assert final["steps"][1] is freshness


def attach_receipts(jobs):
    run, checkout, head, base = (RUN_IDENTITY[key] for key in
        ("GITHUB_RUN_ID", "GITHUB_SHA", "HEAD_SHA", "BASE_SHA"))
    # A previous successful attempt from this exact run can remain when only
    # failed jobs are retried. Never accept evidence from a different run.
    if jobs["backend-tests"]["result"] == "success":
        jobs["backend-tests"]["outputs"] = {
            "matrix_receipt": f"{run}:1:{checkout}:{head}:{base}:" + "d" * 64,
            "artifact_id": "4521", "artifact_digest": "e" * 64,
        }
    if jobs["frontend-checks"]["result"] == "success":
        jobs["frontend-checks"]["outputs"] = {
            "tests_receipt": f"{run}:{checkout}", "build_receipt": f"{run}:{checkout}",
        }
    return jobs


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
    return attach_receipts(jobs)


def verified_artifact():
    return {
        "id": 4521, "name": "critical-results-attempt-1", "digest": "sha256:" + "e" * 64,
        "size_in_bytes": 256, "expired": False,
        "workflow_run": {"id": 1523, "head_sha": RUN_IDENTITY["HEAD_SHA"]},
    }


def run_final(ci, jobs, *, artifact=None, artifact_error="0", **identity):
    check = ci["jobs"][FINAL_ID]["steps"][0]["run"]
    with TemporaryDirectory() as commands:
        gh = Path(commands) / "gh"
        gh.write_text("""#!/bin/bash
[[ "$#" == 2 && "$1" == api && "$2" == repos/test/project/actions/artifacts/4521 ]] || exit 11
(( GITHUB_ARTIFACT_ERROR == 0 )) || exit "$GITHUB_ARTIFACT_ERROR"
printf '%s' "$GITHUB_ARTIFACT_RESPONSE"
""")
        gh.chmod(0o700)
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", check],
            env={
                "PATH": commands + os.pathsep + os.environ["PATH"], "JOB_RESULTS": json.dumps(jobs),
                "GITHUB_ARTIFACT_RESPONSE": json.dumps(verified_artifact() if artifact is None else artifact),
                "GITHUB_ARTIFACT_ERROR": artifact_error, "GITHUB_REPOSITORY": "test/project",
                **RUN_IDENTITY, **identity,
            },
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



@pytest.mark.parametrize("lane, missing", [
    ("backend-tests", "matrix_receipt"), ("backend-tests", "artifact_id"),
    ("backend-tests", "artifact_digest"), ("frontend-checks", "tests_receipt"),
    ("frontend-checks", "build_receipt"),
])
def test_green_jobs_without_required_evidence_remain_red(ci, lane, missing):
    jobs = final_results(ci, "mixed")
    del jobs[lane]["outputs"][missing]
    proc = run_final(ci, jobs)
    assert proc.returncode == 1 and "Missing" in proc.stderr


@pytest.mark.parametrize("index, bad", [
    (0, "23"), (1, "0"), (1, "01"), (1, "3"), (2, "f" * 40),
    (3, "f" * 40), (4, "f" * 40), (5, "incomplete"),
])
def test_wrong_run_future_attempt_stale_sha_or_incomplete_digest_is_rejected(ci, index, bad):
    jobs = final_results(ci, "backend")
    outputs = jobs["backend-tests"]["outputs"]
    fields = outputs["matrix_receipt"].split(":")
    fields[index] = bad
    outputs["matrix_receipt"] = ":".join(fields)
    proc = run_final(ci, jobs)
    assert proc.returncode == 1 and "backend matrix verification receipt" in proc.stderr


def test_a_successful_frontend_step_cannot_reuse_old_run_or_checkout(ci):
    jobs = final_results(ci, "frontend")
    for key in jobs["frontend-checks"]["outputs"]:
        for bad in ("1:" + RUN_IDENTITY["GITHUB_SHA"], RUN_IDENTITY["GITHUB_RUN_ID"] + ":" + "f" * 40):
            outputs = jobs["frontend-checks"]["outputs"]
            previous = outputs[key]
            outputs[key] = bad
            assert run_final(ci, jobs).returncode == 1
            outputs[key] = previous


def test_empty_skipped_outputs_are_not_required_but_unexpected_evidence_is_rejected(ci):
    jobs = final_results(ci, "docs")
    del jobs["backend-tests"]["outputs"]
    assert run_final(ci, jobs).returncode == 0
    jobs["backend-tests"]["outputs"] = {"matrix_receipt": "unexpected"}
    assert run_final(ci, jobs).returncode == 1



@pytest.mark.parametrize("damage", [
    {"id": 9}, {"name": "critical-results-attempt-2"}, {"digest": "sha256:" + "a" * 64},
    {"size_in_bytes": 0}, {"expired": True}, {"workflow_run": {"id": 1522, "head_sha": "a" * 40}},
    {"workflow_run": {"id": 1523, "head_sha": "f" * 40}},
])
def test_artifact_metadata_must_match_accepted_run_attempt_pr_head_and_digest(ci, damage):
    proc = run_final(ci, final_results(ci, "backend"), artifact={**verified_artifact(), **damage})
    assert proc.returncode == 1 and "Published backend outcomes artifact" in proc.stderr


def test_missing_or_unavailable_artifact_metadata_cannot_satisfy_the_gate(ci):
    proc = run_final(ci, final_results(ci, "backend"), artifact_error="1")
    assert proc.returncode == 1 and "Could not verify" in proc.stderr
