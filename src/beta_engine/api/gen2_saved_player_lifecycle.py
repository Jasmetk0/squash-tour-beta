"""Recorded lifecycle events of an authenticated Saved Tour revision.

Opening membership is a state, never an invented pre-Run event. Read only the
transition authorities, including the closed L5 prefix and pre-Tour stream.
"""

from contextlib import closing

from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _records(probe):
    pre = probe.signed.pre_tour_turn_pro
    if pre is not None:
        for record in pre.weeks:
            yield "pre-tour", record, record.decisions
    with closing(history_lookup.read_all(probe.sink, _directory(probe, "tour.transitions"))) as texts:
        for text in texts:
            record = CalendarTourTransition.model_validate_json(text)
            yield "tour", record, record.turn_pro_decisions
    for record in probe.signed.transitions:
        yield "tour", record, record.turn_pro_decisions


def _position(week):
    return {"season_index": week.season_index, "week": week.week, "ordinal": week.ordinal}


def _checked_records(probe):
    previous = -1
    for source, record, decisions in _records(probe):
        week = record.target_week
        ordinal = probe.clock.ordinal(week.season_index, week.week)
        if not previous < ordinal <= probe.signed.week.ordinal or ordinal != week.ordinal:
            raise G2IntegrityError("Invalid Saved lifecycle transition position")
        previous = ordinal
        yield source, record, decisions


def _event_rows(probe, player_id, source, record, decisions, retirement):
    common = {**_position(record.target_week), "player_id": player_id, "source": source,
              "command_id": record.command_id}
    for decision in decisions:
        if decision.player_id == player_id:
            history_lookup.owned(probe, decision)
            yield {**common, "event": "turn_pro", "source_fingerprint": decision.fingerprint}
    # Ordinary Tour records list all retired players, not only new retirees.
    # Require the effective lifecycle date as well as a matching source record.
    if retirement == record.target_week.ordinal and player_id in record.retired_player_ids:
        yield {**common, "event": "retirement", "source_fingerprint": record.sporting_advance_fingerprint}


def _player_state(probe, player_id):
    current = probe.lifecycle.get(probe.signed.week.ordinal)
    if current is None:
        return None, None
    player = next((p for p in current.players if p.player_id == player_id), None)
    return current, player


def _opening_professional(current, player):
    if current is None or player is None or not current.policy.requires_turn_pro:
        return None
    entry = getattr(player, "tour_entry_week", None)
    return entry is not None and entry.ordinal == 0


def player_lifecycle(probe, player_id):
    current, player = _player_state(probe, player_id)
    retirement = getattr(getattr(player, "retirement_effective_week", None), "ordinal", None)
    rows, first, last, count = [], None, None, 0
    for source, record, decisions in _checked_records(probe):
        position = _position(record.target_week)
        first = first or position
        last = position
        count += 1
        rows.extend(_event_rows(probe, player_id, source, record, decisions, retirement))
    if len({row["event"] for row in rows}) != len(rows):
        raise G2IntegrityError("Repeated Saved player lifecycle event")
    return rows[::-1], {
        "as_of": _position(probe.signed.week),
        "first_transition": first, "last_transition": last, "transition_count": count,
        "opening_professional": _opening_professional(current, player),
    }
