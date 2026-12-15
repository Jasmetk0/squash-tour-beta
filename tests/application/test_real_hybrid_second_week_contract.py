"""Fail-closed acceptance contract for advancing past real Saved hybrid Week 2."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def next_week():
    path=Path(__file__).resolve().parents[2]/"scripts"/"real_hybrid_full_simulation_task_browser_checks.py"
    spec=importlib.util.spec_from_file_location("real_hybrid_following_week",path)
    assert spec is not None and spec.loader is not None
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.prove_next_real_hybrid_week_from_restarted_saved_run


@pytest.mark.pr_critical
@pytest.mark.parametrize("wrong",[
    "foreign_task","foreign_parent","still_pending","position_week1",
    "position_week3","viewer_drift","missing_replay","duplicate_replay",
    "saved_head_drift","unsaved_draft","missing_saved_revision",
])
def test_restarted_saved_run_requires_exact_original_terminal_and_immutable_inputs(
    next_week,tmp_path,wrong,
):
    frozen={"task_id":"original-task","parent_command_id":"original-parent",
            "run_id":"run","branch_id":"branch"}
    saved_id="approved-week2"
    terminal={"task_id":"original-task","parent_command_id":"original-parent",
              "state":"target_reached"}
    week={"current_week":{"season_index":0,"week":2}}
    viewer={"week_ordinal":1,"snapshot_fingerprint":"a"*64}
    now=dict(viewer)
    replays={"matches":[{"match_id":"group-one"},{"match_id":"group-two"},{"match_id":"final"}]}
    save={"saved_head_revision_id":saved_id,"has_unsaved_changes":False,"can_save":False}
    inputs = {"saved_id": saved_id}
    changes = {
        "foreign_task": (1, lambda: terminal.update(task_id="other-task")),
        "foreign_parent": (1, lambda: terminal.update(parent_command_id="other-parent")),
        "still_pending": (1, lambda: terminal.update(state="awaiting_operator")),
        "position_week1": (2, lambda: week["current_week"].update(week=1)),
        "position_week3": (2, lambda: week["current_week"].update(week=3)),
        "viewer_drift": (3, lambda: now.update(week_ordinal=0)),
        "missing_replay": (4, lambda: replays["matches"].pop()),
        "duplicate_replay": (4, lambda: replays["matches"][-1].update(match_id="group-one")),
        "saved_head_drift": (5, lambda: save.update(saved_head_revision_id="foreign")),
        "unsaved_draft": (5, lambda: save.update(has_unsaved_changes=True)),
        "missing_saved_revision": (0, lambda: inputs.update(saved_id=None)),
    }
    expected_reads, change = changes[wrong]
    change()
    responses = {
        "/scope/full-simulation/tasks/original-task": {"tasks": [terminal]},
        "/scope/position": week,
        "/viewer/runs/run/rankings/current": now,
        "/scope/match-replays?limit=50": replays,
        "/scope/save/preview": save,
    }
    operations = []

    def request(method, path, body=None, status=200):
        operations.append((method, path))
        if method != "GET" or path not in responses:
            pytest.fail(f"Unexpected operation before guard {method} {path}")
        return responses[path]

    with pytest.raises(AssertionError):
        next_week(request=request,page=None,run_url="http://host/admin/runs/run",
                  simulation_scope="/scope",frozen=frozen,
                  official_week_two=viewer,saved_week_two_revision=inputs["saved_id"],
                  artifacts=tmp_path)
    assert operations == [("GET", path) for path in list(responses)[:expected_reads]]
    assert not (tmp_path/"hybrid-second-week-worker-after-restart.json").exists()
