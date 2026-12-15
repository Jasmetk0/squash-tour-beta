"""PR-critical fail-closed inputs for actual Week-61 operator Save journey."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


def _load(name):
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    spec = importlib.util.spec_from_file_location(name, scripts / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def perform(monkeypatch):
    helper = "real_hybrid_full_simulation_task_browser_checks"
    monkeypatch.setitem(sys.modules, helper, _load(helper))
    boundary = _load("real_hybrid_season_boundary_browser_checks")
    return boundary.approve_real_week61_save_and_resume_same_full_task


@pytest.mark.pr_critical
@pytest.mark.parametrize("fault",[
    "wrong_previous_checkpoint","wrong_previous_week","bad_second_task",
    "wrong_parent","failed_task","bad_checkpoint","terminal_first_lost","foreign_first_task",
    "wrong_week","wrong_saved_head","no_unsaved_changes",
    "save_blocked","duplicate_matches","missing_matches","viewer_changed",
])
def test_refuse_fake_week61_boundary_before_any_writes(perform,tmp_path,fault):
    first={"task_id":"old","parent_command_id":"old-parent",
           "run_id":"run","branch_id":"branch"}
    second={"second_full_simulation_task":"later",
            "second_parent":"later-parent",
            "second_task_checkpoint":"season_transition_save_required",
            "saved_week2_revision_preserved":"saved-week2"}
    previous={"checkpoint_after":"season_transition_save_required",
              "week_after":{"season_index":0,"week":61}}
    first_task={"task_id":"old","parent_command_id":"old-parent","state":"target_reached"}
    continuing={"task_id":"later","parent_command_id":"later-parent",
                "state":"awaiting_operator","checkpoint":"season_transition_save_required",
                "original_command":{"command_id":"later-parent"}}
    position={"current_week":{"season_index":0,"week":61}}
    save={"saved_head_revision_id":"saved-week2",
          "has_unsaved_changes":True,"can_save":True}
    matches={"matches":[{"match_id":key} for key in ("a","b","c")]}
    viewer={"week_ordinal":1}
    current=dict(viewer)
    changes = {
        "wrong_previous_checkpoint": (0, lambda: previous.update(checkpoint_after="foreign")),
        "wrong_previous_week": (0, lambda: previous["week_after"].update(week=60)),
        "bad_second_task": (1, lambda: continuing.update(task_id="foreign")),
        "wrong_parent": (1, lambda: continuing.update(parent_command_id="foreign")),
        "failed_task": (1, lambda: continuing.update(state="failed")),
        "bad_checkpoint": (1, lambda: continuing.update(checkpoint="season_transition_prerequisite")),
        "foreign_first_task": (2, lambda: first_task.update(task_id="foreign")),
        "terminal_first_lost": (2, lambda: first_task.update(state="awaiting_operator")),
        "wrong_week": (3, lambda: position["current_week"].update(week=60)),
        "wrong_saved_head": (4, lambda: save.update(saved_head_revision_id="foreign")),
        "no_unsaved_changes": (4, lambda: save.update(has_unsaved_changes=False)),
        "save_blocked": (4, lambda: save.update(can_save=False)),
        "duplicate_matches": (5, lambda: matches["matches"][-1].update(match_id="a")),
        "missing_matches": (5, lambda: matches["matches"].pop()),
        "viewer_changed": (6, lambda: current.update(week_ordinal=60)),
    }
    expected_reads, change = changes[fault]
    change()
    responses = {
        "/scope/full-simulation/tasks/later": {"tasks": [continuing]},
        "/scope/full-simulation/tasks/old": {"tasks": [first_task]},
        "/scope/position": position,
        "/scope/save/preview": save,
        "/scope/match-replays?limit=50": matches,
        "/viewer/runs/run/rankings/current": current,
    }
    calls = []

    def request(method, path, body=None, status=200):
        calls.append((method, path))
        if method != "GET" or path not in responses:
            pytest.fail(f"Unexpected operation before guard {method} {path}")
        return responses[path]

    with pytest.raises(AssertionError):
        perform(
            request=request,page=None,run_url="http://example/admin/runs/run",
            simulation_scope="/scope",initial_parent=first,continuing=second,
            same_task_resume=previous,official_week_two=viewer,artifacts=tmp_path,
        )
    assert calls == [("GET", path) for path in list(responses)[:expected_reads]]
    assert not (tmp_path/"hybrid-saved-week61-boundary-proof.json").exists()
