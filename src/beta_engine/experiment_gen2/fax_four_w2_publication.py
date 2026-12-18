"""Finite four-Edition W2 publication checks; no loader, writer or W2 play."""

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.tournaments.calendar_global_slots import next_schedule
from beta_engine.domain.tournaments.calendar_tour import published_edition_results
from beta_engine.experiment_gen2.fax_four_w1_completion import (
    FINAL_SEQUENCE as SOURCE_SEQUENCE,
)
from beta_engine.experiment_gen2.fax_four_w1_completion import (
    FUTURE_EDITION_ID,
    FrozenW2Edition,
    _saved_position,
    require_complete_four_w1,
)
from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import W1_PLAY_IDS
from beta_engine.experiment_gen2.fax_w2_publication import _check_preserved_w1
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

PUBLICATION_SEQUENCE = SOURCE_SEQUENCE + 1


def _terminal_source(rt, *, frozen, executed=False):
    if executed:
        # The header is still seq22. This verifier reads the real signed
        # predecessor, not the new in-memory W2 frame or the current pointer.
        _, _, played, confirmed = _saved_position(rt, frozen)
        if played != 8 or confirmed != len(W1_PLAY_IDS):
            raise G2IntegrityError("Four-Edition publication requires complete W1")
    else:
        require_complete_four_w1(rt, frozen=frozen)
    if next_schedule(rt.signed, rt.saved) != (None, (), None):
        raise G2IntegrityError("Four-Edition publication has unresolved W1 matches")
    editions = {
        a.edition.edition_id: a
        for a in rt.signed.editions
        if a.edition.edition_id in W1_PLAY_IDS
    }
    matches = {event.tournament_id: event for event in rt.saved.tournaments}
    if (
        len(rt.saved.tournaments) != len(W1_PLAY_IDS)
        or set(matches) != set(W1_PLAY_IDS)
        or any(
            not a.played_saved_head or not a.tournament_fingerprint
            for a in editions.values()
        )
    ):
        raise G2IntegrityError(
            "Four-Edition publication lacks the exact two W1 results"
        )
    return editions, matches


def _require_command(rt, command):
    if command.expected_saved_head != rt.head_id:
        raise G2ConflictError("Four-Edition publication command has a stale Saved head")
    if command.action != "transition" or command.edition_id is not None or command.data:
        raise G2Unsupported(
            "Four-Edition publication allows one ordinary Week Transition"
        )


def require_four_w2_publication_command(rt, command, *, frozen):
    """Fence Preview/Execute at the exact independently replayed clean seq22."""
    if rt.header["sequence"] != SOURCE_SEQUENCE:
        raise G2Unsupported("Four-Edition publication requires exact Saved sequence 22")
    _require_command(rt, command)
    _terminal_source(rt, frozen=frozen)


def _require_w2_position(rt, *, frozen):
    state = rt.state
    if (
        type(frozen) is not FrozenW2Edition
        or (frozen.run_id, frozen.branch_id) != (rt.run_id, rt.branch_id)
        or frozen.source_head not in rt._fax_review_heads
        or (state.week.season_index, state.week.week, state.week.ordinal) != (0, 2, 1)
        or state.week != rt.cp.week
        or state.slot_cursor
        or len(state.editions) != 1
        or rt.cp.tournaments
        or len(rt.cp.events) != 1
        or not isinstance(rt.cp.events[0], CalendarNativeSportingWeek)
    ):
        raise G2IntegrityError(
            "Four-Edition publication must leave only unplayed W2 Edition 003"
        )
    (future,) = state.editions
    if (
        future.edition.edition_id != FUTURE_EDITION_ID
        or future.edition.week != state.week
        or u_text(future.model_dump(mode="json")) != frozen.canonical_text
    ):
        raise G2IntegrityError(
            "Four-Edition publication changed the original W2 Edition 003"
        )
    number, due, opened = next_schedule(state, rt.cp)
    schedule = future.canonical_binding.schedule
    if (
        opened is not None
        or number not in (*schedule.qualification, *schedule.main)
        or not due
        or any(a is not future or not players for a, _, players in due)
    ):
        raise G2IntegrityError(
            "Four-Edition publication does not offer only stock W2 Edition 003"
        )


