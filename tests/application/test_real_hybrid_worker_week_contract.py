"""Fail-closed contract for real hybrid original-task Week Transition acceptance."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def advance():
    path=Path(__file__).resolve().parents[2]/"scripts"/"real_hybrid_full_simulation_task_browser_checks.py"
    spec=importlib.util.spec_from_file_location("hybrid_worker_browser",path)
    assert spec is not None and spec.loader is not None
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.resume_original_full_simulation_to_advance_real_hybrid_week


@pytest.mark.pr_critical
@pytest.mark.parametrize("alter",[
    "foreign_task","foreign_parent","failed_task","wrong_checkpoint",
    "stale_revision","unready_group","already_transitioned",
    "incomplete_replays","duplicate_replays","missing_saved_head",
])
def test_original_worker_refuses_unreviewed_hybrid_without_any_mutation(
    advance,tmp_path,alter
):
    frozen={
        "task_id":"original-task","parent_command_id":"original-parent",
        "run_id":"run","branch_id":"branch","revision":3,
        "checkpoint":"group_phase_review_required",
    }
    task={
        "task_id":frozen["task_id"],"parent_command_id":frozen["parent_command_id"],
        "state":"awaiting_operator","checkpoint":frozen["checkpoint"],
        "revision":frozen["revision"],
    }
    position={"current_week":{"season_index":0,"week":1},"week_ready_for_transition":True}
    replays=[{"match_id":x} for x in ("group-one","group-two","knockout-final")]
    save={"saved_head_revision_id":"saved-hybrid-group"}
    changes = {
        "foreign_task": (1, lambda: task.update(task_id="somebody-else")),
        "foreign_parent": (1, lambda: task.update(parent_command_id="somebody-else")),
        "failed_task": (1, lambda: task.update(state="failed")),
        "wrong_checkpoint": (1, lambda: task.update(checkpoint="entry_process_required")),
        "stale_revision": (1, lambda: task.update(revision=4)),
        "unready_group": (2, lambda: position.update(week_ready_for_transition=False)),
        "already_transitioned": (2, lambda: position.update(current_week={"season_index": 0, "week": 2})),
        "incomplete_replays": (3, lambda: replays.pop()),
        "duplicate_replays": (3, lambda: replays[2].update(match_id=replays[0]["match_id"])),
        "missing_saved_head": (4, lambda: save.update(saved_head_revision_id=None)),
    }
    expected_reads, change = changes[alter]
    change()
    responses = {
        "/scope/full-simulation/tasks/original-task": {"tasks": [task]},
        "/scope/position": position,
        "/scope/match-replays?limit=50": {"matches": replays},
        "/scope/save/preview": save,
    }
    seen = []

    def request(method, path, body=None, status=200):
        seen.append((method, path))
        if method != "GET" or path not in responses:
            pytest.fail(f"Unexpected operation before guard {method} {path}")
        return responses[path]

    with pytest.raises(AssertionError):
        advance(
            request=request,page=None,run_url="http://test/admin/runs/run",
            simulation_scope="/scope",frozen=frozen,artifacts=tmp_path,
            expected_ranking_fingerprint="f"*64,
            before_ranking={"week_ordinal":0},before_history={"publication_count":1},
        )
    assert seen == [("GET", path) for path in list(responses)[:expected_reads]]
    assert not (tmp_path/"hybrid-worker-week-transition-proof.json").exists()
