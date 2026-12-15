"""Fail-closed pure acceptance contract for the genuine browser task handoff.

The integration browser runs with production HTTP, SQLite, and actual MatchEngine.
These PR-critical tests verify the observer cannot claim handoff if task
identity/state or observed real match receipts have drifted.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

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
        "original_final_week": {"season_index": 1, "week": 61},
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


def _observer():
    """Load the actual browser contract without requiring Playwright to import."""
    path = Path(__file__).resolve().parents[2] / "scripts" / "real_hybrid_full_simulation_task_browser_checks.py"
    spec = importlib.util.spec_from_file_location("hybrid_task_resume_browser", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def resume():
    return _observer().resume_real_hybrid_task_at_explicit_week_two_target


TASK = "/scope/full-simulation/tasks/task-1"
POSITION = "/scope/position"
REPLAYS = "/scope/match-replays?limit=50"
PREVIEW = "/scope/save/preview"
RANKING = "/viewer/runs/run/rankings/current"
TARGET = "/scope/full-simulation/target"
READS = [("GET", path) for path in (TASK, POSITION, REPLAYS, PREVIEW, RANKING)]


def _inputs():
    frozen, task, matches = data()
    for match, pair in zip(matches, (("a", "b"), ("c", "d"), ("a", "c")), strict=True):
        match["winner_player_id"], match["loser_player_id"] = pair
    scope = {"run_id": "run", "branch_id": "branch"}
    ranking = {"week_ordinal": 1, "season_index": 0, "week": 2, "snapshot_fingerprint": "a" * 64}
    prior = {"ranking": deepcopy(ranking), "saved_head": "head", "matches": deepcopy(matches)}
    return frozen, prior, {
        TASK: {"tasks": [task]},
        POSITION: {**scope, "current_week": {"season_index": 0, "week": 2}},
        REPLAYS: {**scope, "matches": matches},
        PREVIEW: {**scope, "saved_head_revision_id": "head", "draft_version": 7},
        RANKING: ranking,
    }


def _zero_revision(frozen, task):
    frozen["revision"] = task["revision"] = 0


def _corrupt(wrong, frozen, responses):
    task = responses[TASK]["tasks"][0]
    matches = responses[REPLAYS]["matches"]
    changes = {
        "zero_revision": lambda: _zero_revision(frozen, task),
        "position_run": lambda: responses[POSITION].update(run_id="foreign"),
        "position_branch": lambda: responses[POSITION].update(branch_id="foreign"),
        "replay_run": lambda: responses[REPLAYS].update(run_id="foreign"),
        "replay_branch": lambda: responses[REPLAYS].update(branch_id="foreign"),
        "replaced_match": lambda: matches[0].update(match_id="other"),
        "replaced_winner": lambda: matches[0].update(winner_player_id="d"),
        "replaced_loser": lambda: matches[2].update(loser_player_id="b"),
        "extra_match": lambda: matches.append(dict(matches[2])),
        "different_head": lambda: responses[PREVIEW].update(saved_head_revision_id="other"),
        "old_ranking": lambda: responses[RANKING].update(week_ordinal=0),
        "boolean_ordinal": lambda: responses[RANKING].update(week_ordinal=True),
        "ranking_digest": lambda: responses[RANKING].update(snapshot_fingerprint="b" * 64),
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
    "zero_revision": (1, "task revision"),
    "position_run": (2, "response Run"),
    "position_branch": (2, "response Branch"),
    "replay_run": (3, "response Run"),
    "replay_branch": (3, "response Branch"),
    "replaced_match": (3, "archived outcomes"),
    "replaced_winner": (3, "archived outcomes"),
    "replaced_loser": (3, "archived outcomes"),
    "extra_match": (3, "match count"),
    "different_head": (4, "unexpected Saved HEAD"),
    "old_ranking": (5, "wrong ranking week"),
    "boolean_ordinal": (5, "wrong ranking week"),
    "ranking_digest": (5, "published ranking differs"),
}


@pytest.mark.pr_critical
@pytest.mark.parametrize("wrong", list(REJECTIONS))
def test_original_hybrid_task_resume_never_approves_invalid_external_state(tmp_path, resume, wrong):
    """Only the observer's own guard may satisfy the expected rejection."""
    frozen, reviewed, responses = _inputs()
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
            simulation_scope="/scope", frozen=frozen, reviewed=reviewed, artifacts=tmp_path,
        )
    assert operations == READS[:count]
    assert not (tmp_path / "real-hybrid-original-task-terminal.json").exists()


