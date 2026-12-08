"""EXPERIMENT — DO NOT MERGE. Production Restore rewrite of run/branch metadata.

Regression for the overnight matrix 47703507868 (ledger-small/medium lanes):
the ledger Restore copied the target ``run`` object, while production records
the historical clock as ``run_calendar_content_origin`` for a v2 population.
End-to-end parity with real production Restores: scripts/experiment_gen2_restore_check.py.
"""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.restore_rules import G2RestoreUnsupported, restored_top


def _calendar(seasons):
    return RunCalendar(weeks_per_year=52, season_start_year_week=1, start_year=2030,
                       season_count=seasons).to_metadata()


def _run(seasons, **extra):
    return {"run_id": "run", "display_name": "Run", "status": "active", "timeline_start_season": 2030,
            "timeline_end_season": 2030 + seasons - 1, "viewer_branch_id": "branch",
            "run_calendar": _calendar(seasons), **extra}


BRANCH = {"branch_id": "branch", "display_name": "Main", "status": "active",
          "forked_from_branch_id": None, "forked_from_saved_revision_id": None}


def test_v2_population_records_the_historical_clock_as_origin():
    run, branch = restored_top(_run(2), BRANCH, _run(3, display_name="Renamed"), {**BRANCH, "display_name": "B"},
                               restored_viewer_branch_id="branch", target_population_schema="initial_world_state.v2",
                               has_season_closure=False)
    assert run["run_calendar"] == _calendar(3)
    assert run["run_calendar_content_origin"] == _calendar(2)
    assert run["display_name"] == "Renamed" and run["timeline_end_season"] == 2032
    assert branch["display_name"] == "B"


def test_existing_origin_is_kept_and_v1_population_drops_it():
    target = _run(2, run_calendar_content_origin=_calendar(1))
    run, _ = restored_top(target, BRANCH, _run(3), BRANCH, restored_viewer_branch_id="branch",
                          target_population_schema="initial_world_state.v2", has_season_closure=False)
    assert run["run_calendar_content_origin"] == _calendar(1)
    run, _ = restored_top(target, BRANCH, _run(3), BRANCH, restored_viewer_branch_id="branch",
                          target_population_schema="initial_world_state.v1", has_season_closure=False)
    assert "run_calendar_content_origin" not in run


def test_incompatible_clock_and_season_closure_fail_closed():
    with pytest.raises(ValueError, match="incompatible Run calendar"):
        restored_top(_run(3), BRANCH, _run(2), BRANCH, restored_viewer_branch_id="branch",
                     target_population_schema="initial_world_state.v2", has_season_closure=False)
    with pytest.raises(G2RestoreUnsupported):
        restored_top(_run(2), BRANCH, _run(2), BRANCH, restored_viewer_branch_id="branch",
                     target_population_schema=None, has_season_closure=True)
