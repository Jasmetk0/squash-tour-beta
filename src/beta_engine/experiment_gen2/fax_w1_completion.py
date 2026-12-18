"""Experimental W1 fence. Sporting inference and awards remain stock rules."""

from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalSlot,
    next_schedule,
)
from beta_engine.domain.tournaments.calendar_tour import edition_results
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported


def _reviews(rt):
    editions = {a.edition.edition_id: a for a in rt.signed.editions}
    if set(editions) != set(rt._fax_draws) or len(rt.signed.editions) != 2:
        raise G2IntegrityError(
            "Experimental W1 completion requires only the original Saved pair"
        )
    slots = {}
    for eid, authority in editions.items():
        binding = authority.canonical_binding
        if (
            binding is None
            or not isinstance(binding.schedule, NativeCanonicalRoundSchedule)
            or authority.edition.week.ordinal != 0
            or binding.source_event.start_season_week != 1
        ):
            raise G2IntegrityError(
                "Experimental W1 lacks a reviewed same-week Draw schedule"
            )
        for number in (*binding.schedule.qualification, *binding.schedule.main):
            slots.setdefault(number, set()).add(eid)
    return editions, slots


def _confirmed_result(rt, authority):
    eid = authority.edition.edition_id
    matched = [event for event in rt.saved.tournaments if event.tournament_id == eid]
    if (
        len(matched) != 1
        or not authority.tournament_fingerprint
        or authority.result_confirmed
    ):
        raise G2Unsupported(
            "Experimental W1 requires an unconfirmed, fully played Saved Edition"
        )
    return [
        result.model_dump(mode="json")
        for result in edition_results(authority, matched[0])
    ]


def require_completion_command(rt, command):
    editions, slots = _reviews(rt)
    events = rt.saved.events
    numbers = []
    for event in events:
        if (
            not isinstance(event, GlobalSlot)
            or event.week.ordinal != 0
            or event.number not in slots
            or not event.accepted
            or len(event.scheduled) != len(event.accepted)
            or len(event.accepted) != len({m.match_id for m in event.accepted})
            or {m.match_id for m in event.accepted}
            != {m.match_id for m in event.scheduled}
            or any(m.edition_id not in slots[event.number] for m in event.scheduled)
        ):
            raise G2IntegrityError(
                "Experimental W1 prefix contains an incomplete or foreign slot"
            )
        numbers.append(event.number)
    if (
        not numbers
        or numbers != sorted(set(numbers))
        or rt.header["sequence"]
        != 11 + len(numbers) + sum(a.result_confirmed for a in editions.values())
    ):
        raise G2IntegrityError(
            "Experimental W1 does not extend the exact first-slot position"
        )

    if (
        command.action == "next-slot"
        and command.edition_id is None
        and not command.data
    ):
        number, due, opened = next_schedule(rt.signed, rt.saved)
        if (
            opened is not None
            or number not in slots
            or number <= numbers[-1]
            or not due
            or any(a.edition.edition_id not in slots[number] for a, _, _ in due)
            or any(a.result_confirmed for a in editions.values())
        ):
            raise G2Unsupported("Experimental W1 has no next fully reviewed match slot")
        return number, None

    if (
        command.action == "confirm-result"
        and command.edition_id in editions
        and not command.data
    ):
        number, due, opened = next_schedule(rt.signed, rt.saved)
        if number is not None or due or opened is not None:
            raise G2Unsupported(
                "Play all reviewed W1 match slots before confirming results"
            )
        return None, _confirmed_result(rt, editions[command.edition_id])

    raise G2Unsupported(
        "Experimental W1 completion accepts only the next slot or the original results"
    )


def require_completion_successor(rt, command):
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

    command = CalendarTourCommand.model_validate(command)
    number, results = require_completion_command(rt, command)
    before, after = rt.saved, rt.cp
    if (
        rt.state.week != rt.signed.week
        or rt.cp.week != rt.saved.week
        or rt.state.rankings != rt.signed.rankings
        or rt.state.transitions != rt.signed.transitions
    ):
        raise G2IntegrityError(
            "Experimental W1 cannot advance or publish Official rankings"
        )
    if number is not None:
        if (
            len(after.events) != len(before.events) + 1
            or after.events[:-1] != before.events
        ):
            raise G2IntegrityError(
                "Experimental W1 must append exactly one slot to its saved prefix"
            )
        slot = after.events[-1]
        _, reviewed = _reviews(rt)
        if (
            not isinstance(slot, GlobalSlot)
            or slot.number != number
            or slot.week.ordinal != 0
            or not slot.accepted
            or len(slot.scheduled) != len(slot.accepted)
            or len(slot.accepted) != len({m.match_id for m in slot.accepted})
            or {m.match_id for m in slot.accepted}
            != {m.match_id for m in slot.scheduled}
            or any(m.edition_id not in reviewed[number] for m in slot.scheduled)
        ):
            raise G2IntegrityError(
                "Experimental W1 did not complete the exact scheduled slot"
            )
        return
    if after != before:
        raise G2IntegrityError(
            "Experimental W1 result confirmation changed the match checkpoint"
        )
    expected = tuple(
        authority.model_copy(update={"result_confirmed": True})
        if authority.edition.edition_id == command.edition_id
        else authority
        for authority in rt.signed.editions
    )
    receipt = rt.state.receipts[-1]
    if (
        rt.state.editions != expected
        or receipt.command_id != command.command_id
        or receipt.result.get("results") != results
    ):
        raise G2IntegrityError(
            "Experimental W1 result confirmation differs from terminal contributions"
        )
