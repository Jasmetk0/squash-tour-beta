"""Fail-closed pure acceptance contract for the genuine browser task handoff.

The integration browser runs with production HTTP, SQLite, and actual MatchEngine.
These PR-critical tests verify the observer cannot claim handoff if task
identity/state or observed real match receipts have drifted.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


@pytest.fixture
def handoff():
    path = Path(__file__).resolve().parents[2] / "scripts" / "real_hybrid_full_simulation_task_browser_checks.py"
    spec = importlib.util.spec_from_file_location("hybrid_task_browser", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.assert_handoff_task_still_pending


def data():
    frozen = {
        "task_id": "task-1",
        "parent_command_id": "full-parent",
        "run_id": "run",
        "branch_id": "branch",
        "revision": 3,
        "original_schedule_fingerprint": "a" * 64,
        "original_replay_count": 0,
        "checkpoint": "group_phase_review_required",
    }
    task = {
        "run_id": "run",
        "branch_id": "branch",
        "original_command": {"run_id": "run", "branch_id": "branch", "command_id": "full-parent"},
        "task_id": "task-1",
        "parent_command_id": "full-parent",
        "state": "awaiting_operator",
        "checkpoint": "group_phase_review_required",
        "revision": 3,
        "needs_operator_action": True,
        "error": None,
    }
    matches = [{"match_id": "group-1"}, {"match_id": "group-2"}, {"match_id": "hybrid-final"}]
    return frozen, task, matches


@pytest.mark.pr_critical
def test_handoff_requires_same_pending_original_parent_and_three_unique_receipts(tmp_path, handoff):
    frozen, task, matches = data()
    observations = []

    def request(method, path, *args, **kwargs):
        observations.append((method, path))
        if method != "GET" or path not in (TASK, REPLAYS):
            pytest.fail(f"Unexpected handoff request {method} {path}")
        if path == TASK:
            return {"tasks": [task]}
        return {"matches": matches}

    result = handoff(request=request, simulation_scope="/scope", frozen=frozen, artifacts=tmp_path)
    assert result["real_committed_match_count"] == 3
    assert result["task_remained_awaiting_operator"] is True
    assert result["automatic_task_resume"] is False
    assert result["automatic_knockout_approval"] is False
    assert json.loads((tmp_path / "hybrid-task-after-real-knockout.json").read_text()) == result
    assert all(method == "GET" for method, _ in observations)


@pytest.mark.pr_critical
@pytest.mark.parametrize("alter_task,alter_matches", [
    ({"task_id": "foreign"}, {}),
    ({"parent_command_id": "foreign"}, {}),
    ({"state": "active"}, {}),
    ({"checkpoint": "other"}, {}),
    ({"revision": 4}, {}),
    ({"needs_operator_action": False}, {}),
    ({"error": "worker failed"}, {}),
    ({}, {"matches": [{"match_id": "group-1"}, {"match_id": "group-1"}, {"match_id": "hybrid-final"}]}),
    ({}, {"matches": [{"match_id": "group-1"}, {"match_id": "hybrid-final"}]}),
])
def test_handoff_rejects_identity_drift_or_unproven_match_history(
    tmp_path, handoff, alter_task, alter_matches
):
    frozen, task, matches = data()
    task.update(alter_task)
    matches = alter_matches.get("matches", matches)

    operations = []

    def request(method, path, *args, **kwargs):
        operations.append((method, path))
        if method != "GET" or path not in (TASK, REPLAYS):
            pytest.fail(f"Unexpected handoff request {method} {path}")
        if path == TASK:
            return {"tasks": [task]}
        return {"matches": matches}

    with pytest.raises(AssertionError):
        handoff(request=request, simulation_scope="/scope", frozen=frozen, artifacts=tmp_path)
    paths = [TASK] if alter_task else [TASK, REPLAYS]
    assert operations == [("GET", path) for path in paths]
    assert not (tmp_path / "hybrid-task-after-real-knockout.json").exists()


@pytest.fixture
def resume():
    """Load the actual browser contract without requiring Playwright to import."""
    path = Path(__file__).resolve().parents[2] / "scripts" / "real_hybrid_full_simulation_task_browser_checks.py"
    spec = importlib.util.spec_from_file_location("hybrid_task_resume_browser", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.resume_real_hybrid_task_at_explicit_week_two_target


TASK = "/scope/full-simulation/tasks/task-1"
POSITION = "/scope/position"
REPLAYS = "/scope/match-replays?limit=50"
PREVIEW = "/scope/save/preview"
RANKING = "/viewer/runs/run/rankings/current"
TARGET = "/scope/full-simulation/target"
READS = [("GET", path) for path in (TASK, POSITION, REPLAYS, PREVIEW, RANKING)]


def _inputs():
    frozen, task, matches = data()
    return frozen, {
        TASK: {"tasks": [task]},
        POSITION: {"current_week": {"season_index": 0, "week": 2}},
        REPLAYS: {"matches": matches},
        PREVIEW: {"run_id": "run", "branch_id": "branch", "saved_head_revision_id": "head", "draft_version": 7},
        RANKING: {"week_ordinal": 1},
    }


def _corrupt(wrong, frozen, responses):
    task = responses[TASK]["tasks"][0]
    matches = responses[REPLAYS]["matches"]
    changes = {
        "task_state": lambda: task.update(state="failed"),
        "task_checkpoint": lambda: task.update(checkpoint="week_preparation_required"),
        "task_id": lambda: task.update(task_id="another-task"),
        "parent_command_id": lambda: task.update(parent_command_id="another-full-parent"),
        "task_revision": lambda: task.update(revision=task["revision"] + 1),
        "week_not_published": lambda: responses[POSITION]["current_week"].update(week=1),
        "missing_match": lambda: matches.pop(),
        "duplicate_match": lambda: matches[2].update(match_id=matches[0]["match_id"]),
        "missing_task": lambda: responses[TASK]["tasks"].clear(),
        "multiple_tasks": lambda: responses[TASK]["tasks"].append(dict(task)),
        "missing_id": lambda: task.pop("task_id"),
        "task_run": lambda: task.update(run_id="other"),
        "task_branch": lambda: task.update(branch_id="other"),
        "command": lambda: task["original_command"].update(command_id="foreign"),
        "command_run": lambda: task["original_command"].update(run_id="foreign"),
        "command_branch": lambda: task["original_command"].update(branch_id="foreign"),
        "operator": lambda: task.update(needs_operator_action=False),
        "operator_type": lambda: task.update(needs_operator_action=1),
        "task_error": lambda: task.update(error="failed"),
        "frozen_revision_type": lambda: frozen.update(revision=3.0),
        "revision_type": lambda: task.update(revision=3.0),
        "frozen_checkpoint": lambda: frozen.update(checkpoint="wrong"),
        "season_type": lambda: responses[POSITION]["current_week"].update(season_index=False),
        "blank_match": lambda: matches[1].update(match_id="  "),
        "empty_match": lambda: matches[1].update(match_id=""),
        "unbound_head": lambda: responses[PREVIEW].update(saved_head_revision_id=None),
        "blank_head": lambda: responses[PREVIEW].update(saved_head_revision_id="  "),
        "draft_type": lambda: responses[PREVIEW].update(draft_version=True),
        "save_run": lambda: responses[PREVIEW].update(run_id="wrong"),
        "save_branch": lambda: responses[PREVIEW].update(branch_id="wrong"),
    }
    changes[wrong]()


REJECTIONS = {
    # Preserve the eight original parameter identities.
    "task_state": (1, "task state"),
    "task_checkpoint": (1, "checkpoint"),
    "task_id": (1, "task ID differs"),
    "parent_command_id": (1, "parent command"),
    "task_revision": (1, "task revision"),
    "week_not_published": (2, "Week 2 not published"),
    "missing_match": (3, "match count"),
    "duplicate_match": (3, "duplicate match"),
    "missing_task": (1, "exactly one task"),
    "multiple_tasks": (1, "exactly one task"),
    "missing_id": (1, "task ID differs"),
    "task_run": (1, "task scope"),
    "task_branch": (1, "task scope"),
    "command": (1, "original command"),
    "command_run": (1, "command scope"),
    "command_branch": (1, "command scope"),
    "operator": (1, "operator action"),
    "operator_type": (1, "operator action"),
    "task_error": (1, "task error"),
    "frozen_revision_type": (1, "frozen revision"),
    "revision_type": (1, "task revision"),
    "frozen_checkpoint": (1, "checkpoint"),
    "season_type": (2, "week type"),
    "blank_match": (3, "missing match"),
    "empty_match": (3, "missing match"),
    "unbound_head": (4, "missing Saved HEAD"),
    "blank_head": (4, "missing Saved HEAD"),
    "draft_type": (4, "invalid draft version"),
    "save_run": (4, "save scope"),
    "save_branch": (4, "save scope"),
}


@pytest.mark.pr_critical
@pytest.mark.parametrize("wrong", list(REJECTIONS))
def test_original_hybrid_task_resume_never_approves_invalid_external_state(tmp_path, resume, wrong):
    """Only the observer's own guard may satisfy the expected rejection."""
    frozen, responses = _inputs()
    _corrupt(wrong, frozen, responses)
    count, signal = REJECTIONS[wrong]
    operations = []

    def request(method, path, *args, **kwargs):
        operations.append((method, path))
        if method != "GET" or path not in responses:
            pytest.fail(f"Unexpected operation before guard {method} {path}")
        return responses[path]

    with pytest.raises(AssertionError, match=signal):
        resume(
            request=request, page=None, run_url="http://host/admin/runs/run",
            simulation_scope="/scope", frozen=frozen, artifacts=tmp_path,
        )
    assert operations == READS[:count]
    assert not (tmp_path / "real-hybrid-original-task-terminal.json").exists()


@pytest.mark.pr_critical
def test_valid_week_two_reaches_the_reviewed_target_only_after_five_reads(tmp_path, resume):
    frozen, responses = _inputs()
    operations = []
    writes = []

    class TargetRequested(Exception):
        """Stop the observer test at the first write. The browser exercises the complete path."""

    def request(method, path, body=None):
        operations.append((method, path))
        if method == "GET":
            return responses[path]
        writes.append(body)
        raise TargetRequested

    with pytest.raises(TargetRequested):
        resume(
            request=request, page=None, run_url="http://host/admin/runs/run",
            simulation_scope="/scope", frozen=frozen, artifacts=tmp_path,
        )
    assert operations == [*READS, ("POST", TARGET)]
    [command] = writes
    assert command["target_command_id"] == frozen["parent_command_id"]
    assert command["target_week"] == responses[POSITION]["current_week"]
    assert not (tmp_path / "real-hybrid-original-task-terminal.json").exists()