@pytest.mark.pr_critical
def test_valid_week_two_reaches_the_reviewed_target_only_after_five_reads(tmp_path, resume):
    frozen, reviewed, responses = _inputs()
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
            simulation_scope="/scope", frozen=frozen, reviewed=reviewed, artifacts=tmp_path,
        )
    assert operations == [*READS, ("POST", TARGET)]
    [command] = writes
    assert command["target_command_id"] == frozen["parent_command_id"]
    assert command["target_week"] == responses[POSITION]["current_week"]
    assert not (tmp_path / "real-hybrid-original-task-terminal.json").exists()


def _approval(replayed):
    week = {"season_index": 0, "week": 2}
    return {
        "schema_version": "authoritative_full_simulation_target_result.v1",
        "run_id": "run",
        "branch_id": "branch",
        "target_command_id": "full-parent",
        "control_command_id": "real-hybrid-task-reviewed-target-week2",
        "requested_target_week": dict(week),
        "requested_relative_target": None,
        "resolved_from_week": dict(week),
        "effective_target_week": dict(week),
        "original_final_week": {"season_index": 1, "week": 61},
        "applied_revision": 1,
        "target_revision": 1,
        "committed_child_work_persists": True,
        "replayed": replayed,
    }


class FirstPostApprovalRead(Exception):
    """The live browser follows this point through review and terminal publication."""


def _reach_receipts(resume, tmp_path, replies, operations):
    frozen, reviewed, responses = _inputs()
    commands = []

    def approve(body):
        commands.append(deepcopy(body))
        if len(commands) > 2 or commands[-1] != commands[0]:
            pytest.fail("The target retry must repeat the same request exactly once")
        return replies[len(commands) - 1]

    def request(method, path, body=None):
        operations.append((method, path))
        if (method, path) == ("POST", TARGET):
            return approve(body)
        if (method, path) == ("GET", REPLAYS) and len(commands) == 2:
            raise FirstPostApprovalRead
        if commands:
            pytest.fail(f"Unexpected operation after target review {method} {path}")
        if method != "GET" or path not in responses:
            pytest.fail(f"Unexpected operation during target review {method} {path}")
        return responses[path]

    resume(
        request=request, page=None, run_url="http://host/admin/runs/run",
        simulation_scope="/scope", frozen=frozen, reviewed=reviewed, artifacts=tmp_path,
    )


@pytest.mark.pr_critical
def test_same_receipt_admits_the_next_read_only_after_the_retry(tmp_path, resume):
    operations = []
    replies = [_approval(False), _approval(True)]
    with pytest.raises(FirstPostApprovalRead):
        _reach_receipts(resume, tmp_path, replies, operations)
    assert operations == [*READS, ("POST", TARGET), ("POST", TARGET), ("GET", REPLAYS)]
    assert not (tmp_path / "real-hybrid-original-task-terminal.json").exists()


@pytest.mark.pr_critical
@pytest.mark.parametrize("index, changes, signal", [
    (0, {"run_id": "other"}, "response Run"),
    (1, {"branch_id": "other"}, "response Branch"),
    (0, {"target_command_id": "other"}, "target parent"),
    (1, {"control_command_id": "other"}, "target control"),
    (0, {"replayed": True}, "target replay"),
    (1, {"replayed": 1}, "target replay"),
    (0, {"schema_version": "other"}, "target schema"),
    (1, {"committed_child_work_persists": 1}, "child work flag"),
    (0, {"requested_target_week": {"season_index": 0, "week": 3}}, "Week 2"),
    (0, {"requested_relative_target": {"weeks": 1}}, "explicit target"),
    (1, {"resolved_from_week": {"season_index": False, "week": 2}}, "week type"),
    (1, {"effective_target_week": {"season_index": 0, "week": 1}}, "Week 2"),
    (0, {"applied_revision": True}, "applied revision type"),
    (1, {"applied_revision": 2}, "target revision differs"),
    (1, {"target_revision": 1.0}, "target revision type"),
    (0, {"target_revision": 0, "applied_revision": 0}, "target revision differs"),
    (1, {"target_revision": 2, "applied_revision": 2}, "target receipt changed"),
    (1, {"original_final_week": {"season_index": True, "week": 61}}, "target receipt changed"),
])
def test_reviewed_target_and_retry_must_agree_before_the_ui(tmp_path, resume, index, changes, signal):
    operations = []
    replies = [_approval(False), _approval(True)]
    replies[index].update(changes)
    with pytest.raises(AssertionError, match=signal):
        _reach_receipts(resume, tmp_path, replies, operations)
    assert operations == READS + [("POST", TARGET)] * (index + 1)
    assert not (tmp_path / "real-hybrid-original-task-terminal.json").exists()


