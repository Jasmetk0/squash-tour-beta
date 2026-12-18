"""Finite four-Edition W3 completion policy. No runtime or W4 authority."""

from dataclasses import dataclass

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.tournaments.calendar_global_slots import next_schedule
from beta_engine.experiment_gen2.fax_four_w1_completion import _complete_slot
from beta_engine.experiment_gen2.fax_four_w2_completion import (
    _authority_text,
    _edition_week,
    _physical_prefix,
)
from beta_engine.experiment_gen2.fax_four_w2_draw import FOUR_W2_DRAW_ID
from beta_engine.experiment_gen2.fax_four_w3_publication import (
    PUBLICATION_SEQUENCE,
    require_published_four_w3,
)
from beta_engine.experiment_gen2.fax_w1_completion import _confirmed_result
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

W3_EDITION_ID = FOUR_W2_DRAW_ID
W3_SLOT_NUMBERS = (1, 2, 3, 4, 5, 6, 7, 8)
FINAL_SEQUENCE = PUBLICATION_SEQUENCE + len(W3_SLOT_NUMBERS) + 1


@dataclass(frozen=True, slots=True)
class FrozenFourW3:
    """Immutable seq33 evidence, valid only in its independently replayed lineage."""

    run_id: str
    branch_id: str
    source_head: tuple[str, str]
    playing_text: str
    authority_text: str
    physical_prefix: tuple
    contributions_text: str


def _playing(state):
    if (
        len(state.editions) != 1
        or state.editions[0].edition.edition_id != W3_EDITION_ID
    ):
        raise G2IntegrityError("Four-Edition W3 requires exactly the retained WT004")
    (authority,) = state.editions
    if _edition_week(authority, state.week) != 2:
        raise G2IntegrityError("Four-Edition W3 requires WT004 in the current week")
    binding = authority.canonical_binding
    if binding.source_event.category != "PLATINUM" or (
        binding.schedule.qualification,
        binding.schedule.main,
    ) != ((1, 2, 3), (4, 5, 6, 7, 8)):
        raise G2IntegrityError(
            "Four-Edition W3 differs from its reviewed Platinum schedule"
        )
    return authority


def _playing_text(authority):
    return u_text(
        authority.model_dump(
            mode="json",
            exclude={"played_saved_head", "tournament_fingerprint", "result_confirmed"},
        )
    )


def _played(state, checkpoint):
    week = state.week
    if (
        (week.season_index, week.week, week.ordinal) != (0, 3, 2)
        or checkpoint.week != week
        or not checkpoint.events
        or not isinstance(checkpoint.events[0], CalendarNativeSportingWeek)
        or checkpoint.events[0].advance.target_week != week
        or len(state.rankings) != 2
        or len(state.transitions) != 1
    ):
        raise G2IntegrityError("Four-Edition W3 changed its original published week")
    slots = checkpoint.events[1:]
    if len(slots) > len(W3_SLOT_NUMBERS):
        raise G2IntegrityError("Four-Edition W3 exceeds its reviewed Platinum slots")
    for slot, number in zip(slots, W3_SLOT_NUMBERS):
        _complete_slot(slot, number, week, {W3_EDITION_ID})
    cursor = W3_SLOT_NUMBERS[len(slots) - 1] if slots else 0
    if state.slot_cursor != cursor:
        raise G2IntegrityError(
            "Four-Edition W3 does not name its last actual Platinum slot"
        )
    return len(slots)


def freeze_four_w3_at_publication(rt, *, frozen_w2):
    """Call only after the actual W3 publication is independently replayed."""
    require_published_four_w3(rt, frozen=frozen_w2)
    head = (rt.head_id, rt.head_root)
    authority = _playing(rt.signed)
    binding = authority.canonical_binding
    if (
        head not in rt._fax_review_heads
        or (binding.saved_revision_id, binding.saved_content_hash)
        != frozen_w2.publication_head
        or authority.played_saved_head != binding.saved_revision_id
        or authority.tournament_fingerprint is not None
        or authority.result_confirmed
        or rt.saved.tournaments
        or _played(rt.signed, rt.saved)
    ):
        raise G2IntegrityError("Four-Edition W3 must freeze WT004 at verified seq33")
    return FrozenFourW3(
        rt.run_id,
        rt.branch_id,
        head,
        _playing_text(authority),
        _authority_text(rt.signed),
        _physical_prefix(rt),
        u_text(rt.summary["ranking_results"]),
    )


def _frame(rt, frozen, *, state, checkpoint):
    if (
        type(frozen) is not FrozenFourW3
        or (frozen.run_id, frozen.branch_id) != (rt.run_id, rt.branch_id)
        or frozen.source_head not in rt._fax_review_heads
        or _physical_prefix(rt) != frozen.physical_prefix
        or u_text(rt.summary["ranking_results"]) != frozen.contributions_text
        or _authority_text(state) != frozen.authority_text
    ):
        raise G2IntegrityError(
            "Four-Edition W3 changed its W1/W2 history or Official authority"
        )
    authority = _playing(state)
    if _playing_text(authority) != frozen.playing_text:
        raise G2IntegrityError("Four-Edition W3 changed the reviewed WT004 Draw")
    return authority, _played(state, checkpoint)


