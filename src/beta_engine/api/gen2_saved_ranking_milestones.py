"""Recorded personal ranking improvements in one authenticated Saved Tour.

Read a publication at a time; keep only small milestone facts, not ranking
models or match logs. Earlier, unrecorded career history is unknown.
"""

from contextlib import closing

from beta_engine.application.calendar_tour_player_career import TOP_RANK_THRESHOLD
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.experiment_gen2 import history_lookup, saved_reader
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _snapshots(probe):
    with closing(history_lookup.read_all(probe.sink, _directory(probe, "tour.rankings"))) as texts:
        for text in texts:
            # Do not let a surrounding replay memo retain all closed models.
            with history_lookup._own_memos():
                snapshot = CalendarOfficialRankingSnapshot.model_validate_json(text)
                yield snapshot
    yield from probe.signed.rankings


def _position(probe, week):
    return {"season_index": week.season_index, "week": week.week,
            "ordinal": probe.clock.ordinal(week.season_index, week.week)}


def _improvement(snapshot, row, position, previous):
    return {**position, "player_id": row.player_id, "fingerprint": snapshot.fingerprint,
            "rank": row.rank, "points": row.points,
            "event": "first_recorded_rank" if previous is None else "new_recorded_best",
            "first_top_rank": row.rank <= TOP_RANK_THRESHOLD
            and (previous is None or previous["rank"] > TOP_RANK_THRESHOLD)}


def _checked_snapshots(probe, as_of):
    previous = -1
    with closing(_snapshots(probe)) as snapshots:
        for snapshot in snapshots:
            history_lookup.owned(probe, snapshot)
            position = _position(probe, snapshot.week)
            ordinal = position["ordinal"]
            if not previous < ordinal <= as_of:
                raise G2IntegrityError("Invalid Saved ranking publication position")
            previous = ordinal
            yield snapshot, position


def _collect(probe, player_id):
    rows, first, last, count = [], None, None, 0
    as_of = _position(probe, probe.signed.week)
    with closing(_checked_snapshots(probe, as_of["ordinal"])) as snapshots:
        for snapshot, position in snapshots:
            first = first or position
            last = position
            count += 1
            row = next((r for r in snapshot.rows if r.player_id == player_id), None)
            previous = rows[-1] if rows else None
            if row is not None and (previous is None or row.rank < previous["rank"]):
                rows.append(_improvement(snapshot, row, position, previous))
    return rows[::-1], {"as_of": as_of, "first_publication": first,
                       "last_publication": last, "publication_count": count,
                       "top_rank_threshold": TOP_RANK_THRESHOLD}


def ranking_milestones(probe, player_id):
    return saved_reader.shown(probe, ("ranking-milestones", player_id), lambda: _collect(probe, player_id))