@pytest.mark.pr_critical
@pytest.mark.parametrize("changes, signal", [
    ({"revision": 3}, "terminal revision"),
    ({"revision": 4.0}, "terminal revision"),
    ({"error": "failed"}, "terminal task error"),
    ({"needs_operator_action": 0}, "terminal operator flag"),
    ({"current_week": {"season_index": False, "week": 2}}, "week type"),
])
def test_terminal_state_requires_real_progress_and_no_worker_error(changes, signal):
    frozen, task, _ = data()
    target = {"target_week": {"season_index": 0, "week": 2}}
    task.update(state="target_reached", revision=4, current_week=target["target_week"], needs_operator_action=False)
    observer = _observer()
    observer._check_terminal(task, frozen, target)
    with pytest.raises(AssertionError, match=signal):
        observer._check_terminal(task | changes, frozen, target)


@pytest.fixture
def tab(monkeypatch):
    """Only let the real observer advance past its browser boundary.

    The acceptance workflow owns the real DOM and screenshots. This transcript
    records the operator click so a broken data guard cannot hide behind it.
    """
    ui = Mock(spec_set=[
        "goto", "get_by_role", "get_by_label", "select_option", "locator",
        "to_have_count", "to_be_visible", "fill", "click", "to_contain_text",
        "not_to_contain_text", "screenshot", "close",
    ])
    ui.get_by_role.return_value = ui.get_by_label.return_value = ui.locator.return_value = ui
    monkeypatch.setitem(sys.modules, "playwright.sync_api", SimpleNamespace(expect=lambda subject: subject))
    return ui


def _page(tab):
    return SimpleNamespace(context=SimpleNamespace(new_page=lambda: tab))


def _history():
    return {
        "schema_version": "authoritative_full_simulation_history.v1",
        "run_id": "run",
        "branch_id": "branch",
        "items": [{
            "command_id": "full-parent",
            "status": "target_reached",
            "effective_target_week": {"season_index": 0, "week": 2},
            "target_revision": 1,
            "final_week": {"season_index": 1, "week": 61},
        }],
        "item_count": 1,
    }


HISTORY = "/scope/full-simulation/history"
TERMINAL_FILE = "real-hybrid-original-task-terminal.json"
BEFORE_CLICK = [*READS, ("POST", TARGET), ("POST", TARGET), *READS[2:]]
AFTER_CLICK = [("GET", TASK), *READS[1:], ("GET", HISTORY)]


def _scripted_resume(resume, tab, tmp_path, change, operations):
    frozen, reviewed, responses = _inputs()
    after = deepcopy(responses)
    task = after[TASK]["tasks"][0]
    task.update(state="target_reached", revision=4, checkpoint="operator_target_reached",
                current_week=deepcopy(after[POSITION]["current_week"]), needs_operator_action=False)
    after[HISTORY] = _history()
    change(after, task, after[HISTORY]["items"][0])
    writes = []

    def request(method, path, body=None):
        expected = BEFORE_CLICK + AFTER_CLICK
        index = len(operations)
        if expected[index:index + 1] != [(method, path)]:
            pytest.fail(f"Unexpected operation {index} {method} {path}")
        if tab.click.call_count != int(index >= len(BEFORE_CLICK)):
            pytest.fail("The operator click must separate target review from terminal reads")
        operations.append((method, path))
        if method == "POST":
            writes.append(deepcopy(body))
            if writes[-1] != writes[0]:
                pytest.fail("Changed target retry")
            return _approval(len(writes) == 2)
        return deepcopy((after if tab.click.called else responses)[path])

    return resume(
        request=request, page=_page(tab), run_url="http://host/admin/runs/run", simulation_scope="/scope",
        frozen=frozen, reviewed=reviewed, artifacts=tmp_path,
    )


