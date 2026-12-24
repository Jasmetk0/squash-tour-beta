"""Finite four-Edition W1 completion policy, without a loader or writer."""

from dataclasses import dataclass

from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalSlot,
    next_schedule,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import (
    FIRST_SLOT_SEQUENCE,
    PLAY_SEQUENCE,
    W1_DRAW_IDS,
    W1_PLAY_IDS,
)
from beta_engine.experiment_gen2.fax_w1_completion import _confirmed_result
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

FINAL_SEQUENCE = 22
FUTURE_EDITION_ID = W1_DRAW_IDS[-1]
_W1_SLOT_NUMBERS = tuple(range(1, 9))


@dataclass(frozen=True, slots=True)
class FrozenW2Edition:
    """Immutable bytes of verified 003 before any W1 slot, not a mutable DTO."""

    run_id: str
    branch_id: str
    source_head: tuple[str, str]
    canonical_text: str


def _editions(state):
    rows = {a.edition.edition_id: a for a in state.editions}
    if set(rows) != set(W1_DRAW_IDS) or len(state.editions) != len(W1_DRAW_IDS):
        raise G2IntegrityError("Four-Edition W1 lacks exactly the three adopted Draws")
    return rows


def _future_text(state):
    edition = _editions(state)[FUTURE_EDITION_ID]
    binding = edition.canonical_binding
    if (
        binding is None
        or edition.draw is None
        or type(binding.schedule) is not NativeCanonicalRoundSchedule
        or edition.edition.week.ordinal != 1
        or edition.edition.week.calendar != state.week.calendar
        or binding.source_event.event_id != FUTURE_EDITION_ID
        or binding.source_event.start_season_week != 2
        or binding.source_event.end_season_week != 2
        # Canonical adoption records its original Saved head in both
        # identity fields. Actual play is represented by the tournament
        # fingerprint and replayed slots, not by this legacy-named field.
        or edition.played_saved_head != binding.saved_revision_id
        or edition.tournament_fingerprint is not None
        or edition.result_confirmed
    ):
        raise G2IntegrityError(
            "Four-Edition W1 requires the original unplayed, unconfirmed W2 Edition 003"
        )
    return u_text(edition.model_dump(mode="json"))


def freeze_w2_edition_before_first_slot(rt):
    """Call only after independently replaying the third Draw Save at sequence 12."""
    head = (rt.head_id, rt.head_root)
    if (
        rt.header["sequence"] != PLAY_SEQUENCE
        or head not in rt._fax_review_heads
        or rt.pending
        or rt.state != rt.signed
        or rt.cp != rt.saved
        or rt.signed.week.ordinal
        or rt.signed.slot_cursor
        or rt.saved.events
    ):
        raise G2IntegrityError(
            "Four-Edition W1 must freeze 003 at the exact pre-slot Saved position"
        )
    return FrozenW2Edition(rt.run_id, rt.branch_id, head, _future_text(rt.signed))


def require_unchanged_w2_edition(rt, frozen, *, state):
    """Guard signed state, an executed candidate, or the first-slot successor."""
    if (
        type(frozen) is not FrozenW2Edition
        or (frozen.run_id, frozen.branch_id) != (rt.run_id, rt.branch_id)
        or frozen.source_head not in rt._fax_review_heads
        or _future_text(state) != frozen.canonical_text
    ):
        raise G2IntegrityError(
            "Four-Edition W1 changed the exact Saved bytes of future Edition 003"
        )


def _reviewed_slots(editions, week):
    slots = {}
    for eid in W1_PLAY_IDS:
        edition = editions[eid]
        binding = edition.canonical_binding
        if (
            binding is None
            or edition.draw is None
            or type(binding.schedule) is not NativeCanonicalRoundSchedule
            or edition.edition.week != week
            or binding.source_event.event_id != eid
            or binding.source_event.start_season_week != 1
            or binding.source_event.end_season_week != 1
        ):
            raise G2IntegrityError(
                "Four-Edition W1 requires the reviewed same-week pair"
            )
        for number in (*binding.schedule.qualification, *binding.schedule.main):
            slots.setdefault(number, set()).add(eid)
    if set(slots) != set(_W1_SLOT_NUMBERS):
        raise G2IntegrityError(
            "Four-Edition W1 differs from its reviewed eight-slot schedule"
        )
    return slots


def _complete_slot(event, number, week, planned_editions):
    if (
        not isinstance(event, GlobalSlot)
        or event.number != number
        or event.week != week
        or not event.accepted
        or len(event.scheduled) != len(event.accepted)
        or len(event.accepted) != len({m.match_id for m in event.accepted})
        or {m.match_id for m in event.accepted} != {m.match_id for m in event.scheduled}
        or any(m.edition_id not in planned_editions for m in event.scheduled)
    ):
        raise G2IntegrityError(
            "Four-Edition W1 contains a partial, foreign or out-of-order slot"
        )


def _saved_position(rt, frozen):
    require_unchanged_w2_edition(rt, frozen, state=rt.signed)
    week = rt.signed.week
    editions = _editions(rt.signed)
    slots = _reviewed_slots(editions, week)
    played = len(rt.saved.events)
    confirmed = sum(editions[eid].result_confirmed for eid in W1_PLAY_IDS)
    if (
        not FIRST_SLOT_SEQUENCE <= rt.header["sequence"] <= FINAL_SEQUENCE
        or week.ordinal != 0
        or rt.signed.transitions
        or len(rt.signed.rankings) != 1
        or rt.saved.week != week
        or not 1 <= played <= len(_W1_SLOT_NUMBERS)
        or rt.signed.slot_cursor != played
        or rt.header["sequence"] != PLAY_SEQUENCE + played + confirmed
        or (confirmed and played != len(_W1_SLOT_NUMBERS))
    ):
        raise G2IntegrityError(
            "Four-Edition W1 does not extend its exact verified first slot"
        )
    for number, slot in enumerate(rt.saved.events, start=1):
        _complete_slot(slot, number, week, slots[number])
    return editions, slots, played, confirmed


