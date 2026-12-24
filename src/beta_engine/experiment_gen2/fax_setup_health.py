"""Exact fresh opening Health for an independently reviewed native FAX setup."""

from beta_engine.application.calendar_initial_world import (
    CalendarInitialWorldState,
    derive_calendar_bootstrap_lifecycle,
)
from beta_engine.application.saved_initial_world_component import (
    load_saved_initial_world,
)
from beta_engine.domain.players.calendar_initial_health import (
    CalendarInitialHealthRequest,
    build_fresh_calendar_health,
)
from beta_engine.domain.players.saved_week_state import _parse_lifecycle_json
from beta_engine.domain.run_revisions import canonical_json
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

HEALTH = "player_health_state"
COMMAND = "confirm_fax_fresh_opening_health.v1"


def prepare_health(origin, parent, draw, population):
    """Reuse the stock opening policy and exact Saved component wire format."""
    run_id, branch_id = origin["run_id"], origin["branch_id"]
    world = load_saved_initial_world(
        {"run": {"run_calendar": origin["time_frame"]}, "content": population},
        run_id=run_id,
        branch_id=branch_id,
    )
    (life_body,) = population["player_lifecycle"]["states"]
    life = _parse_lifecycle_json(u_text(life_body))
    if (
        not isinstance(world, CalendarInitialWorldState)
        or world.initial_turn_pro is None
        or world.initial_turn_pro.history_branch_id != branch_id
        or derive_calendar_bootstrap_lifecycle(world) != life
    ):
        raise G2IntegrityError(
            "Fresh FAX Health requires the original owned W1 lifecycle"
        )
    if (
        HEALTH in draw["components"]
        or draw["tour_fingerprint"] is not None
        or draw["checkpoint_fingerprint"] is not None
        or draw["components"]["initial_world"]
        != digest_text(u_text(population["initial_world"]))
        or draw["components"]["player_lifecycle"]
        != digest_text(u_text(population["player_lifecycle"]))
    ):
        raise G2IntegrityError("Fresh FAX Health requires an unactivated reviewed Draw")
    command = digest_text(
        u_text(
            {
                "command": COMMAND,
                "run_id": run_id,
                "branch_id": branch_id,
                "parent": list(parent),
            }
        )
    )
    request = CalendarInitialHealthRequest(
        command_id=f"fax-fresh-health-{command[:32]}",
        expected_saved_head=parent[0],
        expected_draft_version=0,
        expected_population_fingerprint=world.fingerprint,
        audit_label="Experimental native FAX setup",
        audit_reason="Initialize the reviewed W1 identity-only Health baseline after Draw",
    )
    state = build_fresh_calendar_health(world, life, request)
    states = [state.model_dump(mode="json")]
    component = {"fingerprint": digest_text(canonical_json(states)), "states": states}
    review = {
        "schema_version": "fax_setup_fresh_opening_health_review.v1",
        "run_id": run_id,
        "branch_id": branch_id,
        "expected_parent": list(parent),
        "draw_step": draw["steps"][0],
        "lifecycle_fingerprint": life.fingerprint,
        "request": request.model_dump(mode="json"),
        "health_fingerprint": state.fingerprint,
        HEALTH: digest_text(u_text(component)),
        "player_count": len(state.players),
    }
    receipt = {
        "command": COMMAND,
        "review": review,
        "review_fingerprint": digest_text(u_text(review)),
    }
    return component, receipt
