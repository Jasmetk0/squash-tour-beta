"""Finite four-Edition W2 completion checks; no loader, writer or W3 authority."""

from dataclasses import dataclass

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.tournaments.calendar_global_slots import next_schedule
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.experiment_gen2.fax_four_w1_completion import _complete_slot
from beta_engine.experiment_gen2.fax_four_w2_draw import (
    FOUR_W2_DRAW_ID,
    FOUR_W2_PLAY_ID,
)
from beta_engine.experiment_gen2.fax_four_w2_publication import PUBLICATION_SEQUENCE
from beta_engine.experiment_gen2.fax_w1_completion import _confirmed_result
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

DRAW_SEQUENCE = PUBLICATION_SEQUENCE + 1
FIRST_SLOT_SEQUENCE = DRAW_SEQUENCE + 1
W2_SLOT_NUMBERS = (1, 2, 4, 5, 6, 7, 8)
FINAL_SEQUENCE = DRAW_SEQUENCE + len(W2_SLOT_NUMBERS) + 1


@dataclass(frozen=True, slots=True)
class FrozenFourW2:
    """Immutable pins derived only from independently replayed WT004 adoption."""

    run_id: str
    branch_id: str
    source_head: tuple[str, str]
    publication_head: tuple[str, str]
    future_text: str
    playing_text: str
    authority_text: str
    physical_prefix: tuple
    contributions_text: str


def _editions(state):
    rows = {a.edition.edition_id: a for a in state.editions}
    if set(rows) != {FOUR_W2_PLAY_ID, FOUR_W2_DRAW_ID} or len(state.editions) != 2:
        raise G2IntegrityError(
            "Four-Edition W2 completion requires exactly WT003 and WT004"
        )
    return rows[FOUR_W2_PLAY_ID], rows[FOUR_W2_DRAW_ID]


def _edition_week(a, reference):
    binding = a.canonical_binding
    if (
        binding is None
        or a.draw is None
        or type(binding.schedule) is not NativeCanonicalRoundSchedule
        or a.edition.week.calendar != reference.calendar
        or a.edition.week.season_index != 0
        or binding.source_event.event_id != a.edition.edition_id
        or binding.source_event.start_season_week != a.edition.week.week
        or binding.source_event.end_season_week != a.edition.week.week
    ):
        raise G2IntegrityError("Four-Edition W2 requires the reviewed same-week Draws")
    return a.edition.week.ordinal


def _future_text(a, week, publication):
    binding = a.canonical_binding
    if (
        _edition_week(a, week) != 2
        or (binding.saved_revision_id, binding.saved_content_hash) != publication
        or a.played_saved_head != binding.saved_revision_id
        or a.tournament_fingerprint is not None
        or a.result_confirmed
    ):
        raise G2IntegrityError("Four-Edition W2 changed its unplayed future WT004")
    return u_text(a.model_dump(mode="json"))


def _playing_text(a, week):
    if _edition_week(a, week) != 1:
        raise G2IntegrityError("Four-Edition W2 requires WT003 in the current week")
    schedule = a.canonical_binding.schedule
    if (schedule.qualification, schedule.main) != ((1, 2), (4, 5, 6, 7, 8)):
        raise G2IntegrityError(
            "Four-Edition W2 differs from its reviewed Gold schedule"
        )
    return u_text(
        a.model_dump(
            mode="json",
            exclude={"played_saved_head", "tournament_fingerprint", "result_confirmed"},
        )
    )


def _authority_text(state):
    return u_text(
        {
            "rankings": [rank.model_dump(mode="json") for rank in state.rankings],
            "transitions": [item.model_dump(mode="json") for item in state.transitions],
            "lifecycle": state.lifecycle_fingerprint,
        }
    )


def _physical_prefix(rt):
    # Closed roots commit all old physical pages and tail; unchanged open
    # windows commit Official evidence and Health/lifecycle without inflation.
    return (
        tuple(sorted((name, seq.root) for name, seq in rt.closed.items())),
        tuple(
            (name, tuple(rt.windows[name].digests))
            for name in (
                "tour.rankings",
                "tour.transitions",
                "lifecycle.states",
                "health.states",
            )
        ),
        tuple(rt.windows["cp.events"].digests[:1]),
    )


