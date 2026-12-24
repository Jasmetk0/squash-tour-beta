"""Finite first-slot policy for the opt-in four-Edition FAX opening only."""

from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

FIRST_DRAW_SEQUENCE = 9
PLAY_SEQUENCE = 12
FIRST_SLOT_SEQUENCE = 13
W1_DRAW_IDS = ("FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002", "FAX-ACCEPT-WT-003")
W1_PLAY_IDS = W1_DRAW_IDS[:2]


def require_first_w1_command(rt, command):
    """Three separate sanctioned Draw Saves, then exactly one reviewed slot."""
    progress = rt.header["sequence"] - FIRST_DRAW_SEQUENCE
    if (
        rt.pending
        or progress not in range(len(W1_DRAW_IDS) + 1)
        or rt.signed.week.ordinal != 0
        or rt.signed.slot_cursor
        or rt.state.week != rt.signed.week
    ):
        raise G2Unsupported("Four-Edition W1 pilot requires an exact clean opening position")
    if command.expected_saved_head != rt.head_id:
        raise G2ConflictError("Four-Edition W1 command has a stale Saved head")
    if progress < len(W1_DRAW_IDS):
        eid = W1_DRAW_IDS[progress]
        allowed = (
            command.action == "adopt-saved-draw"
            and command.edition_id in (None, eid)
            and command.data.get("event_id") == eid
        )
    else:
        allowed = command.action == "next-slot" and command.edition_id is None and not command.data
    if not allowed:
        raise G2Unsupported("Four-Edition W1 pilot requires exactly 001/002/003 Draws, then its first slot")
    return progress


def require_first_w1_successor(rt):
    """Require the executed result to reflect the exact approved stage."""
    seq = rt.header["sequence"]
    if len(rt.pending) != 1 or seq not in range(FIRST_DRAW_SEQUENCE, FIRST_SLOT_SEQUENCE):
        raise G2Unsupported("Four-Edition W1 pilot requires exactly one executed command per Save")
    progress = seq - FIRST_DRAW_SEQUENCE
    ids = tuple(a.edition.edition_id for a in rt.state.editions)
    expected = W1_DRAW_IDS[: min(progress + 1, len(W1_DRAW_IDS))]
    if (
        len(ids) != len(expected)
        or set(ids) != set(expected)
        or rt.cp.week != rt.saved.week
        or rt.state.week != rt.signed.week
        or rt.state.rankings != rt.signed.rankings
        or rt.state.transitions != rt.signed.transitions
    ):
        raise G2IntegrityError("Four-Edition W1 changed reviewed Edition or weekly authority")
    if seq != PLAY_SEQUENCE:
        if rt.cp.events or rt.state.slot_cursor:
            raise G2IntegrityError("Four-Edition W1 Draw changed the zero-game setup")
        return
    if len(rt.cp.events) != 1 or rt.state.slot_cursor != 1:
        raise G2IntegrityError("Four-Edition W1 must execute only its first slot")
    (slot,) = rt.cp.events
    if (
        not isinstance(slot, GlobalSlot)
        or slot.number != 1
        or not slot.accepted
        or len(slot.scheduled) != len(slot.accepted)
        or len({m.match_id for m in slot.accepted}) != len(slot.accepted)
        or {m.match_id for m in slot.accepted} != {m.match_id for m in slot.scheduled}
        or {m.edition_id for m in slot.scheduled} != set(W1_PLAY_IDS)
    ):
        raise G2IntegrityError(
            "Four-Edition W1 first slot must play only the two W1 Editions' exact matches"
        )
