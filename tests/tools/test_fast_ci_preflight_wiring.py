"""Ensure the focused job is a fail-closed prerequisite of the backend matrix."""

import json
import os
import shlex
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


PLANNER_CASES = (
    "tests/tools/test_run_pr_critical_shard.py",
    "tests/tools/test_run_pr_critical_lanes.py",
    "tests/tools/test_pytest_telemetry.py",
    "tests/tools/test_verify_critical_matrix.py",
    "tests/tools/test_fast_ci_checkout.py",
    "tests/tools/test_fast_ci_evidence.py",
    "tests/tools/test_fast_ci_kernel_cohort.py",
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


def test_aggregate_sparse_checkout_includes_the_reviewed_split_policy_and_sources():
    from tools.critical_split_policy import REVIEWED_SPLIT_CASES

    jobs = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["jobs"]
    checkout, = [step for step in jobs["backend-tests"]["steps"] if step.get("uses", "").startswith("actions/checkout@")]
    actual = set(checkout["with"]["sparse-checkout"].splitlines())
    assert {"tools/critical_split_policy.py", "tools/fast_ci_kernel_cohort.py", *REVIEWED_SPLIT_CASES} <= actual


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
    "PR_NUMBER": "42", "PR_HEAD_REF": "feature/entry",
    "PR_HEAD_REPOSITORY_ID": "211", "GITHUB_REPOSITORY_ID": "211",
}
BROWSER_WORKFLOWS = {
    "prealpha-full-simulation-boundary-targets-browser.yml": 385328447,
    "prealpha-saved-player-replay-browser.yml": 381113573,
    "edition-entry-timing.yml": 402609139,
    "claude-native-readers-acceptance.yml": 417659577,
    "gen2-managed-viewer-browser.yml": 459068717,
}
BROWSER_CASES = {
    "browser_boundary": (
        "prealpha-full-simulation-boundary-targets-browser.yml",
        "Canonical BEFORE final / AFTER closure / closed page / CS-EN / frozen evidence",
        "Native exact targets, closed page and immutable evidence in Chromium",
    ),
    "browser_replay": (
        "prealpha-saved-player-replay-browser.yml", "Real saved tournament replay after restart",
        "Real browser tournament Save, replay and backend restart",
    ),
    "browser_entry": (
        "edition-entry-timing.yml", "Entry timing / real Chromium CS EN Save restart",
        "Actual server Preview, lost Confirm reply, exact retry, explicit Save and physical reopen",
    ),
    "browser_managed_viewer": (
        "gen2-managed-viewer-browser.yml",
        "Native L5 / Saved lineage and real Chromium",
        "Saved lineage, restart, Restore, exact public player and language in real Chromium",
    ),
    **{
        flag: ("claude-native-readers-acceptance.yml", f"Native readers / real Chromium / {script}",
               "Exercise the actual Admin page in CS and EN")
        for flag, script in (("browser_career", "player_career"),
                             ("browser_archive", "season_archive"), ("browser_follow", "follow_alerts"))
    },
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
        "PR_NUMBER": "${{ github.event.pull_request.number }}",
        "PR_HEAD_REPOSITORY_ID": "${{ github.event.pull_request.head.repo.id }}",
        "PR_HEAD_REF": "${{ github.head_ref }}",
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
    flags["paths_complete"] = "true"
    flags["paths_classified"] = "true"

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


def run_final(ci, jobs, *, artifact=None, artifact_error="0", browser=None, after_browser_response=None,
              **identity):
    check = ci["jobs"][FINAL_ID]["steps"][0]["run"]
    with TemporaryDirectory() as commands:
        gh = Path(commands) / "gh"
        browser_mock = Path(commands) / "browser.json"
        browser_mock.write_text(json.dumps(browser or {}))
        gh.write_text(f"#!{sys.executable}\n" + """
import json, os, sys
from pathlib import Path

prefix = "repos/test/project/"
if len(sys.argv) != 3 or sys.argv[1] != "api" or not sys.argv[2].startswith(prefix):
    sys.exit(11)
key = sys.argv[2].removeprefix(prefix)
if key == "actions/artifacts/4521":
    if int(os.environ["GITHUB_ARTIFACT_ERROR"]):
        sys.exit(int(os.environ["GITHUB_ARTIFACT_ERROR"]))
    print(os.environ["GITHUB_ARTIFACT_RESPONSE"])
else:
    path = Path(os.environ["GITHUB_BROWSER_MOCK"])
    mock = json.loads(path.read_text())
    if key not in mock:
        sys.exit(11)
    value = mock[key]
    if isinstance(value, list):
        value = value.pop(0)
    mock.update(json.loads(os.environ["BROWSER_AFTER_RESPONSE"]).get(key, {}))
    path.write_text(json.dumps(mock))
    print(json.dumps(value))
""")
        gh.chmod(0o700)
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", check],
            env={
                "PATH": commands + os.pathsep + os.environ["PATH"], "JOB_RESULTS": json.dumps(jobs),
                "GITHUB_ARTIFACT_RESPONSE": json.dumps(verified_artifact() if artifact is None else artifact),
                "GITHUB_ARTIFACT_ERROR": artifact_error, "GITHUB_REPOSITORY": "test/project",
                "GITHUB_BROWSER_MOCK": str(browser_mock),
                "BROWSER_AFTER_RESPONSE": json.dumps(after_browser_response or {}),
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



def owned_run(workflow, *, run_id=21, run_number=88, attempt=1, **change):
    return {
        "path": f".github/workflows/{workflow}", "event": "pull_request",
        "head_sha": RUN_IDENTITY["HEAD_SHA"], "pull_requests": [{"number": 42}],
        "head_repository": {"id": int(RUN_IDENTITY["PR_HEAD_REPOSITORY_ID"])},
        "head_branch": RUN_IDENTITY["PR_HEAD_REF"],
        "id": run_id, "workflow_id": BROWSER_WORKFLOWS[workflow], "run_number": run_number,
        "run_attempt": attempt, "status": "completed", "conclusion": "success", **change,
    }


def owned_job(flag, *, run_id=21, attempt=1, **change):
    _, job, command = BROWSER_CASES[flag]
    job_id = 221 + 100 * tuple(BROWSER_CASES).index(flag) + attempt
    artifact_id = 5000 + job_id
    proof = (f"Fast CI browser proof v2 {RUN_IDENTITY['PR_NUMBER']}:{RUN_IDENTITY['GITHUB_SHA']}:"
             f"{RUN_IDENTITY['BASE_SHA']}:{attempt}:{artifact_id}:{artifact_id:064x}")
    return {
        "id": job_id, "run_id": run_id, "run_attempt": attempt, "head_sha": RUN_IDENTITY["HEAD_SHA"],
        "name": job, "status": "completed", "conclusion": "success",
        "steps": [
            {"name": command, "status": "completed", "conclusion": "success", "number": 6},
            {"name": proof, "status": "completed", "conclusion": "success", "number": 9},
        ],
        **change,
    }


def browser_archive(job):
    flag, = [name for name, (_, scheduled, _) in BROWSER_CASES.items() if scheduled == job["name"]]
    owner = job["run_id"]
    attempt = job["run_attempt"]
    name = {
        "browser_boundary": f"full-simulation-boundary-targets-{owner}",
        "browser_replay": f"saved-player-replay-browser-{owner}",
        "browser_entry": "edition-entry-timing-browser",
        "browser_career": f"native-reader-player_career-{owner}",
        "browser_archive": f"native-reader-season_archive-{owner}",
        "browser_follow": f"native-reader-follow_alerts-{owner}",
        "browser_managed_viewer": f"gen2-managed-viewer-evidence-{owner}",
    }[flag]
    artifact_id = 5000 + job["id"]
    return {
        "id": artifact_id, "name": name + (f"-attempt-{attempt}" if attempt > 1 else ""),
        "size_in_bytes": 100, "expired": False, "digest": f"sha256:{artifact_id:064x}",
        "workflow_run": {"id": owner, "head_sha": job["head_sha"]},
    }


def browser_mock(workflow, runs, jobs, *, run_id=21):
    archives = [browser_archive(job) for job in jobs]
    return {
        f"actions/workflows/{workflow}/runs?event=pull_request&head_sha={RUN_IDENTITY['HEAD_SHA']}&per_page=30":
            {"total_count": len(runs), "workflow_runs": runs},
        f"actions/runs/{run_id}/jobs?filter=all&per_page=100": {"total_count": len(jobs), "jobs": jobs},
        **{f"actions/artifacts/{archive['id']}": archive for archive in archives},
    }


def needs_browser(ci, flag, scope="empty"):
    result = final_results(ci, scope)
    result["changes"]["outputs"][flag] = "true"
    return result


@pytest.mark.parametrize("flag", BROWSER_CASES)
@pytest.mark.parametrize("scope", ["empty", "mixed"])
def test_delegated_browser_needs_exact_latest_workflow_job_and_merge(ci, flag, scope):
    workflow, *_ = BROWSER_CASES[flag]
    unrelated = owned_run(workflow, run_id=900, run_number=100, pull_requests=[{"number": 43}])
    unidentified_old = owned_run(workflow, run_id=20, run_number=87, pull_requests=[])
    browser = browser_mock(workflow, [unrelated, owned_run(workflow), unidentified_old], [owned_job(flag)])
    jobs = needs_browser(ci, flag, scope)
    proc = run_final(ci, jobs, browser=browser)
    assert proc.returncode == 0, proc.stderr
    assert run_final(ci, jobs).returncode == 1


@pytest.mark.parametrize("change", [
    {"status": "queued"}, {"status": "in_progress"}, {"conclusion": "cancelled"},
    {"conclusion": "failure"}, {"conclusion": "skipped"}, {"pull_requests": []},
    {"event": "workflow_dispatch"}, {"path": ".github/workflows/lookalike.yml"},
    {"head_sha": "f" * 40}, {"workflow_id": 777},
])
@pytest.mark.parametrize("flag", ["browser_entry", "browser_managed_viewer"])
def test_bad_newer_owner_run_never_falls_back_to_an_older_green(ci, change, flag):
    workflow, *_ = BROWSER_CASES[flag]
    newer = owned_run(workflow, run_id=22, run_number=89, **change)
    old = owned_run(workflow)
    mock = browser_mock(workflow, [old, newer], [owned_job(flag)])
    assert run_final(ci, needs_browser(ci, flag), browser=mock).returncode == 1


@pytest.mark.parametrize("damage", ["workflow-page", "jobs-page", "conclusion", "command", "proof", "phase",
                                    "checkout", "base", "pr", "attempt", "run", "duplicate", "changed-run"])
@pytest.mark.parametrize("flag", ["browser_career", "browser_managed_viewer"])
def test_bad_browser_evidence_does_not_certify_an_otherwise_green_mixed_pr(ci, damage, flag):
    workflow, *_ = BROWSER_CASES[flag]
    owner = owned_run(workflow)
    job = owned_job(flag)
    mock = browser_mock(workflow, [owner], [job])
    run_query, jobs_query = tuple(mock)[:2]
    if damage in ("jobs-page", "workflow-page"):
        mock[jobs_query if damage == "jobs-page" else run_query]["total_count"] += 1
    elif damage == "conclusion":
        job["conclusion"] = "skipped"
    elif damage == "command":
        job["steps"][0]["conclusion"] = "skipped"
    elif damage == "proof":
        job["steps"].pop()
    elif damage == "phase":
        job["steps"][1]["number"] = 2
    elif damage in ("checkout", "base", "pr"):
        key = {"checkout": "GITHUB_SHA", "base": "BASE_SHA", "pr": "PR_NUMBER"}[damage]
        job["steps"][1]["name"] = job["steps"][1]["name"].replace(RUN_IDENTITY[key], "9" * len(RUN_IDENTITY[key]))
    elif damage == "attempt":
        job["run_attempt"] = 2
    elif damage == "run":
        job["run_id"] = 29
    elif damage == "duplicate":
        mock[jobs_query]["jobs"].append(deepcopy(job))
        mock[jobs_query]["total_count"] += 1
    elif damage == "changed-run":
        mock[run_query] = [deepcopy(mock[run_query]),
                           {"total_count": 1, "workflow_runs": [owned_run(workflow, attempt=2)]}]
    proc = run_final(ci, needs_browser(ci, flag, "mixed"), browser=mock)
    assert proc.returncode == 1 and "owning browser evidence" in proc.stderr


def test_partial_retry_uses_the_latest_attempt_of_each_expected_browser_job(ci):
    career, follow = "browser_career", "browser_follow"
    workflow, *_ = BROWSER_CASES[career]
    run = owned_run(workflow, attempt=2)
    old = owned_job(career, conclusion="failure")
    retried = owned_job(career, attempt=2)
    retained = owned_job(follow)
    jobs = needs_browser(ci, career)
    jobs["changes"]["outputs"][follow] = "true"
    # Two distinct selected browser contracts share one independently owned workflow.
    mock = browser_mock(workflow, [run], [old, retried, retained])
    assert run_final(ci, jobs, browser=mock).returncode == 0
    retried["conclusion"] = "cancelled"
    assert run_final(ci, jobs, browser=mock).returncode == 1
    retried["conclusion"] = "success"
    mock = browser_mock(workflow, [run], [old, retried])  # Missing follow; same reader run isn't enough.
    assert run_final(ci, jobs, browser=mock).returncode == 1


def test_incomplete_listing_cannot_certify_unselected_browser_work(ci):
    jobs = final_results(ci, "mixed")
    jobs["changes"]["outputs"]["paths_complete"] = "false"
    proc = run_final(ci, jobs)
    assert proc.returncode == 1 and "Incomplete changed-file list" in proc.stderr



@pytest.mark.parametrize("damage", ["missing", "expired", "empty", "wrong-id", "wrong-name",
                                    "wrong-digest", "wrong-run", "wrong-head", "legacy-proof"])
@pytest.mark.parametrize("flag", ["browser_entry", "browser_managed_viewer"])
def test_publication_step_alone_cannot_substitute_for_current_browser_archive(ci, damage, flag):
    workflow, *_ = BROWSER_CASES[flag]
    job = owned_job(flag, attempt=2)
    mock = browser_mock(workflow, [owned_run(workflow, attempt=2)], [job])
    path = f"actions/artifacts/{browser_archive(job)['id']}"
    if damage == "missing":
        del mock[path]
    elif damage == "legacy-proof":
        job["steps"][1]["name"] = job["steps"][1]["name"].replace("proof v2", "proof v1")
    else:
        changes = {
            "expired": {"expired": True}, "empty": {"size_in_bytes": 0}, "wrong-id": {"id": 1532},
            "wrong-name": {"name": "edition-entry-timing-browser"},
            "wrong-digest": {"digest": "sha256:" + "e" * 64},
            "wrong-run": {"workflow_run": {"id": 22, "head_sha": RUN_IDENTITY["HEAD_SHA"]}},
            "wrong-head": {"workflow_run": {"id": 21, "head_sha": "f" * 40}},
        }
        mock[path].update(changes[damage])
    proc = run_final(ci, needs_browser(ci, flag), browser=mock)
    assert proc.returncode == 1 and "owning browser evidence" in proc.stderr


def test_previous_successful_browser_attempt_with_expired_archive_is_not_reused(ci):
    career, follow = "browser_career", "browser_follow"
    workflow, *_ = BROWSER_CASES[career]
    run = owned_run(workflow, attempt=2)
    retried, retained = owned_job(career, attempt=2), owned_job(follow)
    needs = needs_browser(ci, career)
    needs["changes"]["outputs"][follow] = "true"
    mock = browser_mock(workflow, [run], [retried, retained])
    assert run_final(ci, needs, browser=mock).returncode == 0
    mock[f"actions/artifacts/{browser_archive(retained)['id']}"]["expired"] = True
    assert run_final(ci, needs, browser=mock).returncode == 1


@pytest.mark.parametrize("initial", ["absent", "pending"])
def test_short_provider_visibility_lag_can_resolve_without_a_workflow_rerun(ci, initial):
    flag = "browser_entry"
    workflow, *_ = BROWSER_CASES[flag]
    ready = owned_run(workflow)
    mock = browser_mock(workflow, [ready], [owned_job(flag)])
    key = next(iter(mock))
    old = [] if initial == "absent" else [owned_run(workflow, status="queued", conclusion=None)]
    mock[key] = [{"total_count": len(old), "workflow_runs": old}, mock[key], deepcopy(mock[key])]
    result = run_final(ci, needs_browser(ci, flag), browser=mock)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("older", [True, False])
def test_unresolved_associated_source_blocks_only_if_not_older_than_verified_run(ci, older):
    flag = "browser_entry"
    workflow, *_ = BROWSER_CASES[flag]
    unknown = owned_run(workflow, run_id=22, run_number=87 if older else 89, head_repository=None)
    mock = browser_mock(workflow, [unknown, owned_run(workflow)], [owned_job(flag)])
    result = run_final(ci, needs_browser(ci, flag), browser=mock)
    assert result.returncode == (0 if older else 1), result.stderr


def test_short_grace_never_replaces_newly_failed_latest_with_older_success(ci):
    flag = "browser_entry"
    workflow, *_ = BROWSER_CASES[flag]
    ready = owned_run(workflow)
    mock = browser_mock(workflow, [ready], [owned_job(flag)])
    key = next(iter(mock))
    latest = owned_run(workflow, run_id=22, run_number=89, status="in_progress", conclusion=None)
    failed = {**latest, "status": "completed", "conclusion": "cancelled"}
    mock[key] = [{"total_count": 2, "workflow_runs": [ready, owner]} for owner in (latest, failed)]
    result = run_final(ci, needs_browser(ci, flag), browser=mock)
    assert result.returncode == 1 and "unsuccessful" in result.stderr


@pytest.mark.parametrize("wrong", [None, "source-repo", "source-ref", "linked-other-pr", "proof-pr",
                                   "proof-checkout", "proof-base", "missing-source", "newer-unknown"])
def test_fork_without_api_pr_link_requires_exact_source_and_pr_receipt(ci, wrong):
    flag = "browser_entry"
    workflow, *_ = BROWSER_CASES[flag]
    run = owned_run(workflow, pull_requests=[], head_repository={"id": 212})
    job = owned_job(flag)
    foreign = owned_run(workflow, run_id=22, run_number=89, pull_requests=[], head_repository={"id": 213})
    if wrong == "source-repo":
        run["head_repository"]["id"] = 211
    elif wrong == "source-ref":
        run["head_branch"] = "feature/other"
    elif wrong == "linked-other-pr":
        run["pull_requests"] = [{"number": 43}]
    elif wrong == "missing-source":
        run.pop("head_repository")
    elif wrong == "newer-unknown":
        foreign["head_repository"] = None
    elif wrong is not None:
        field = {"proof-pr": "PR_NUMBER", "proof-checkout": "GITHUB_SHA", "proof-base": "BASE_SHA"}[wrong]
        old = RUN_IDENTITY[field]
        job["steps"][1]["name"] = job["steps"][1]["name"].replace(old, "9" * len(old), 1)
    mock = browser_mock(workflow, [run, foreign], [job])
    result = run_final(ci, needs_browser(ci, flag), browser=mock, PR_HEAD_REPOSITORY_ID="212")
    assert result.returncode == (0 if wrong is None else 1), result.stderr


def test_newer_unlinked_run_from_same_fork_cannot_be_bypassed_for_older_green(ci):
    flag = "browser_entry"
    workflow, *_ = BROWSER_CASES[flag]
    older = owned_run(workflow, head_repository={"id": 212})
    newer = owned_run(workflow, run_id=22, run_number=89, pull_requests=[], head_repository={"id": 212})
    newest_job = owned_job(flag, run_id=22)
    newest_job["steps"][1]["name"] = newest_job["steps"][1]["name"].replace("proof v2 42:", "proof v2 43:")
    mock = browser_mock(workflow, [older, newer], [newest_job], run_id=22)
    mock.update(browser_mock(workflow, [older, newer], [owned_job(flag)]))
    result = run_final(ci, needs_browser(ci, flag), browser=mock, PR_HEAD_REPOSITORY_ID="212")
    assert result.returncode == 1 and "exact checkout proof" in result.stderr


@pytest.mark.parametrize("missing", ["PR_HEAD_REPOSITORY_ID", "GITHUB_REPOSITORY_ID", "PR_HEAD_REF"])
def test_browser_scope_without_source_identity_does_not_pass(ci, missing):
    flag = "browser_entry"
    workflow, *_ = BROWSER_CASES[flag]
    mock = browser_mock(workflow, [owned_run(workflow)], [owned_job(flag)])
    result = run_final(ci, needs_browser(ci, flag), browser=mock, **{missing: ""})
    assert result.returncode == 1 and "Invalid current PR identity" in result.stderr


def test_second_owner_execution_can_invalidate_first_owners_proof(ci):
    entry, career = "browser_entry", "browser_career"
    entry_workflow, *_ = BROWSER_CASES[entry]
    career_workflow, *_ = BROWSER_CASES[career]
    first = owned_run(entry_workflow)
    second = owned_run(career_workflow, run_id=22)
    second_job = owned_job(career, run_id=22)
    mock = browser_mock(entry_workflow, [first], [owned_job(entry)])
    first_lookup = next(iter(mock))
    mock.update(browser_mock(career_workflow, [second], [second_job], run_id=22))
    needs = needs_browser(ci, entry)
    needs["changes"]["outputs"][career] = "true"
    assert run_final(ci, needs, browser=mock).returncode == 0
    # The first owner is retried while checking the second owner's live archive.
    raced = {"total_count": 1, "workflow_runs": [owned_run(entry_workflow, attempt=2, status="queued")]}
    second_archive = f"actions/artifacts/{browser_archive(second_job)['id']}"
    result = run_final(ci, needs, browser=mock, after_browser_response={second_archive: {first_lookup: raced}})
    assert result.returncode == 1 and "changed during proof readback" in result.stderr


def test_two_pending_owners_share_one_short_grace_instead_of_polling(ci):
    replay, entry = "browser_replay", "browser_entry"
    first_workflow, *_ = BROWSER_CASES[replay]
    second_workflow, *_ = BROWSER_CASES[entry]
    mock = {}
    for owner_id, flag, workflow in ((21, replay, first_workflow), (22, entry, second_workflow)):
        complete = owned_run(workflow, run_id=owner_id)
        response = browser_mock(workflow, [complete], [owned_job(flag, run_id=owner_id)], run_id=owner_id)
        key = next(iter(response))
        pending = {**complete, "status": "in_progress", "conclusion": None}
        response[key] = [{"total_count": 1, "workflow_runs": [pending]}, response[key], deepcopy(response[key])]
        mock.update(response)
    needs = needs_browser(ci, replay)
    needs["changes"]["outputs"][entry] = "true"
    result = run_final(ci, needs, browser=mock)
    assert result.returncode == 1 and f"{second_workflow}: Owning browser run is pending" in result.stderr


def test_managed_viewer_retry_requires_attempt_specific_archive(ci):
    flag = "browser_managed_viewer"
    workflow, *_ = BROWSER_CASES[flag]
    job = owned_job(flag, attempt=2)
    mock = browser_mock(workflow, [owned_run(workflow, attempt=2)], [job])
    assert run_final(ci, needs_browser(ci, flag, "mixed"), browser=mock).returncode == 0
    archive = mock[f"actions/artifacts/{browser_archive(job)['id']}"]
    archive["name"] = archive["name"].removesuffix("-attempt-2")
    assert run_final(ci, needs_browser(ci, flag, "mixed"), browser=mock).returncode == 1