def _require_step(rt, command, frozen):
    editions, slots, played, confirmed = _saved_position(rt, frozen)
    if rt.header["sequence"] == FINAL_SEQUENCE:
        raise G2Unsupported(
            "Four-Edition W1 is complete; no W2 operation is authorized"
        )
    if command.expected_saved_head != rt.head_id:
        raise G2ConflictError(
            "Four-Edition W1 completion command has a stale Saved head"
        )
    if (
        command.action == "next-slot"
        and command.edition_id is None
        and not command.data
    ):
        number, due, opened = next_schedule(rt.signed, rt.saved)
        if (
            confirmed
            or number != played + 1
            or number not in slots
            or opened is not None
            or not due
            or any(a.edition.edition_id not in slots[number] for a, _, _ in due)
        ):
            raise G2Unsupported(
                "Stock scheduler does not offer the exact next reviewed W1 slot"
            )
        return number, None
    if (
        command.action == "confirm-result"
        and command.edition_id in W1_PLAY_IDS
        and not command.data
    ):
        if played != len(_W1_SLOT_NUMBERS) or next_schedule(rt.signed, rt.saved) != (
            None,
            (),
            None,
        ):
            raise G2Unsupported(
                "Play every reviewed W1 slot before confirming either W1 result"
            )
        return None, _confirmed_result(rt, editions[command.edition_id])
    raise G2Unsupported(
        "Four-Edition W1 completion permits only the next slot or 001/002 results"
    )


def require_four_w1_completion_command(rt, command, *, frozen):
    """Check a clean Saved command before invoking stock Preview or Execute."""
    if rt.pending or rt.state != rt.signed or rt.cp != rt.saved:
        raise G2Unsupported(
            "Four-Edition W1 completion requires a clean Saved position"
        )
    return _require_step(rt, command, frozen)


def require_four_w1_completion_successor(rt, *, frozen):
    """Inspect one executed stock command before Save; perform no writes."""
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

    if len(rt.pending) != 1:
        raise G2Unsupported(
            "Four-Edition W1 completion requires one executed command per Save"
        )
    ((request, _),) = rt.pending
    command = CalendarTourCommand.model_validate(request["command"])
    number, results = _require_step(rt, command, frozen)
    require_unchanged_w2_edition(rt, frozen, state=rt.state)
    if (
        rt.state.week != rt.signed.week
        or rt.cp.week != rt.saved.week
        or rt.state.rankings != rt.signed.rankings
        or rt.state.transitions != rt.signed.transitions
    ):
        raise G2IntegrityError(
            "Four-Edition W1 cannot advance or publish Official rankings"
        )
    if (
        len(rt.state.receipts) != len(rt.signed.receipts) + 1
        or rt.state.receipts[:-1] != rt.signed.receipts
    ):
        raise G2IntegrityError("Four-Edition W1 changed its signed command history")
    receipt = rt.state.receipts[-1]
    if receipt.command_id != command.command_id or receipt.request[
        "command"
    ] != command.model_dump(mode="json"):
        raise G2IntegrityError(
            "Four-Edition W1 receipt differs from the executed command"
        )
    if number is not None:
        if (
            len(rt.cp.events) != len(rt.saved.events) + 1
            or rt.cp.events[:-1] != rt.saved.events
            or rt.state.slot_cursor != number
        ):
            raise G2IntegrityError(
                "Four-Edition W1 must append exactly one stock match slot"
            )
        before, after = _editions(rt.signed), _editions(rt.state)
        for eid in W1_PLAY_IDS:
            # Stock Next Slot may only add a played head and terminal result
            # fingerprint; confirmation and Draw changes have their own rules.
            if (
                after[eid].model_copy(
                    update={
                        "played_saved_head": before[eid].played_saved_head,
                        "tournament_fingerprint": before[eid].tournament_fingerprint,
                    }
                )
                != before[eid]
            ):
                raise G2IntegrityError(
                    "Four-Edition W1 slot changed the signed Draw or confirmed a result"
                )
        _complete_slot(
            rt.cp.events[-1],
            number,
            rt.signed.week,
            _reviewed_slots(_editions(rt.signed), rt.signed.week)[number],
        )
        return
    expected = tuple(
        authority.model_copy(update={"result_confirmed": True})
        if authority.edition.edition_id == command.edition_id
        else authority
        for authority in rt.signed.editions
    )
    if (
        rt.cp != rt.saved
        or rt.state.editions != expected
        or rt.state.slot_cursor != rt.signed.slot_cursor
        or receipt.result.get("results") != results
    ):
        raise G2IntegrityError(
            "Four-Edition W1 result differs from the exact terminal contributions"
        )


def require_complete_four_w1(rt, *, frozen):
    """Recognize only the fully replayed final completion, never W2 play."""
    _, _, played, confirmed = _saved_position(rt, frozen)
    if (
        rt.header["sequence"] != FINAL_SEQUENCE
        or played != len(_W1_SLOT_NUMBERS)
        or confirmed != len(W1_PLAY_IDS)
        or rt.pending
        or rt.state != rt.signed
        or rt.cp != rt.saved
    ):
        raise G2Unsupported(
            "Four-Edition W1 has not reached its exact final Saved position"
        )
