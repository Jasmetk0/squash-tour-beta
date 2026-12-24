"""Read-only, bounded projections of one authenticated immutable Tour revision."""

import json
import re
from types import SimpleNamespace

from beta_engine.api.gen2_admin import _consistent_history
from beta_engine.api.gen2_saved_entries import (
    ShownEditions,
    published_entries,
    shown_entries,
)
from beta_engine.application.calendar_tour_evidence import project_edition
from beta_engine.application.calendar_tour_season_summary import (
    completed_season_indices,
    native_tour_identities,
    saved_final_closure,
)
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
)
from beta_engine.domain.tournaments.calendar_global_slots import completed_tournaments
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    CalendarTourTransition,
)
from beta_engine.experiment_gen2 import closed_seasons, history_lookup, saved_reader
from beta_engine.experiment_gen2.edition_inspection import _directory, _project_tail
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError

MAX_ROWS = 30
VIEWS = ("editions", "seasons", "players", "results", "matches", "publications", "player-rankings",
         "entry-editions", "entry-applications")


def read_options(params, *, view=False):
    """Reject ambiguous/repeated selectors before doing any historical work."""
    allowed = {"offset", "limit", *(("kind", "edition_id", "player_id") if view else ("ordinal", "player_id"))}
    if set(params) - allowed or any(len(params.getlist(key)) != 1 for key in params):
        raise ValueError("Invalid history selectors")
    result = {}
    for key in ("offset", "limit", "ordinal"):
        if key in params:
            if not re.fullmatch(r"[0-9]{1,9}", params[key]):
                raise ValueError("Invalid history page position")
            result[key] = int(params[key])
    if not 1 <= result.get("limit", MAX_ROWS) <= MAX_ROWS:
        raise ValueError("History page limit exceeded")
    if view:
        kind, edition, player = params.get("kind"), params.get("edition_id"), params.get("player_id")
        if (kind not in VIEWS or ((kind in ("results", "matches", "entry-applications")) != (edition is not None))
                or ((kind == "player-rankings") != (player is not None))):
            raise ValueError("Invalid history view")
        if edition is not None and not 3 <= len(edition) <= 80:
            raise ValueError("Invalid Saved Edition identity")
        if player is not None and not 1 <= len(player) <= 128:
            raise ValueError("Invalid Saved player identity")
        if kind == "player-rankings":
            # A row reads one signed publication, not one ranked player.
            result["limit"] = min(result.get("limit", 8), 8)
        result.update(kind=kind, edition_id=edition, player_id=player)
    elif "player_id" in params:
        if not 1 <= len(params["player_id"]) <= 128:
            raise ValueError("Invalid Saved player identity")
        result["player_id"] = params["player_id"]
    return result


def _page(size, offset, limit):
    if offset < 0 or offset > size or (size and offset == size):
        raise ValueError("History offset is outside this revision")
    end = min(size, offset + limit)
    return slice(offset, end), {
        "offset": offset, "next_offset": end if end < size else None, "total_rows": size,
    }


def _revision(runtime, target_id, project):
    from beta_engine.experiment_gen2.runtime_l5 import historical_reader

    def inspect(chain):
        selected = next((item for item in chain if item[0] == target_id), None)
        if selected is None:
            raise G2ConflictError("Target is outside this authenticated lineage")
        revision, root, header = selected
        sporting = header.get("sporting_branch_id", header["branch_id"])
        reader = (saved_reader.saved_reader(runtime, sporting, header["branch_id"], (revision, root))
                  if saved_reader.enabled() else historical_reader(
                      runtime, sporting, header["branch_id"], (revision, root), semantic=True))
        with reader as probe:
            return {
                "run_id": runtime.run_id, "branch_id": runtime.pointer_id, "revision_id": revision, "root": root,
                **project(probe),
            }

    return _consistent_history(runtime, inspect)


def _members(probe, name, live):
    return [*_directory(probe, name), *live]


def _blob(probe, item, model):
    if not isinstance(item, str):
        return item
    return model.model_validate_json(history_lookup.read(probe.sink, item))


def _rankings(probe):
    return _members(probe, "tour.rankings", probe.signed.rankings)


def _ranking_at(probe, ordinal):
    # The signed sequence need not contain every week, so an ordinal is
    # never used as a physical offset. Look at its authenticated week.
    seq = _rankings(probe)
    for item in reversed(seq):
        if isinstance(item, str):
            text = history_lookup.read(probe.sink, item)
            week = json.loads(text)["week"]
            if probe.clock.ordinal(week["season_index"], week["week"]) != ordinal:
                continue
            snapshot = CalendarOfficialRankingSnapshot.model_validate_json(text)
        else:
            snapshot = item
        if probe.clock.ordinal(snapshot.week.season_index, snapshot.week.week) == ordinal:
            return history_lookup.owned(probe, snapshot)
    raise ValueError("No ranking was published at that Saved position")


