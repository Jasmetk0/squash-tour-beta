"""Build and check an inert native FAX W1 frame from reviewed setup history."""

from contextlib import closing, contextmanager

from beta_engine.application.fax_native_opening_root import (
    initial_root,
    verify_reviewed_opening_projection,
)
from beta_engine.application.saved_initial_world_component import (
    load_saved_initial_world,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.saved_week_state import (
    _parse_health_json,
    _parse_lifecycle_json,
)
from beta_engine.domain.run_revisions import initial_saved_revision_payload
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.domain.tournaments.calendar_global_slots import upgrade
from beta_engine.domain.tournaments.saved_application_validation_slots import (
    APPLICATION_VALIDATION_SLOT_COMPONENT_KEY,
)
from beta_engine.domain.tournaments.saved_run_entry_decision_slots import (
    RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY,
)
from beta_engine.domain.tournaments.saved_tournament_application_submissions import (
    TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY,
)
from beta_engine.experiment_gen2.fax_setup_four_opening import (
    FOUR_FRAME_COMMAND,
    FOUR_FRAME_PHASE,
    reviewed_frame_scope,
)
from beta_engine.experiment_gen2.fax_setup_health import HEALTH
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_FOUR_FRESH_HEALTH,
    FAX_SETUP_FOUR_OPENING_FRAME,
    FAX_SETUP_FRESH_HEALTH,
    FAX_SETUP_OPENING_FRAME,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.native_creation import Opening

PHASE = "reviewed_opening_frame_confirmed"
COMMAND = "confirm_reviewed_fax_opening_frame.v1"
ENCODING = "g2.l5.fax_opening_frame.python.v1"

_REQUIRED_COMPONENTS = (
    "initial_world",
    "player_lifecycle",
    HEALTH,
    RUN_PACKAGE_COMPONENT_KEY,
    APPLICATION_VALIDATION_SLOT_COMPONENT_KEY,
    RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY,
    TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY,
)


def _prepare_input(store, origin, parent, health_header, *, four_scope=None):
    """Build from the actual byte-bound parent after full setup replay."""
    run_id, branch_id = origin["run_id"], origin["branch_id"]
    scope = {"run_id": run_id, "branch_id": branch_id}
    health_kind = FAX_SETUP_FOUR_FRESH_HEALTH if four_scope is not None else FAX_SETUP_FRESH_HEALTH
    command = FOUR_FRAME_COMMAND if four_scope is not None else COMMAND
    if (
        health_header["kind"] != health_kind
        or health_header["sequence"] != 8
        or health_header["tour_fingerprint"] is not None
        or health_header["checkpoint_fingerprint"] is not None
    ):
        raise G2IntegrityError(
            "FAX opening frame requires the original unsimulated Health child"
        )
    identity = digest_text(
        u_text({"command": command, **scope, "expected_parent": list(parent)})
    )
    child_id = f"saved-revision-{identity[:32]}"
    clock = RunCalendar.from_metadata(origin["time_frame"])
    payload = initial_saved_revision_payload(
        **scope,
        display_name=origin["display_name"],
        run_status=origin["run_status"],
        timeline_start_season=clock.start_year,
        timeline_end_season=clock.start_year + clock.season_count - 1,
        branch_display_name=origin["branch_display_name"],
        branch_status=origin["branch_status"],
        run_calendar_metadata=origin["time_frame"],
    )
    payload["fax_setup_origin"] = origin
    content = payload["content"]
    for key in _REQUIRED_COMPONENTS:
        content[key] = store.get_json(health_header["components"][key])
    world = load_saved_initial_world(payload, **scope)
    packages = load_saved_run_package_state(payload, **scope)
    if four_scope is not None:
        from beta_engine.application.fax_opening_history import following_plan
        from beta_engine.domain.run_packages import canonical_hash

        if (
            packages is None
            or canonical_hash(following_plan(packages)) != four_scope["following_plan_fingerprint"]
        ):
            raise G2IntegrityError("Four-Edition frame requires the original reviewed FOLLOWING")

    (raw_life,) = content["player_lifecycle"]["states"]
    (raw_health,) = content[HEALTH]["states"]
    life, health = (
        _parse_lifecycle_json(u_text(raw_life)),
        _parse_health_json(u_text(raw_health)),
    )
    # Sporting source is the prior Saved input, not its new storage frame.
    cp, state = initial_root(parent[0], world, packages, life, health)
    verify_reviewed_opening_projection(
        state, cp, world, packages, life, health, payload
    )
    state, cp = upgrade(state, cp, child_id)
    if (
        state.week.season_index != 0
        or state.week.week != 1
        or state.week != cp.week
        or state.slot_cursor
        or state.receipts
        or state.transitions
        or state.editions
        or cp.events
    ):
        raise G2IntegrityError(
            "FAX opening frame must contain zero sporting operations at W1"
        )
    return Opening(child_id, clock, payload, world, {0: life}, health, cp, state)


@contextmanager
def prepare_opening_frame(
    store, origin, parent, health_header, *, inactive, four_health_receipt=None,
):
    """Yield a complete frame and a private blob journal; never publish them."""
    from beta_engine.experiment_gen2 import runtime_l5 as l5

    if not l5.enabled() or l5.CHECK or l5.LIFE_WINDOW:
        raise G2IntegrityError(
            "FAX opening frame requires the full-window L5 setup profile"
        )

    class _FrameSink(l5._Sink):
        def put_blob(self, text, digest=None):
            digest = digest or digest_text(text)
            self.pending.setdefault(digest, text)
            return digest

    four_scope = (
        reviewed_frame_scope(health_header, four_health_receipt)
        if four_health_receipt is not None else None
    )
    command, phase, kind = (
        (FOUR_FRAME_COMMAND, FOUR_FRAME_PHASE, FAX_SETUP_FOUR_OPENING_FRAME)
        if four_scope is not None else (COMMAND, PHASE, FAX_SETUP_OPENING_FRAME)
    )
    opening = _prepare_input(store, origin, parent, health_header, four_scope=four_scope)
    run_id, branch_id = origin["run_id"], origin["branch_id"]
    facts = {
        "fax_opening_frame": {
            "encoding": ENCODING, "health_parent": list(parent), **(four_scope or {}),
        },
        "phase": phase,
        "activation": inactive,
    }
    with closing(l5.L5Runtime(store, run_id, branch_id)) as rt:
        # The persisted encoding is explicitly the Python v1 path, not whichever
        # optional canonical writer is selected for ordinary sporting commands.
        rt._native_writer = None
        rt.sink = _FrameSink(store)
        frame = l5.prepare_starting_frame(
            opening, rt, run_id, branch_id, facts, use_stock_mirror=False
        )
        if frame.index_rows or any(seq.base for seq in rt.closed.values()):
            raise G2IntegrityError(
                "Zero-game W1 frame unexpectedly closes sporting history"
            )
        review = {
            "schema": command,
            "encoding": ENCODING,
            **(four_scope or {}),
            "run_id": run_id,
            "branch_id": branch_id,
            "expected_parent": list(parent),
            "revision_id": opening.head_id,
            "health_step": health_header["steps"][0],
            "player_count": len(opening.world.players),
            "game_count": 0,
            "activation": inactive,
            "top": frame.top,
            "components": frame.components,
            "summary": frame.summary,
            "checkpoint_fingerprint": frame.checkpoint_fingerprint,
            "tour_fingerprint": frame.tour_fingerprint,
        }
        receipt = {
            "command": command,
            "review": review,
            "review_fingerprint": digest_text(u_text(review)),
        }
        receipt_digest = rt.sink.put_blob(u_text(receipt))
        header = {
            **health_header,
            "revision_id": opening.head_id,
            "sequence": 9,
            "parent_revision_id": parent[0],
            "parent_root": parent[1],
            "kind": kind,
            "top": frame.top,
            "components": frame.components,
            "summary": frame.summary,
            "steps": [receipt_digest],
            "change_summary": {
                "kind": kind,
                "fax_setup_origin": frame.top["fax_setup_origin"],
                "opening_frame": receipt_digest,
            },
            "checkpoint_fingerprint": frame.checkpoint_fingerprint,
            "tour_fingerprint": frame.tour_fingerprint,
        }
        yield header, receipt, rt.sink