def _played(state, checkpoint):
    week = state.week
    if (
        (week.season_index, week.week, week.ordinal) != (0, 2, 1)
        or checkpoint.week != week
        or not checkpoint.events
        or not isinstance(checkpoint.events[0], CalendarNativeSportingWeek)
        or checkpoint.events[0].advance.target_week != week
        or len(state.rankings) != 2
        or len(state.transitions) != 1
    ):
        raise G2IntegrityError("Four-Edition W2 changed its original published week")
    slots = checkpoint.events[1:]
    if len(slots) > len(W2_SLOT_NUMBERS):
        raise G2IntegrityError("Four-Edition W2 exceeds its reviewed Gold slots")
    for slot, number in zip(slots, W2_SLOT_NUMBERS):
        _complete_slot(slot, number, week, {FOUR_W2_PLAY_ID})
    cursor = W2_SLOT_NUMBERS[len(slots) - 1] if slots else 0
    if state.slot_cursor != cursor:
        raise G2IntegrityError(
            "Four-Edition W2 does not name its last actual Gold slot"
        )
    return len(slots)


def freeze_four_w2_before_first_slot(rt):
    """Call after seq24 is independently replayed and its signed binding set."""
    head = (rt.head_id, rt.head_root)
    publication = rt._w2_publication
    if (
        rt.header["sequence"] != DRAW_SEQUENCE
        or head not in rt._fax_review_heads
        or publication not in rt._fax_review_heads
        or publication != (rt.header["parent_revision_id"], rt.header["parent_root"])
        or rt.pending
        or rt.state != rt.signed
        or rt.cp != rt.saved
        or _played(rt.signed, rt.saved)
    ):
        raise G2IntegrityError("Four-Edition W2 must freeze WT004 at verified seq24")
    current, future = _editions(rt.signed)
    binding = current.canonical_binding
    playing_text = _playing_text(current, rt.signed.week)
    if (
        (binding.saved_revision_id, binding.saved_content_hash) != rt._w2_earlier_wt003
        or rt._w2_earlier_wt003 not in rt._fax_review_heads
        or current.played_saved_head != binding.saved_revision_id
        or current.result_confirmed
        or current.tournament_fingerprint is not None
        or rt.saved.tournaments
    ):
        raise G2IntegrityError(
            "Four-Edition W2 must freeze the original unplayed WT003"
        )
    return FrozenFourW2(
        rt.run_id,
        rt.branch_id,
        head,
        publication,
        _future_text(future, rt.signed.week, publication),
        playing_text,
        _authority_text(rt.signed),
        _physical_prefix(rt),
        u_text(rt.summary["ranking_results"]),
    )


def _frame(rt, frozen, *, state, checkpoint):
    if (
        type(frozen) is not FrozenFourW2
        or (frozen.run_id, frozen.branch_id) != (rt.run_id, rt.branch_id)
        or frozen.source_head not in rt._fax_review_heads
        or frozen.publication_head != rt._w2_publication
        or _physical_prefix(rt) != frozen.physical_prefix
        or u_text(rt.summary["ranking_results"]) != frozen.contributions_text
        or _authority_text(state) != frozen.authority_text
    ):
        raise G2IntegrityError(
            "Four-Edition W2 changed its W1 history or Official authority"
        )
    current, future = _editions(state)
    if _future_text(future, state.week, frozen.publication_head) != frozen.future_text:
        raise G2IntegrityError("Four-Edition W2 changed the exact Saved WT004 bytes")
    if _playing_text(current, state.week) != frozen.playing_text:
        raise G2IntegrityError("Four-Edition W2 changed the reviewed WT003 Draw")
    return current, _played(state, checkpoint)


def require_four_w2_first_slot_preserved(rt, *, frozen):
    """Extra check on the existing seq24→25 candidate; no writer or policy."""
    current, played = _frame(rt, frozen, state=rt.state, checkpoint=rt.cp)
    if (
        rt.header["sequence"] != DRAW_SEQUENCE
        or played != 1
        or rt.cp.events[:-1] != rt.saved.events
        or current.result_confirmed
        or current.tournament_fingerprint is not None
    ):
        raise G2IntegrityError("Four-Edition W2 must append its exact first slot")