def _names(probe):
    return {pid: player.name for pid, player in native_tour_identities(probe.signed, probe.world).items()}


def _player_ids(probe, names):
    # A signed lifecycle/checkpoint player without a frozen display name is
    # still an actual identity. Never substitute a later-version name.
    return sorted(names.keys() | {p.player_id for p in probe.cp.players})


def saved_ranking(runtime, target_id, *, ordinal=None, player_id=None, offset=0, limit=MAX_ROWS):
    """Default still returns the latest actual ranking on the selected revision."""
    def project(probe):
        snapshot = probe.signed.rankings[-1] if ordinal is None else _ranking_at(probe, ordinal)
        if player_id is not None:
            snapshot = history_lookup.owned(probe, snapshot)
            row = next((item for item in snapshot.rows if item.player_id == player_id), None)
            if row is None:
                raise ValueError("Player is not ranked in this Saved publication")
            part, page = _page(len(row.counted_results), offset, limit)
            return {
                "schema_version": "gen2_managed_saved_ranking_contributions.v1",
                "ranking_week": snapshot.week.model_dump(mode="json"), "ranking_fingerprint": snapshot.fingerprint,
                "player_id": player_id, "rank": row.rank, "points": row.points,
                "disciplinary_zero_count": len(row.disciplinary_zeros),
                **page,
                "rows": [{
                    "edition_id": item.edition_id,
                    "completed_week": item.completed_week.model_dump(mode="json"),
                    "qualification_points": item.qualification_points, "main_points": item.main_points,
                } for item in row.counted_results[part]],
            }
        part, page = _page(len(snapshot.rows), offset, limit)
        names = _names(probe)
        return {
            "schema_version": "gen2_managed_saved_ranking.v1",
            "ranking_week": snapshot.week.model_dump(mode="json"), "ranking_fingerprint": snapshot.fingerprint,
            **page,
            "rows": [{"rank": row.rank, "player_id": row.player_id, "display_name": names.get(row.player_id),
                      "points": row.points} for row in snapshot.rows[part]],
        }

    return _revision(runtime, target_id, project)


def _summary(edition):
    return {"edition_id": edition.edition.edition_id, "name": edition.edition.name,
            "season_index": edition.edition.week.season_index, "week": edition.edition.week.week,
            "confirmed": edition.result_confirmed}


def _played(probe, edition_id):
    return saved_reader.shown(probe, ("played", edition_id), lambda: _read_played(probe, edition_id))


def _read_played(probe, edition_id):
    authority = probe.history_edition(edition_id)
    if authority is None or not authority.result_confirmed:
        raise ValueError("Edition is absent or not confirmed at this Saved position")
    for event in (*probe.cp.tournaments, *completed_tournaments(probe.cp.events, edition_ids=(edition_id,))):
        if event.tournament_id == edition_id:
            return project_edition(authority, event, probe.cp.events)[0]
    if saved_reader.enabled():
        return closed_seasons.closed_edition(probe, edition_id)
    # The existing closed evidence reader accepts an exact subset of
    # authorities. It still validates all selected event/slot input.
    for digest in _directory(probe, "tour.editions"):
        raw = history_lookup.read(probe.sink, digest)
        if json.loads(raw)["edition"]["edition_id"] == edition_id:
            data, _ = _project_tail(probe, (digest,), _directory(probe, "cp.events"))[edition_id]
            return json.loads(data)
    raise G2IntegrityError("Confirmed Edition has no authenticated result")


