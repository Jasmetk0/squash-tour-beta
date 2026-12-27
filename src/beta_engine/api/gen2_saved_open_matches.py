"""Recorded matches in active, unconfirmed Saved GlobalSlot Editions.

Read only the authenticated active checkpoint; closed confirmed Editions have
their own history projection. Never turn scheduled slots or walkovers into
played matches.
"""

from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _own_rows(probe, slot, editions, player_id):
    scheduled = {item.match_id: item.edition_id for item in slot.scheduled}
    for match in slot.accepted:
        edition_id = scheduled.get(match.match_id)
        if edition_id is None:
            raise G2IntegrityError("Accepted match lacks its Saved slot schedule")
        if edition_id not in editions:
            continue
        result = match.result
        if player_id in (result.player_a_id, result.player_b_id):
            history_lookup.owned(probe, match)
            history_lookup.owned(probe, slot)
            yield {
                "match_id": match.match_id, "edition_id": edition_id, "edition_name": editions[edition_id],
                "season_index": match.week.season_index, "week": match.week.week, "slot": slot.number,
                "player_a_id": result.player_a_id, "player_b_id": result.player_b_id,
                "winner_player_id": result.winner_player_id, "rally_count": len(result.rally_log.events),
            }


def _active_rows(probe, player_id):
    editions = {a.edition.edition_id: a.edition.name for a in probe.signed.editions if not a.result_confirmed}
    for slot in probe.cp.events:
        if isinstance(slot, GlobalSlot):
            yield from _own_rows(probe, slot, editions, player_id)


def _validate_rows(probe, rows):
    if len({row["match_id"] for row in rows}) != len(rows):
        raise G2IntegrityError("Duplicate recorded player match")
    for row in rows:
        ordinal = probe.clock.ordinal(row["season_index"], row["week"])
        if ordinal > probe.signed.week.ordinal:
            raise G2IntegrityError("Recorded match is later than the Saved Tour")


def player_open_matches(probe, player_id):
    rows = list(_active_rows(probe, player_id))
    _validate_rows(probe, rows)
    return sorted(rows, key=lambda row: (row["season_index"], row["week"], row["slot"], row["match_id"]), reverse=True)
