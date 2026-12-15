"""Critical fail-closed coverage for durable same Full Simulation task resume."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import pytest

@pytest.fixture
def checker():
    file=Path(__file__).resolve().parents[2]/"scripts"/"real_hybrid_full_simulation_task_browser_checks.py"
    spec=importlib.util.spec_from_file_location("same_parent_restart",file)
    assert spec and spec.loader
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.prove_same_full_task_survives_second_restart

@pytest.mark.pr_critical
@pytest.mark.parametrize("invalid",[
    "first_wrong_task","first_not_terminal","first_wrong_parent","second_wrong_task",
    "second_wrong_parent","second_wrong_command","second_failed",
    "second_wrong_checkpoint","second_wrong_week","duplicate_match",
    "missing_match","saved_head_changed","viewer_changed",
])
def test_second_parent_requires_exact_original_saved_sport_and_checkpoint(
    checker,tmp_path,invalid
):
    first={"task_id":"t1","parent_command_id":"p1","run_id":"run"}
    continuing={
        "second_full_simulation_task":"t2","second_parent":"p2",
        "start_week":{"season_index":0,"week":2},
        "observed_week":{"season_index":0,"week":3},
        "second_task_state":"awaiting_operator","second_task_checkpoint":"week_preparation_required",
        "saved_week2_revision_preserved":"saved2",
    }
    terminal={"task_id":"t1","state":"target_reached","parent_command_id":"p1"}
    second={"task_id":"t2","parent_command_id":"p2",
            "original_command":{"command_id":"p2"},
            "state":"awaiting_operator","checkpoint":"week_preparation_required",
            "revision":7,"current_week":{"season_index":0,"week":3}}
    position={"current_week":{"season_index":0,"week":3}}
    replays={"matches":[{"match_id":x} for x in ("group1","group2","final")]}
    saved={"saved_head_revision_id":"saved2"}
    public={"week_ordinal":1}
    changed=dict(public)
    changes = {
        "first_wrong_task": (1, lambda: terminal.update(task_id="foreign")),
        "first_not_terminal": (1, lambda: terminal.update(state="awaiting_operator")),
        "first_wrong_parent": (1, lambda: terminal.update(parent_command_id="foreign")),
        "second_wrong_task": (2, lambda: second.update(task_id="foreign")),
        "second_wrong_parent": (2, lambda: second.update(parent_command_id="foreign")),
        "second_wrong_command": (2, lambda: second["original_command"].update(command_id="foreign")),
        "second_failed": (2, lambda: second.update(state="failed")),
        "second_wrong_checkpoint": (2, lambda: second.update(checkpoint="foreign")),
        "second_wrong_week": (2, lambda: second["current_week"].update(week=4)),
        "duplicate_match": (4, lambda: replays["matches"][-1].update(match_id="group1")),
        "missing_match": (4, lambda: replays["matches"].pop()),
        "saved_head_changed": (5, lambda: saved.update(saved_head_revision_id="foreign")),
        "viewer_changed": (6, lambda: changed.update(week_ordinal=2)),
    }
    expected_reads, change = changes[invalid]
    change()
    responses = {
        "/scope/full-simulation/tasks/t1": {"tasks": [terminal]},
        "/scope/full-simulation/tasks/t2": {"tasks": [second]},
        "/scope/position": position,
        "/scope/match-replays?limit=50": replays,
        "/scope/save/preview": saved,
        "/viewer/runs/run/rankings/current": changed,
    }
    operations = []

    def request(method, path, body=None, status=200):
        operations.append((method, path))
        if method != "GET" or path not in responses:
            pytest.fail(f"Unexpected operation before guard {method} {path}")
        return responses[path]

    with pytest.raises(AssertionError):
        checker(request=request,page=None,run_url="http://server/admin/runs/run",
                simulation_scope="/scope",initial_parent=first,continuing=continuing,
                official_week_two=public,artifacts=tmp_path)
    assert operations == [("GET", path) for path in list(responses)[:expected_reads]]
    assert not (tmp_path/"same-parent-after-second-sqlite-restart.json").exists()
