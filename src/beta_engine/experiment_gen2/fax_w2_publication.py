"""One experimental stock W1→W2 publication, never W2 sporting authority."""

from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalSlot,
    next_schedule,
)
from beta_engine.domain.tournaments.calendar_tour import published_edition_results
from beta_engine.experiment_gen2.fax_w1_completion import _reviews
from beta_engine.experiment_gen2.l2 import CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

SOURCE_SEQUENCE = 21
PUBLICATION_SEQUENCE = 22

_PREFIXES = {
    CP_KEY: ("cp.events",),
    TOUR_KEY: ("tour.editions", "tour.receipts", "tour.rankings", "tour.transitions"),
    LIFECYCLE_KEY: ("lifecycle.states",),
    HEALTH_KEY: ("health.states",),
}


def require_publication_command(rt, command):
    """Fence input before invoking the unchanged stock Preview and reducer."""
    if (
        rt.header["sequence"] != SOURCE_SEQUENCE
        or rt.signed.week.ordinal != 0
        or rt.saved.week != rt.signed.week
        or rt.pending
    ):
        raise G2Unsupported(
            "Experimental publication requires the exact clean Saved W1 completion"
        )
    if command.action != "transition" or command.edition_id is not None or command.data:
        raise G2Unsupported(
            "Experimental publication allows only one ordinary Week Transition"
        )
    _require_terminal_pair(rt)


def _require_terminal_pair(rt):
    editions, slots = _reviews(rt)
    events = rt.saved.events
    if (
        set(slots) != set(range(1, 9))
        or not all(
            a.result_confirmed and a.tournament_fingerprint for a in editions.values()
        )
        or any(not isinstance(event, GlobalSlot) for event in events)
        or tuple(event.number for event in events) != tuple(range(1, 9))
        or len(rt.signed.rankings) != 1
        or rt.signed.transitions
    ):
        raise G2IntegrityError(
            "Experimental publication requires both confirmed opening results and every actual W1 slot"
        )
    for event in events:
        if (
            event.week != rt.signed.week
            or not event.accepted
            or len(event.accepted) != len(event.scheduled)
            or len(event.accepted) != len({m.match_id for m in event.accepted})
            or {m.match_id for m in event.accepted}
            != {m.match_id for m in event.scheduled}
            or any(m.edition_id not in slots[event.number] for m in event.scheduled)
        ):
            raise G2IntegrityError(
                "Experimental publication has an incomplete or foreign W1 slot"
            )
    if next_schedule(rt.signed, rt.saved) != (None, (), None):
        raise G2IntegrityError("Experimental publication has unresolved W1 matches")
    return editions


def _check_preserved_w1(rt):
    """Compare exact prior physical digests even when stock L5 closes into pages."""
    for component, names in _PREFIXES.items():
        prior = rt.store.get_json(rt.header["components"][component])["seqs"]
        for name in names:
            part = prior[name]
            previous = tuple(part["window"])
            closed = rt.closed[name].element_digests(rt.sink)
            current = (*closed, *rt.windows[name].digests)
            expected_extra = int(
                name
                in (
                    "cp.events",
                    "tour.receipts",
                    "tour.rankings",
                    "tour.transitions",
                    "lifecycle.states",
                    "health.states",
                )
            )
            if (
                part["base"] != 0
                or len(current) != len(previous) + expected_extra
                or current[: len(previous)] != previous
            ):
                raise G2IntegrityError(
                    f"Experimental publication changed the W1 {name} prefix"
                )


def require_publication_successor(rt):
    """Check stock W2 results and exact W1 history before Save or during replay."""
    if rt.header["sequence"] != SOURCE_SEQUENCE or len(rt.pending) != 1:
        raise G2Unsupported(
            "Experimental publication requires one executed Week Transition"
        )
    ((request, _),) = rt.pending
    command = request["command"]
    if (
        command["action"] != "transition"
        or command["expected_saved_head"] != rt.head_id
        or command["edition_id"] is not None
        or command["data"]
    ):
        raise G2IntegrityError(
            "Experimental publication has a foreign executed command"
        )
    editions = _require_terminal_pair(rt)
    source, target = rt.signed.week, rt.state.week
    if (
        target.calendar != source.calendar
        or (target.season_index, target.week, target.ordinal) != (0, 2, 1)
        or rt.cp.week != target
        or rt.state.editions
        or rt.state.slot_cursor
        or "k27" not in rt.summary
        or len(rt.cp.events) != 1
        or not isinstance(rt.cp.events[0], CalendarNativeSportingWeek)
        or len(rt.state.transitions) != 1
        or len(rt.state.rankings) != 2
        or rt.state.rankings[0] != rt.signed.rankings[0]
    ):
        raise G2IntegrityError(
            "Experimental publication must end at one exact W2 ranking, without W2 sport"
        )
    (transition,) = rt.state.transitions
    rank = rt.state.rankings[-1]
    event = transition.public_event
    (advance,) = rt.cp.events
    if (
        transition.completed_week != source
        or transition.target_week != target
        or transition.command_id != command["command_id"]
        or advance.advance.completed_week != source
        or advance.advance.target_week != target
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
        or event.get("source_command_id") != command["command_id"]
        or event.get("ranking_fingerprint") != rank.fingerprint
        or event.get("week") != target.model_dump(mode="json")
        or event.get("announced_edition_ids") != []
    ):
        raise G2IntegrityError(
            "Experimental publication lifecycle, Health or Official event differs from W2"
        )
    _check_preserved_w1(rt)
    matches = {event.tournament_id: event for event in rt.saved.tournaments}
    if set(matches) != set(editions):
        raise G2IntegrityError(
            "Experimental publication has foreign terminal tournaments"
        )
    expected = {
        eid: [
            r.model_dump(mode="json")
            for r in published_edition_results(authority, matches[eid], rt.clock)
        ]
        for eid, authority in editions.items()
    }
    recorded = rt.summary["ranking_results"]
    if (
        len(recorded) != len(expected)
        or {row["edition_id"]: row["results"] for row in recorded} != expected
    ):
        raise G2IntegrityError(
            "Experimental publication changed stock W1 point contributions"
        )
