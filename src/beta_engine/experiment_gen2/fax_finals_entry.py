"""W61 has a Race-based field. It admits no client-supplied entrants or ranking."""

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_finals_draw import capture, parse
from beta_engine.experiment_gen2.fax_finals_notice import publication, publication_if_planned
from beta_engine.experiment_gen2.fax_finals_race import selection_with_plan
from beta_engine.experiment_gen2.fax_regular_draw import _current_players

COMMAND = "fax-finals-entry-w61"
SCOPE = {"scope": "fax-finals-week.v1"}


def receipt(state):
    if (state.week.season_index, state.week.week) != (0, 61):
        return None
    rows = [r for r in state.receipts if r.command_id == COMMAND]
    if not rows:
        return None
    row, = rows
    cmd = row.request["command"]
    entry = row.result.get("entry", {})
    if (cmd["action"] != "resolve-live-entry" or cmd["data"] != SCOPE or cmd["command_id"] != COMMAND
            or row.result["action"] != cmd["action"] or row.result["command_id"] != COMMAND
            or entry.get("schema_version") != "fax_finals_week.v1"
            or entry.get("draws") != [FINALS_ID] or entry.get("week") != state.week.model_dump(mode="json")):
        raise ValueError("Invalid W61 Finals evidence")
    return row


def pending(rt):
    if receipt(rt.state):
        if not receipt(rt.signed):
            raise ValueError("Save the Finals selection before Draw adoption")
        return {}
    if publication_if_planned(rt) is None:
        return None
    return {"pending_opening_entry": {
        "week": 61, "operations": {"draw": (FINALS_ID,), "play": (FINALS_ID,)},
        "requires_live_decisions": False, "supported": True, "command_id": COMMAND,
    }}


def saved_source(rt):
    recorded = receipt(rt.signed)
    if not recorded or rt.state != rt.signed or rt.pending or rt.state.slot_cursor:
        raise ValueError("Require the Saved W61 participant and Draw selection")
    _, plan, transition, _ = publication(rt)
    entry = recorded.result["entry"]
    if entry["publication"] != canonical_hash(transition.model_dump(mode="json")):
        raise ValueError("Cutoff publication changed")
    source = parse(rt, entry["component"], plan)
    _current_players(rt, source.draw_input)
    if (source.draw_input.finals_participant_selection_fingerprint != entry["selection"]
            or source.draw_input.finals_race_snapshot_fingerprint != entry["race"]):
        raise ValueError("Selection or Race changed before adoption")
    return source


class FinalsEntry(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        root = getattr(checkpoint, "competition_root", None)
        return (getattr(root, "schema_version", None) == "fax_sporting_root.v1"
                and command.data == SCOPE and command.command_id == COMMAND
                and command.edition_id is None and checkpoint.week == self.runtime.signed.week
                and (checkpoint.week.season_index, checkpoint.week.week) == (0, 61))

    def _apply(self, _session, _ctx, state, _authority, command, **kwargs):
        rt = self.runtime
        if (not self._entry_checkpoint_allowed(rt.cp, command) or rt.pointer_id != rt.branch_id
                or rt.pending or rt.state != rt.signed or state.slot_cursor or receipt(rt.state) is not None):
            raise ValueError("Finals must start on this Branch at the clean, announced W61")
        plan, frozen = selection_with_plan(rt, command.command_id)
        config, race, _, selected = frozen
        component = capture(frozen, rt.world.bootstrap_seed, plan)
        source = parse(rt, component, plan)
        _current_players(rt, source.draw_input)
        if source.draw_input.finals_race_snapshot_fingerprint != race.fingerprint:
            raise ValueError("Restored Finals do not bind the frozen Race")
        entry = dict(
            schema_version="fax_finals_week.v1", week=state.week.model_dump(mode="json"), draws=[FINALS_ID],
            publication=config.cutoff_transition_fingerprint, race=race.fingerprint,
            selection=selected.fingerprint, component=component,
        )
        return state, {"command_id": command.command_id, "action": command.action,
                       "manual_save_required": True, "entry": entry}