def saved_sport_history(runtime, target_id, *, kind, edition_id=None, player_id=None, offset=0, limit=MAX_ROWS):
    def project(probe):
        metadata = {}
        if kind == "entry-editions":
            source = ShownEditions(probe) if saved_reader.enabled() else published_entries(probe)[0]
            project_row = lambda it: it
        elif kind == "entry-applications":
            published, publication = (shown_entries if saved_reader.enabled() else published_entries)(probe, edition_id)
            metadata["entry_publication"] = publication
            names = _names(probe) if published else {}
            # Never model or expose private priorities through ordering.
            source = sorted(published, key=lambda it: (names.get(it["player_id"], "").casefold(), it["player_id"]))

            def project_row(it):
                return {"player_id": it["player_id"], "display_name": names.get(it["player_id"]),
                        "origin": it["origin"], "status": it["status"]}
        elif kind == "editions":
            source = _members(probe, "tour.editions", probe.signed.editions)
            project_row = lambda it: _summary(_blob(probe, it, CalendarEditionAuthority))
        elif kind == "seasons":
            transitions = _members(probe, "tour.transitions", probe.signed.transitions)
            view = SimpleNamespace(week=probe.signed.week, transitions=(
                _blob(probe, it, CalendarTourTransition) for it in transitions
            ))
            source = completed_season_indices(view, saved_final_closure(probe.payload, probe.pointer_id))
            project_row = lambda it: {"season_index": it}
        elif kind == "players":
            names = _names(probe)
            source = _player_ids(probe, names)
            project_row = lambda it: {"player_id": it, "display_name": names.get(it)}
        elif kind == "publications":
            source = _rankings(probe)
            def project_row(it):
                snapshot = history_lookup.owned(probe, _blob(probe, it, CalendarOfficialRankingSnapshot))
                return {"ordinal": probe.clock.ordinal(snapshot.week.season_index, snapshot.week.week), "season_index": snapshot.week.season_index,
                        "week": snapshot.week.week, "fingerprint": snapshot.fingerprint}
        elif kind == "player-rankings":
            if player_id not in _player_ids(probe, _names(probe)):
                raise ValueError("Player is unavailable at this Saved position")
            source = list(reversed(_rankings(probe)))

            def project_row(it):
                snapshot = history_lookup.owned(probe, _blob(probe, it, CalendarOfficialRankingSnapshot))
                row = next((r for r in snapshot.rows if r.player_id == player_id), None)
                return {"season_index": snapshot.week.season_index, "week": snapshot.week.week,
                        "rank": row.rank if row is not None else None, "points": row.points if row is not None else None}
        else:
            source = _played(probe, edition_id)[kind]
            names = _names(probe)
            if kind == "results":
                def project_row(it):
                    return {**it, "display_name": names.get(it["player_id"])}
            else:
                def project_row(it):
                    return {**it, **{key.replace("_id", "_name"): names.get(it[key])
                                    for key in ("player_a_id", "player_b_id", "winner_player_id")}}
        part, page = _page(len(source), offset, limit)
        return {"schema_version": "gen2_managed_saved_sport_history.v1", "kind": kind, "edition_id": edition_id, "player_id": player_id,
                **metadata, **page, "rows": [project_row(it) for it in source[part]]}

    return _revision(runtime, target_id, project)


MAX_MATCH_DETAILS = 8
RALLIES_PER_MATCH = 50


def read_match_options(params):
    """Bound a read before opening a probe. Only explicit, unique match IDs."""
    ids = tuple(params.getlist("match_id"))
    positions = params.getlist("rally_offset")
    raw_offset = positions[0] if positions else "0"
    if (
        set(params) - {"match_id", "rally_offset"}
        or not 1 <= len(ids) <= MAX_MATCH_DETAILS
        or len(set(ids)) != len(ids)
        or any(not re.fullmatch(r"[A-Za-z0-9._:-]{1,100}", mid) for mid in ids)
        or len(positions) > 1
        or not re.fullmatch(r"[0-9]{1,9}", raw_offset)
        or (len(ids) != 1 and positions)
    ):
        raise ValueError("Invalid Saved match selectors")
    return {"match_ids": ids, "rally_offset": int(raw_offset)}


def _match_detail(match, rally_offset):
    result = match.result
    events = result.rally_log.events
    part, page = _page(len(events), rally_offset, RALLIES_PER_MATCH)
    return {
        "match_id": match.match_id,
        "season_index": match.week.season_index,
        "week": match.week.week,
        "player_a_id": result.player_a_id,
        "player_b_id": result.player_b_id,
        "winner_player_id": result.winner_player_id,
        "sets_a": result.sets_won.get(result.player_a_id, 0),
        "sets_b": result.sets_won.get(result.player_b_id, 0),
        "games": [
            {
                "number": game.set_number,
                "ended_by_retirement": game.ended_by_retirement,
                "points_a": game.winner_games if game.winner_player_id == result.player_a_id else game.loser_games,
                "points_b": game.winner_games if game.winner_player_id == result.player_b_id else game.loser_games,
            }
            for game in result.sets
        ],
        "termination_reason": result.termination_reason,
        "rally_offset": page["offset"],
        "next_rally_offset": page["next_offset"],
        "rally_count": page["total_rows"],
        "rallies": [{
            "index": event.rally_index,
            "set": event.set_number,
            "winner_player_id": event.winner_player_id,
            "points_a": event.score_after.points_a,
            "points_b": event.score_after.points_b,
            "call": event.official_resolution,
            "event_hash": event.event_hash,
        } for event in events[part]],
    }


def saved_match_details(runtime, target_id, *, match_ids, rally_offset):
    """Project only a bounded view after verifying full match membership/evidence."""
    def project(probe):
        try:
            records = probe.match_details(
                match_ids, saved_revision=(probe.head_id, probe.head_root), named_only=saved_reader.enabled())
        except KeyError:
            raise ValueError("A requested match is absent at this Saved position") from None
        return {
            "schema_version": "gen2_managed_saved_match_details.v1",
            "matches": [_match_detail(record, rally_offset) for record in records],
        }

    return _revision(runtime, target_id, project)