def logical_w3_sequence(rt):
    restored_at = getattr(rt, "_w3_restore_sequence", None)
    if restored_at is None:
        return rt.header["sequence"]
    return PUBLICATION_SEQUENCE + rt.header["sequence"] - restored_at


def _position(rt, frozen):
    authority, played = _frame(rt, frozen, state=rt.signed, checkpoint=rt.saved)
    if (
        not PUBLICATION_SEQUENCE <= logical_w3_sequence(rt) <= FINAL_SEQUENCE
        or logical_w3_sequence(rt)
        != PUBLICATION_SEQUENCE + played + int(authority.result_confirmed)
        or (authority.result_confirmed and played != len(W3_SLOT_NUMBERS))
    ):
        raise G2IntegrityError("Four-Edition W3 does not extend the exact publication")
    return authority, played


def _step(rt, command, frozen):
    authority, played = _position(rt, frozen)
    if logical_w3_sequence(rt) == FINAL_SEQUENCE:
        raise G2Unsupported(
            "Four-Edition W3 is complete; no W4 operation is authorized"
        )
    if command.expected_saved_head != rt.head_id:
        raise G2ConflictError(
            "Four-Edition W3 completion command has a stale Saved head"
        )
    if command.data:
        raise G2Unsupported("Four-Edition W3 cannot change command inputs")
    if command.action == "next-slot" and command.edition_id is None:
        number, due, opened = next_schedule(rt.signed, rt.saved)
        if (
            played >= len(W3_SLOT_NUMBERS)
            or number != W3_SLOT_NUMBERS[played]
            or opened is not None
            or not due
            or any(a is not authority or not ids for a, _, ids in due)
        ):
            raise G2Unsupported(
                "Stock scheduler does not offer the exact next Platinum slot"
            )
        return number, None
    if command.action == "confirm-result" and command.edition_id == W3_EDITION_ID:
        if played != len(W3_SLOT_NUMBERS) or next_schedule(rt.signed, rt.saved) != (
            None,
            (),
            None,
        ):
            raise G2Unsupported(
                "Complete every actual WT004 slot before confirming its result"
            )
        return None, _confirmed_result(rt, authority)
    raise G2Unsupported(
        "Four-Edition W3 permits only its next slot or WT004 confirmation"
    )


def require_four_w3_completion_command(rt, command, *, frozen):
    """Check a clean Saved command before invoking stock Preview or Execute."""
    if rt.pending or rt.state != rt.signed or rt.cp != rt.saved:
        raise G2Unsupported(
            "Four-Edition W3 completion requires a clean Saved position"
        )
    return _step(rt, command, frozen)


def require_four_w3_completion_successor(rt, *, frozen):
    """Inspect one executed stock command before Save or in independent replay."""
    if len(rt.pending) != 1:
        raise G2Unsupported(
            "Four-Edition W3 completion requires one executed command per Save"
        )
    ((request, _),) = rt.pending
    command = CalendarTourCommand.model_validate(request["command"])
    number, results = _step(rt, command, frozen)
    authority, _ = _frame(rt, frozen, state=rt.state, checkpoint=rt.cp)
    if (
        len(rt.state.receipts) != len(rt.signed.receipts) + 1
        or rt.state.receipts[:-1] != rt.signed.receipts
    ):
        raise G2IntegrityError("Four-Edition W3 changed its signed command history")
    receipt = rt.state.receipts[-1]
    if receipt.command_id != command.command_id or receipt.request[
        "command"
    ] != command.model_dump(mode="json"):
        raise G2IntegrityError(
            "Four-Edition W3 receipt differs from the executed command"
        )
    before = _playing(rt.signed)
    if number is not None:
        if (
            len(rt.cp.events) != len(rt.saved.events) + 1
            or rt.cp.events[:-1] != rt.saved.events
            or rt.state.slot_cursor != number
            or authority.result_confirmed != before.result_confirmed
        ):
            raise G2IntegrityError(
                "Four-Edition W3 must append exactly one stock match slot"
            )
        return
    if (
        rt.cp != rt.saved
        or rt.state.slot_cursor != rt.signed.slot_cursor
        or authority != before.model_copy(update={"result_confirmed": True})
        or receipt.result.get("results") != results
    ):
        raise G2IntegrityError(
            "Four-Edition W3 result differs from the exact WT004 contributions"
        )


def require_complete_four_w3(rt, *, frozen):
    """Recognize only fully replayed final completion, never W4."""
    authority, played = _position(rt, frozen)
    if (
        logical_w3_sequence(rt) != FINAL_SEQUENCE
        or played != len(W3_SLOT_NUMBERS)
        or not authority.result_confirmed
        or not authority.tournament_fingerprint
        or rt.pending
        or rt.state != rt.signed
        or rt.cp != rt.saved
    ):
        raise G2Unsupported(
            "Four-Edition W3 has not reached its exact final Saved position"
        )
