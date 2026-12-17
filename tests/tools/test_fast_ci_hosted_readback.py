"""GitHub envelope-shaped fixtures; never contacts GitHub or runs Actions."""

import json
import subprocess
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from tools.verify_fast_ci_hosted_readback import (
    BACKEND,
    CASES,
    DOCS,
    FINAL,
    FRESHNESS,
    FRONTEND,
    SCOPE,
    Pins,
    verify,
)

pytestmark = pytest.mark.pr_critical
PIN = Pins("owner/project", 12, 14, 16, 18, 2, "a" * 40, "b" * 40, "c" * 40, "buuk", "docs-positive")
ROOT = Path(__file__).resolve().parents[2]


def step(name, number, outcome="success"):
    return {"name": name, "number": number, "status": "completed", "conclusion": outcome}


def fixture(case):
    pins = replace(PIN, case=case)
    fresh_base = "d" * 40 if case == "stale-base" else pins.base
    frontend = case.startswith("frontend-")
    final_result = "success"
    if case == "cancelled":
        final_result = "cancelled"
    elif case in ("stale-base", "frontend-failure"):
        final_result = "failure"
    jobs = [
        {"id": 100 + i, "name": name, "status": "completed", "head_sha": pins.head, "run_id": pins.run,
         "run_attempt": pins.attempt, "conclusion": ("success" if i == 0 else "skipped"), "steps": []}
        for i, name in enumerate((SCOPE, DOCS, FRONTEND, *BACKEND, "Backend critical shard", FINAL))
    ]
    jobs[0]["steps"] = [step(FRESHNESS, 1), step("Validate Fast CI change detection", 2)]
    jobs[1]["conclusion"] = "skipped" if frontend else "success"
    jobs[1]["steps"] = [step("Docs-only change detected", 1)]
    jobs[2]["conclusion"] = ("failure" if case == "frontend-failure" else "success") if frontend else "skipped"
    jobs[2]["steps"] = [step(name, i) for i, name in enumerate((
        "Run frontend tests changed by this PR", "Run web build", "Reject stale frontend evidence",
        "Reject test writes to tracked files",
    ), 1)]
    if case == "frontend-failure":
        jobs[2]["steps"][0]["conclusion"] = "failure"
    jobs[-1].update({
        "check_run_url": f"https://api.github.com/repos/{pins.repo}/check-runs/84", "conclusion": final_result,
        "steps": [step("Require each applicable Fast CI result", 1), step(
            FRESHNESS, 2, "failure" if case == "stale-base" else "success"
        )],
    })
    return pins, {
        "run": {"id": pins.run, "run_attempt": pins.attempt, "workflow_id": pins.workflow, "head_sha": pins.head,
                "event": "pull_request", "path": ".github/workflows/ci.yml", "name": "Fast CI", "status": "completed",
                "conclusion": final_result, "repository": {"full_name": pins.repo}, "check_suite_id": 88,
                "pull_requests": [{"number": pins.pr}]},
        "jobs": {"total_count": len(jobs), "jobs": jobs},
        "merge_commit": {"sha": pins.merge, "parents": [{"sha": pins.base}, {"sha": pins.head}]},
        "pr": {"number": pins.pr, "state": "open", "head": {"sha": pins.head, "repo": {"full_name": pins.repo}},
               "base": {"sha": fresh_base, "ref": pins.base_ref, "repo": {"full_name": pins.repo}}},
        "live_base_ref": {"ref": f"refs/heads/{pins.base_ref}", "object": {"sha": fresh_base}},
        "checks": {"total_count": 1, "check_runs": [{"id": 84, "name": FINAL, "head_sha": pins.merge,
                  "status": "completed", "conclusion": final_result, "app": {"id": pins.app},
                  "check_suite": {"id": 88}}]},
    }


def test_names_match_the_exact_unmodified_workflow():
    jobs = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
    assert {job.get("name", key) for key, job in jobs.items()} == {
        FINAL, FRONTEND, DOCS, SCOPE, *BACKEND, "Backend critical shard ${{ matrix.partition }}",
    }
    assert {step.get("name") for step in jobs["fast-ci-final"]["steps"]} >= {
        "Require each applicable Fast CI result", FRESHNESS,
    }


@pytest.mark.parametrize("case", CASES)
def test_supported_drill_paths(case):
    pins, record = fixture(case)
    verdict = verify(record, pins)
    assert verdict["case"] == case and verdict["check_id"] == 84
    assert (verdict["conclusion"] == "success") == case.endswith("-positive")
    assert verdict["check_commit"] == pins.merge


def test_pr_head_attachment_is_reported_as_distinct_from_merge_sha():
    pins, record = fixture("docs-positive")
    record["checks"]["check_runs"][0]["head_sha"] = pins.head
    verdict = verify(record, pins)
    assert verdict["check_commit"] == pins.head
    assert verdict["merge_commit"] == pins.merge