@pytest.mark.pr_critical
def test_observer_writes_terminal_evidence_only_after_the_original_parent_returns(tmp_path, resume, tab):
    operations = []
    result = _scripted_resume(resume, tab, tmp_path, lambda *_: None, operations)
    assert operations == BEFORE_CLICK + AFTER_CLICK
    tab.locator.assert_called_once_with('li[data-task-id="task-1"]')
    tab.click.assert_called_once_with()
    tab.close.assert_called_once_with()
    assert result == json.loads((tmp_path / TERMINAL_FILE).read_bytes())
    assert result["task_id"] == "task-1" and result["parent_command_id"] == "full-parent"
    assert result["task_state"] == "target_reached"
    assert result["target_revision"] == 1 and result["real_match_receipt_count"] == 3


def _duplicate_parent(history):
    history["items"].append({**history["items"][0], "status": "pending"})
    history["item_count"] = 2


POST_CLICK_FAILURES = {
    "terminal_id": (1, "task ID differs", lambda r, t, h: t.update(task_id="other")),
    "terminal_scope": (1, "task scope differs", lambda r, t, h: t.update(branch_id="other")),
    "terminal_parent": (1, "parent command differs", lambda r, t, h: t.update(parent_command_id="other")),
    "terminal_command": (1, "original command differs", lambda r, t, h: t["original_command"].update(command_id="other")),
    "terminal_failed": (1, "terminal status", lambda r, t, h: t.update(state="failed")),
    "terminal_awaiting": (1, "terminal status", lambda r, t, h: t.update(state="awaiting_operator")),
    "terminal_stale": (1, "terminal revision", lambda r, t, h: t.update(revision=3)),
    "terminal_float": (1, "terminal revision", lambda r, t, h: t.update(revision=4.0)),
    "terminal_error": (1, "terminal task error", lambda r, t, h: t.update(error="failed")),
    "terminal_flag": (1, "terminal operator flag", lambda r, t, h: t.update(needs_operator_action=0)),
    "terminal_week": (1, "week type", lambda r, t, h: t["current_week"].update(season_index=False)),
    "late_position": (2, "Week 2", lambda r, t, h: r[POSITION]["current_week"].update(week=1)),
    "late_result": (3, "terminal match", lambda r, t, h: r[REPLAYS]["matches"][2].update(loser_player_id="b")),
    "late_head": (4, "terminal Save", lambda r, t, h: r[PREVIEW].update(saved_head_revision_id="other")),
    "late_draft": (4, "terminal Save", lambda r, t, h: r[PREVIEW].update(draft_version=8)),
    "late_ranking": (5, "terminal ranking", lambda r, t, h: r[RANKING].update(week_ordinal=True)),
    "history_scope": (6, "response Branch", lambda r, t, h: r[HISTORY].update(branch_id="other")),
    "history_schema": (6, "history schema", lambda r, t, h: r[HISTORY].update(schema_version="other")),
    "history_count": (6, "history count", lambda r, t, h: r[HISTORY].update(item_count=True)),
    "history_duplicate": (6, "history parent", lambda r, t, h: _duplicate_parent(r[HISTORY])),
    "history_parent": (6, "history parent", lambda r, t, h: h.update(command_id="other")),
    "history_status": (6, "history status", lambda r, t, h: h.update(status="pending")),
    "history_revision": (6, "history target revision", lambda r, t, h: h.update(target_revision=True)),
    "history_horizon": (6, "history final week", lambda r, t, h: h["final_week"].update(week=60)),
    "history_target": (6, "history target differs", lambda r, t, h: h["effective_target_week"].update(week=3)),
}


