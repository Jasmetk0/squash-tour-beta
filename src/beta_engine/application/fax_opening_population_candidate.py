"""Pure reviewed FAX opening derivation, without legacy persistence authority.

The caller still owns authenticating and sealing the exact reviewed source.
This projection cannot create a Run, authorize a Draw, or write a Saved row.
"""

from beta_engine.application.calendar_initial_world import (
    build_calendar_initial_population,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy

FAX_OPENING_LIFECYCLE = PlayerLifecyclePolicy(
    policy_id="fax-opening-native.v1",
    automatic_retirement_age=46,
    provenance="Reviewed disposable FAX opening",
    tour_entry_rule="turn_pro.v87",
)


def build_reviewed_fax_opening_population(run_id, branch_id, request, pool, *, history_branch_id=None):
    """Reuse the v87 algorithm after binding its pool to the reviewed owner."""
    clock = RunCalendar.from_metadata(pool.run_calendar)
    if not (
        (clock.weeks_per_year, clock.season_start_year_week) == (61, 37)
        and history_branch_id == branch_id
        and (pool.run_id, pool.branch_id) == (run_id, branch_id)
        and pool.calendar_saved_revision_id == request.expected_saved_head
        and pool.run_package_state_fingerprint == request.expected_package_fingerprint
        and pool.request == request.generation
        and request.lifecycle_policy == FAX_OPENING_LIFECYCLE
    ):
        raise ValueError("FAX opening population does not match the reviewed owner, inputs or clock")
    return build_calendar_initial_population(
        run_id, branch_id, request, pool, history_branch_id=history_branch_id,
    )