@pytest.mark.parametrize("path,value,reason", [
    (("run", "run_attempt"), 1, "Wrong workflow run run_attempt"),
    (("run", "run_attempt"), True, "Wrong workflow run run_attempt"),
    (("run", "event"), "workflow_dispatch", "Wrong workflow run event"),
    (("run", "workflow_id"), 15, "Wrong workflow run workflow_id"),
    (("run", "path"), ".github/workflows/other.yml", "Wrong workflow run path"),
    (("run", "pull_requests"), [{"number": 99}], "Run linked to wrong PR"),
    (("merge_commit", "parents"), [{"sha": PIN.head}, {"sha": PIN.base}], "ordered base/head"),
    (("pr", "base", "repo", "full_name"), "owner/fork", "same-repository"),
    (("pr", "head", "sha"), "d" * 40, "PR head moved"),
    (("live_base_ref", "object", "sha"), "d" * 40, "base and branch ref disagree"),
    (("jobs", "total_count"), 0, "Incomplete jobs"),
    (("jobs", "jobs", 0, "run_attempt"), 1, "Job from wrong attempt"),
    (("jobs", "jobs", 0, "run_id"), 20, "Job from wrong workflow run"),
    (("jobs", "jobs", 3, "conclusion"), "success", "Non-cheap backend job"),
    (("jobs", "jobs", 7, "conclusion"), "success", "Non-cheap backend job"),
    (("jobs", "jobs", 8, "check_run_url"), "https://api.github.com/repos/owner/project/check-runs/87",
     "exact Actions job"),
    (("checks", "check_runs", 0, "name"), "Fast CI Final (different)", "exact-name"),
    (("checks", "check_runs", 0, "head_sha"), "d" * 40, "unrelated commit"),
    (("checks", "check_runs", 0, "status"), "queued", "Named check is not completed"),
    (("checks", "check_runs", 0, "check_suite", "id"), 99, "not in this workflow"),
    (("checks", "check_runs", 0, "app", "id"), 99, "Untrusted check App"),
    (("checks", "check_runs", 0, "conclusion"), "neutral", "disagrees with Actions job"),
])
def test_mismatched_hosted_metadata_never_counts(path, value, reason):
    pins, record = fixture("docs-positive")
    cursor = record
    for bit in path[:-1]:
        cursor = cursor[bit]
    cursor[path[-1]] = value
    with pytest.raises(ValueError, match=reason):
        verify(record, pins)


def test_same_named_check_from_second_provider_cannot_be_ignored():
    pins, record = fixture("docs-positive")
    data = record["checks"]
    data["check_runs"].append(deepcopy(data["check_runs"][0]))
    data["total_count"] += 1
    with pytest.raises(ValueError, match="ambiguous"):
        verify(record, pins)


def test_green_frontend_build_without_successful_test_step_is_not_enough():
    pins, record = fixture("frontend-positive")
    record["jobs"]["jobs"][2]["steps"][0]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="Failed or misordered step"):
        verify(record, pins)


@pytest.mark.parametrize("conclusion", ["success", "skipped", "neutral"])
def test_cancellation_requires_a_blocking_final_check(conclusion):
    pins, record = fixture("cancelled")
    record["jobs"]["jobs"][-1]["conclusion"] = conclusion
    record["checks"]["check_runs"][0]["conclusion"] = conclusion
    with pytest.raises(ValueError, match="blocking Final check"):
        verify(record, pins)


def test_stale_drill_needs_actual_base_move_and_named_guard_failure():
    pins, record = fixture("stale-base")
    old = deepcopy(record)
    old["live_base_ref"]["object"]["sha"] = old["pr"]["base"]["sha"] = pins.base
    with pytest.raises(ValueError, match="did not actually move base"):
        verify(old, pins)
    record["jobs"]["jobs"][-1]["steps"][-1]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="No observed live-base guard failure"):
        verify(record, pins)


def test_cli_rejects_duplicate_fields_and_prints_hash_for_the_exact_capture(tmp_path):
    pins, record = fixture("docs-positive")
    evidence = tmp_path / "capture.json"
    args = [sys.executable, str(ROOT / "tools/verify_fast_ci_hosted_readback.py"), str(evidence)]
    for name in pins.__dataclass_fields__:
        args += ["--" + name.replace("_", "-"), str(getattr(pins, name))]
    evidence.write_text(json.dumps(record))
    result = subprocess.run(args, text=True, capture_output=True, check=True, timeout=10)
    assert len(json.loads(result.stdout)["capture_sha256"]) == 64
    evidence.write_text('{"run": {}, "run": {}}')
    result = subprocess.run(args, text=True, capture_output=True, check=False, timeout=10)
    assert result.returncode == 1 and "Duplicate JSON object key" in result.stderr