def _position(rt, frozen):
    current, played = _frame(rt, frozen, state=rt.signed, checkpoint=rt.saved)
    if (
        not FIRST_SLOT_SEQUENCE <= rt.header["sequence"] <= FINAL_SEQUENCE
        or not played
        or rt.header["sequence"]
        != DRAW_SEQUENCE + played + int(current.result_confirmed)
        or (current.result_confirmed and played != len(W2_SLOT_NUMBERS))
    ):
        raise G2IntegrityError("Four-Edition W2 does not extend the exact first slot")
    return current, played


def _step(rt, command, frozen):
    current, played = _position(rt, frozen)
    if rt.header["sequence"] == FINAL_SEQUENCE:
        raise G2Unsupported(
            "Four-Edition W2 is complete; no W3 operation is authorized"
        )
    if command.expected_saved_head != rt.head_id:
        raise G2ConflictError(
            "Four-Edition W2 completion command has a stale Saved head"
        )
    if command.data:
        raise G2Unsupported("Four-Edition W2 cannot change command inputs")
    if command.action == "next-slot" and command.edition_id is None:
        number, due, opened = next_schedule(rt.signed, rt.saved)
        if (
            played >= len(W2_SLOT_NUMBERS)
            or number != W2_SLOT_NUMBERS[played]
            or opened is not None
            or not due
            or any(a is not current or not ids for a, _, ids in due)
        ):
            raise G2Unsupported(
                "Stock scheduler does not offer the exact next Gold slot"
            )
        return number, None
    if command.action == "confirm-result" and command.edition_id == FOUR_W2_PLAY_ID:
        if played != len(W2_SLOT_NUMBERS) or next_schedule(rt.signed, rt.saved) != (
            None,
            (),
            None,
        ):
            raise G2Unsupported(
                "Complete every actual WT003 slot before confirming its result"
            )
        return None, _confirmed_result(rt, current)
    raise G2Unsupported(
        "Four-Edition W2 permits only its next slot or WT003 confirmation"
    )


def require_four_w2_completion_command(rt, command, *, frozen):
    """Check a clean Saved command before invoking stock Preview or Execute."""
    if rt.pending or rt.state != rt.signed or rt.cp != rt.saved:
        raise G2Unsupported(
            "Four-Edition W2 completion requires a clean Saved position"
        )
    return _step(rt, command, frozen)


def require_four_w2_completion_successor(rt, *, frozen):
    """Check one executed stock command before Save or in independent replay."""
    if len(rt.pending) != 1:
        raise G2Unsupported(
            "Four-Edition W2 completion requires one executed command per Save"
        )
    ((request, _),) = rt.pending
    command = CalendarTourCommand.model_validate(request["command"])
    number, results = _step(rt, command, frozen)
    current, _ = _frame(rt, frozen, state=rt.state, checkpoint=rt.cp)
    if (
        len(rt.state.receipts) != len(rt.signed.receipts) + 1
        or rt.state.receipts[:-1] != rt.signed.receipts
    ):
        raise G2IntegrityError("Four-Edition W2 changed its signed command history")
    receipt = rt.state.receipts[-1]
    if receipt.command_id != command.command_id or receipt.request[
        "command"
    ] != command.model_dump(mode="json"):
        raise G2IntegrityError(
            "Four-Edition W2 receipt differs from the executed command"
        )
    before, _ = _editions(rt.signed)
    if number is not None:
        if (
            len(rt.cp.events) != len(rt.saved.events) + 1
            or rt.cp.events[:-1] != rt.saved.events
            or rt.state.slot_cursor != number
            or current.result_confirmed != before.result_confirmed
        ):
            raise G2IntegrityError(
                "Four-Edition W2 must append exactly one stock match slot"
            )
        return
    if (
        rt.cp != rt.saved
        or rt.state.slot_cursor != rt.signed.slot_cursor
        or current != before.model_copy(update={"result_confirmed": True})
        or receipt.result.get("results") != results
    ):
        raise G2IntegrityError(
            "Four-Edition W2 result differs from the exact WT003 contributions"
        )


def require_complete_four_w2(rt, *, frozen):
    """Recognize only the fully replayed final completion, never W3."""
    current, played = _position(rt, frozen)
    if (
        rt.header["sequence"] != FINAL_SEQUENCE
        or played != len(W2_SLOT_NUMBERS)
        or not current.result_confirmed
        or not current.tournament_fingerprint
        or rt.pending
        or rt.state != rt.signed
        or rt.cp != rt.saved
    ):
        raise G2Unsupported(
            "Four-Edition W2 has not reached its exact final Saved position"
        )