def require_four_w2_publication_successor(rt, *, frozen):
    """Check stock candidate after W1 closes, before Save or during replay."""
    if rt.header["sequence"] != SOURCE_SEQUENCE or len(rt.pending) != 1:
        raise G2Unsupported(
            "Four-Edition publication requires one executed Week Transition"
        )
    ((request, _),) = rt.pending
    command = CalendarTourCommand.model_validate(request["command"])
    _require_command(rt, command)
    editions, matches = _terminal_source(rt, frozen=frozen, executed=True)
    _require_w2_position(rt, frozen=frozen)
    source, target = rt.signed.week, rt.state.week
    if (
        target.calendar != source.calendar
        or "k27" not in rt.summary
        or len(rt.state.transitions) != 1
        or len(rt.state.rankings) != 2
        or rt.state.rankings[0] != rt.signed.rankings[0]
        or len(rt.state.receipts) != 1
    ):
        raise G2IntegrityError(
            "Four-Edition publication must append one exact W2 ranking and command"
        )
    (transition,) = rt.state.transitions
    rank = rt.state.rankings[-1]
    event = transition.public_event
    (advance,) = rt.cp.events
    (receipt,) = rt.state.receipts
    announced = [
        a.edition.edition_id
        for a in rt.signed.editions
        if a.edition.announcement_week.ordinal == target.ordinal
    ]
    if (
        receipt.command_id != command.command_id
        or receipt.request["command"] != command.model_dump(mode="json")
        or transition.completed_week != source
        or transition.target_week != target
        or transition.command_id != command.command_id
        or advance.advance.completed_week != source
        or advance.advance.target_week != target
        or transition.sporting_advance_fingerprint != advance.advance.fingerprint
        or rt.lifecycle.get(1) is None
        or rt.lifecycle[1].week != target
        or advance.lifecycle_fingerprint != rt.lifecycle[1].fingerprint
        or rt.state.lifecycle_fingerprint != rt.lifecycle[1].fingerprint
        or rt.health.week != target
        or advance.health_fingerprint != rt.health.fingerprint
        or transition.health_fingerprint != rt.health.fingerprint
        or (rank.run_id, rank.branch_id) != (rt.run_id, rt.branch_id)
        or (rank.week.season_index, rank.week.week) != (0, 2)
        or transition.ranking_fingerprint != rank.fingerprint
        or event.get("kind") != "week_transition_completed"
        or event.get("source_command_id") != command.command_id
        or event.get("ranking_fingerprint") != rank.fingerprint
        or event.get("week") != target.model_dump(mode="json")
        or event.get("announced_edition_ids") != announced
    ):
        raise G2IntegrityError(
            "Four-Edition publication has foreign W2 transition evidence"
        )
    _check_preserved_w1(rt)
    expected = {
        eid: [
            r.model_dump(mode="json")
            for r in published_edition_results(edition, matches[eid], rt.clock)
        ]
        for eid, edition in editions.items()
    }
    recorded = rt.summary["ranking_results"]
    if (
        any(not rows for rows in expected.values())
        or len(recorded) != len(expected)
        or {row["edition_id"]: row["results"] for row in recorded} != expected
    ):
        raise G2IntegrityError(
            "Four-Edition publication changed stock W1 point contributions"
        )


def require_published_four_w2(rt, *, frozen):
    """Recognize seq23 only after the independent replay checked its successor."""
    if (
        rt.header["sequence"] != PUBLICATION_SEQUENCE
        or rt.pending
        or rt.state != rt.signed
        or rt.cp != rt.saved
    ):
        raise G2Unsupported(
            "Four-Edition W2 has not reached its exact final Saved position"
        )
    _require_w2_position(rt, frozen=frozen)