@pytest.mark.pr_critical
@pytest.mark.parametrize("fault", list(POST_CLICK_FAILURES))
def test_late_drift_prevents_terminal_evidence_even_after_operator_click(tmp_path, resume, tab, fault):
    operations = []
    count, signal, change = POST_CLICK_FAILURES[fault]
    with pytest.raises(AssertionError, match=signal):
        _scripted_resume(resume, tab, tmp_path, change, operations)
    assert operations == BEFORE_CLICK + AFTER_CLICK[:count]
    tab.click.assert_called_once_with()
    tab.close.assert_called_once_with()
    assert not (tmp_path / TERMINAL_FILE).exists()


@pytest.mark.pr_critical
@pytest.mark.parametrize("season, week", [(True, 61), (1, 60), (2, 61)])
def test_two_consistent_acknowledgements_cannot_change_the_preview_horizon(tmp_path, resume, season, week):
    replies = [_approval(False), _approval(True)]
    for reply in replies:
        reply["original_final_week"] = {"season_index": season, "week": week}
    operations = []
    with pytest.raises(AssertionError, match="target receipt changed at original final week"):
        _reach_receipts(resume, tmp_path, replies, operations)
    assert operations == [*READS, ("POST", TARGET)]
    assert not (tmp_path / TERMINAL_FILE).exists()


def _start_at_checkpoint(tmp_path, tab, preview_changes):
    command_id = "real-hybrid-full-simulation-parent"
    final = {"season_index": 49, "week": 61}
    _, task, _ = data()
    task.update(parent_command_id=command_id, progress={"blockers": ["group_phase_review_required"]})
    task["original_command"]["command_id"] = command_id
    receipt = {"task_id": "task-1", "parent_command_id": command_id}
    prefix = "/scope/full-simulation"
    preview = {
        "schema_version": "authoritative_full_simulation_preview.v1", "run_id": "run", "branch_id": "branch",
        "start_week": {"season_index": 0, "week": 1}, "final_week": final, "initial_action": "next_season",
        "expected_revision_id": "saved", "expected_position_fingerprint": "a" * 64, "preview_fingerprint": "b" * 64,
        **preview_changes,
    }
    script = [
        ("POST", prefix + "/preview", 200, preview),
        ("GET", REPLAYS, 200, {"matches": []}),
        ("POST", prefix + "/tasks", 202, receipt),
        ("POST", prefix + "/tasks", 202, receipt),
        ("GET", TASK, 200, {"tasks": [task]}),
        ("GET", REPLAYS, 200, {"matches": []}),
        ("GET", POSITION, 200, {"current_slot_kind": "match"}),
    ]

    def request(method, path, body=None, *, status=200):
        if not script or script[0][:3] != (method, path, status):
            pytest.fail(f"Unexpected request {method} {path} {status}")
        if preview_changes and len(script) != 7:
            pytest.fail("A foreign or malformed preview must stop before any further operation")
        return script.pop(0)[-1]

    frozen = _observer().start_real_group_handoff_task(
        request=request, page=_page(tab), run_url="http://host/admin/runs/run", run_id="run", branch_id="branch",
        simulation_scope="/scope", schedule_fingerprint="c" * 64, artifacts=tmp_path,
    )
    final["week"] = 1
    assert not script
    return frozen


@pytest.mark.pr_critical
def test_original_final_week_survives_the_real_handoff_observer(tmp_path, tab):
    frozen = _start_at_checkpoint(tmp_path, tab, {})
    assert frozen["original_final_week"] == {"season_index": 49, "week": 61}
    assert frozen == json.loads((tmp_path / "hybrid-task-group-checkpoint.json").read_bytes())
    tab.close.assert_called_once_with()


@pytest.mark.pr_critical
@pytest.mark.parametrize("changes, signal", [
    ({"schema_version": "other"}, "preview schema"),
    ({"branch_id": "other"}, "preview scope"),
    ({"run_id": "other"}, "preview scope"),
    ({"final_week": {"season_index": True, "week": 61}}, "final season"),
    ({"final_week": {"season_index": 1, "week": 0}}, "final week"),
])
def test_initial_task_cannot_be_issued_from_an_unbound_preview(tmp_path, tab, changes, signal):
    with pytest.raises(AssertionError, match=signal):
        _start_at_checkpoint(tmp_path, tab, changes)
    tab.goto.assert_not_called()
    assert not (tmp_path / "hybrid-task-group-checkpoint.json").exists()
