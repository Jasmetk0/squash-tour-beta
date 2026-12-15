"""Reconstruct prior signed FAX Entry inputs without changing L5 history."""

from types import SimpleNamespace
import json

from beta_engine.application.fax_opening_history import ELEVEN_NOTICE, following_plan, regular_entry_sources
from beta_engine.application.fax_reference_entry_schedule import REGULAR_IDS, operations_due
from beta_engine.application.native_entry_validation import NativeEntryResolution, require_active_professional
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.players.turn_pro import require_professional_for_entry, turn_pro_decisions_by_player
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt, CalendarTourTransition
from beta_engine.domain.tournaments.opening_main import (
    opening_publication, regular_command, regular_receipt, second_week_receipt,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


def sources(runtime):
    packages = load_saved_run_package_state(
        runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    if not packages or following_plan(packages) != ELEVEN_NOTICE:
        return None
    if runtime.saved.competition_root.package_fingerprint != packages.fingerprint:
        raise G2IntegrityError("Saved FAX packages changed since the opening")
    entities, plans = regular_entry_sources(packages, runtime.state.week.calendar)
    return packages, entities, plans


_WINDOWS = ("announcement", "main_open", "main_close", "qualification", "draw")


def reviewed_week(plans, week):
    """Allow a window to end only at its actual boundary in the complete v5 plan."""
    if tuple(item.event_id for item in plans) != REGULAR_IDS:
        raise G2IntegrityError("Expected the complete regular FAX calendar")
    due = operations_due(plans, week)
    if week.season_index != 0 or not plans[0].draw.ordinal <= week.ordinal <= plans[-1].play.ordinal:
        raise ValueError("This week needs a separate FAX authority")
    for action in (*_WINDOWS, "play"):
        first, last = getattr(plans[0], action), getattr(plans[-1], action)
        expected = first.ordinal <= week.ordinal <= last.ordinal
        if bool(due.get(action)) != expected:
            raise G2IntegrityError(f"Unexpected {action} gap or excess in the regular FAX calendar")
    # Keep the original payload through the last announcement. The W3 play
    # authority still comes from 004, outside this schedule.
    return {**dict.fromkeys(_WINDOWS, ()), **due}


def pending(runtime):
    state = runtime.state
    if state.week.season_index != 0 or state.week.week < 3 or state.opening_finals_race is None:
        return {}
    if regular_receipt(state, state.week) is not None:
        if regular_receipt(runtime.signed, state.week) is None:
            raise ValueError("Save the regular FAX Entry before continuing")
        return {}
    source = sources(runtime)
    if source is None:
        return {}
    plans = source[2]
    supported = state.week.ordinal <= plans[-1].play.ordinal
    operations = reviewed_week(plans, state.week) if supported else operations_due(plans, state.week)
    return entry_obligation(state.week, operations, supported=supported)


def entry_obligation(week, operations, *, supported):
    """Describe work without granting permission to execute a planned window."""
    return {
        "pending_opening_entry": {
            "week": week.week,
            "operations": operations,
            "requires_live_decisions": not supported or bool(operations["main_open"] or operations["qualification"]),
            "supported": supported,
            "command_id": regular_command(week),
        }
    }


def _second(runtime):
    """W2 has no fixed command ID. Check the authenticated sequence for a unique source."""
    from beta_engine.experiment_gen2 import k27
    from beta_engine.experiment_gen2.l5store import digest_text

    selected = None
    for digest in k27._ids(runtime, "tour.receipts"):
        body = runtime.sink.get_blob(digest)
        if digest in runtime.sink.pending and digest_text(body) != digest:
            raise G2IntegrityError("Changed staged FAX receipt")
        receipt = CalendarTourReceipt.model_validate_json(body)
        if receipt.result.get("entry", {}).get("schema_version") != "fax_second_week.v1":
            continue
        if selected is not None:
            raise G2IntegrityError("Repeated simultaneous W2 receipt")
        selected = receipt
    if selected is None:
        raise G2IntegrityError("Missing simultaneous W2 receipt")
    return selected


def _opening(runtime):
    from beta_engine.experiment_gen2.saved_draw import first_receipt

    state = runtime.signed
    first = first_receipt(runtime)
    notice = opening_publication(state.model_copy(update={"receipts": (first,)}))
    if not notice or notice["week"] != entry_position(state.week.calendar, 0).model_dump(mode="json"):
        raise G2IntegrityError("Missing or mistimed W1 notice")
    return first


def _linked_second(runtime):
    """The W2 command ID is user-chosen. Its stored link must name the actual W1."""
    receipt = _second(runtime)
    state = runtime.signed.model_copy(update={"receipts": (receipt, *runtime.signed.receipts)})
    if second_week_receipt(state) is None:
        raise G2IntegrityError("Missing signed W2 operation")
    first = _opening(runtime)
    digest = canonical_hash(first.model_dump(mode="json"))
    if receipt.result["entry"].get("opening_receipt") != digest:
        raise G2IntegrityError("W2 differs from its original W1 receipt")
    return receipt


def previous(runtime, week):
    state = runtime.signed
    if week.ordinal >= state.week.ordinal or week.calendar != state.week.calendar:
        raise ValueError("Prior FAX entry evidence must predate the current slot")
    if week.ordinal == 0:
        return _opening(runtime)
    if week.ordinal == 1:
        return _linked_second(runtime)
    receipt = runtime.history_receipt(regular_command(week))
    if receipt is None or regular_receipt(state.model_copy(update={"receipts": (receipt,)}), week) is None:
        raise G2IntegrityError("Missing signed FAX Entry receipt")
    return receipt


def _transitions(runtime):
    for digest in runtime.closed["tour.transitions"].element_digests(runtime.sink):
        yield CalendarTourTransition.model_validate_json(runtime.sink.get_blob(digest))
    yield from runtime.signed.transitions


def active_roster(runtime, packages, life):
    """Retain Turn Pro evidence even when its transition has left the live window."""
    active = {p.player_id: p for p in life.players if p.status == "active" and p.tour_entry_week is not None}
    roster = {pid: p for pid, p in historical_professionals(packages).items() if pid in active}
    transitions = tuple(_transitions(runtime))
    if [t.target_week.ordinal for t in transitions] != list(range(1, life.week.ordinal + 1)):
        raise G2IntegrityError("Nonconsecutive FAX transition history")
    entered = turn_pro_decisions_by_player(
        (d for t in transitions for d in t.turn_pro_decisions), run_id=life.run_id, branch_id=life.branch_id,
    )
    for pid, decision in entered.items():
        if pid not in active:
            continue
        if pid in roster or decision.effective_week != active[pid].tour_entry_week:
            raise ValueError("Duplicate or mistimed live Turn Pro")
        roster[pid] = SimpleNamespace(effective=decision.effective_week, fingerprint=decision.fingerprint)
    if set(roster) != set(active) or set(active).difference(p.player_id for p in runtime.world.players):
        raise ValueError("The live roster needs a complete source for each active professional")
    return roster


def batch_from(receipt, week, run_id, branch_id):
    entry = receipt.result["entry"]
    resolution = NativeEntryResolution.model_validate_json(json.dumps(entry["validation"]))
    batch = resolution.to_validated_entry_slot().to_submission_batch()
    slot = resolution.slot
    if (
        (slot.run_id, slot.branch_id, slot.week) != (run_id, branch_id, week)
        or batch is None or batch.fingerprint != entry["submission_batch_fingerprint"]
    ):
        raise G2IntegrityError("Prior native decisions differ from their submission batch")
    return batch


def _empty_decision(entry, owner):
    resolved = NativeEntryResolution.model_validate_json(json.dumps(entry["validation"]))
    slot = resolved.slot
    if (slot.run_id, slot.branch_id, slot.week) != owner or slot.decision_slot_ordinal != 1:
        raise G2IntegrityError("Foreign post-Qualification decision")
    empty = canonical_hash([])
    if (slot.decisions or resolved.validations or slot.source_entry_batch_fingerprint != empty
            or slot.source_application_decisions_fingerprint != empty
            or resolved.to_validated_entry_slot().to_submission_batch() is not None):
        raise G2IntegrityError("Unexpected post-Qualification decision")


def no_application_slot(receipt, week, run_id, branch_id, plans):
    """Validate a post-Qualification bulletin. It has no application batch to consume."""
    due = reviewed_week(plans, week)
    entry = receipt.result["entry"]
    if week.ordinal <= plans[-1].qualification.ordinal or due["main_open"] or due["qualification"]:
        raise G2IntegrityError("A live FAX application window cannot be empty")
    if (entry["main_opened"] or entry["main_closed"] or entry["fields"] or entry["announcements"]
            or entry["draws"] != list(due["draw"]) or entry["submission_batch_fingerprint"] is not None):
        raise G2IntegrityError("Unexpected post-Qualification application evidence")
    _empty_decision(entry, (run_id, branch_id, week))


def mains_from(life, receipt, ids):
    week = entry_position(life.week.calendar, life.week.ordinal - 2)
    batch = batch_from(receipt, week, life.run_id, life.branch_id)
    main = {eid: [] for eid in ids}
    players = {p.player_id: p for p in life.players}
    occupied = set()
    for row in batch.submissions:
        if row.entry_window != "main":
            continue
        player = require_active_professional(life, players, row.player_id)
        require_professional_for_entry(life, row.player_id, week)
        if (row.event_id not in main or row.submission_week != week or row.player_id in occupied
                or row.nr_tie_break_token != player.tie_break_token):
            raise G2IntegrityError("Foreign, late or repeated Main application")
        main[row.event_id].append(row)
        occupied.add(row.player_id)
    if not all(main.values()):
        raise ValueError("Missing original Main decisions")
    return main


def authority_at(runtime, week, eid, command_id):
    snapshot = runtime.ranking_at(week.ordinal)
    if snapshot is None or week.ordinal > runtime.signed.week.ordinal:
        raise ValueError("The official Main publication is unavailable")
    return TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=runtime.run_id, branch_id=runtime.branch_id, event_id=eid,
        ranking_week=week, ranking_snapshot=snapshot, adopted_by_command_id=command_id,
    )


def closure(authority, rows):
    return {
        "event_id": authority.event_id, "count": len(rows),
        "ranking": authority.ranking_snapshot_fingerprint,
        "applications": canonical_hash(sorted(s.fingerprint for s in rows)),
        "authority": authority.fingerprint,
    }


def restore_cuts(runtime, previous_week, receipt, mains):
    record = receipt.result["entry"]["main_closed"]
    records = [record] if previous_week.ordinal == 1 else record
    cuts = {eid: authority_at(runtime, previous_week, eid, receipt.command_id) for eid in mains}
    if records != [closure(cuts[eid], rows) for eid, rows in mains.items()]:
        raise G2IntegrityError("Main closure differs from the original publication or applications")
    return cuts
