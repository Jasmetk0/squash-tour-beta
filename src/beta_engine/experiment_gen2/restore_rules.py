"""EXPERIMENT — DO NOT MERGE. Production Restore payload rules for the Gen II ledgers.

A production Restore does not copy the target's bytes. It materializes a new
payload from the target (``SavedRevisionRepository`` restore path):

* ``run``/``branch`` metadata come from the *current* Run/Branch (display name,
  status, timeline, fork provenance) and the restored Viewer Branch;
* ``run.run_calendar`` becomes the Run's current (possibly extended) clock; the
  target's historical clock is kept as ``run_calendar_content_origin`` when the
  restored population is ``initial_world_state.v2`` and removed otherwise;
* a historical clock that is incompatible with the current one is refused;
* season-closure evidence is re-bound to the new revision id.

The Gen II ledgers have no mutable Run/Branch rows: the current HEAD payload is
the authority for those fields (deviation K-12). Season-closure re-binding is not
implemented and fails closed. Every other component is the target's
authenticated text; production re-captures it from the restored rows, which
yields the same canonical value (checked against production Restores by
``scripts/experiment_gen2_restore_check.py``).

Found by the overnight matrix 47703507868: the earlier ledger Restore copied the
target ``run`` object and so diverged when the population was v2.
"""

from __future__ import annotations

INITIAL_WORLD_KEY = "initial_world"
SEASON_CLOSURE_KEY = "season_closure"


class G2RestoreUnsupported(ValueError):
    """A production Restore rule this experiment does not implement (fails closed)."""


def restored_top(target_run, target_branch, current_run, current_branch, *, restored_viewer_branch_id,
                 target_population_schema, has_season_closure):
    """Return the new ``run`` and ``branch`` objects of a Restore revision."""
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    if has_season_closure:
        raise G2RestoreUnsupported("Restore of season-closure evidence is not implemented in the Gen II ledger")
    if not isinstance(target_run, dict) or not isinstance(target_branch, dict):
        raise ValueError("base Saved Revision has no restorable Run/Branch snapshot")
    run = dict(target_run)
    run.update({
        "run_id": current_run["run_id"],
        "display_name": current_run.get("display_name") or current_run["run_id"],
        "status": current_run["status"],
        "timeline_start_season": current_run["timeline_start_season"],
        "timeline_end_season": current_run["timeline_end_season"],
        "viewer_branch_id": restored_viewer_branch_id,
    })
    branch = dict(target_branch)
    branch.update({key: current_branch[key] for key in (
        "branch_id", "display_name", "status", "forked_from_branch_id", "forked_from_saved_revision_id")})
    if "run_calendar" in current_run:
        current = RunCalendar.from_metadata(current_run["run_calendar"])
        historical = (RunCalendar.from_metadata(target_run["run_calendar"])
                      if "run_calendar" in target_run else None)
        if historical is None or (
            historical.weeks_per_year != current.weeks_per_year
            or historical.season_start_year_week != current.season_start_year_week
            or historical.start_year != current.start_year
            or historical.season_count > current.season_count
        ):
            raise ValueError("Historical restore has incompatible Run calendar provenance")
        run["run_calendar"] = current.to_metadata()
        if target_population_schema == "initial_world_state.v2":
            run["run_calendar_content_origin"] = target_run.get(
                "run_calendar_content_origin", target_run["run_calendar"])
        else:
            run.pop("run_calendar_content_origin", None)
    return run, branch
