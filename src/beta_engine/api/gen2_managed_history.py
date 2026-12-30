"""Read-only, bounded projections of one authenticated immutable Tour revision."""

import json
import re
import unicodedata
from bisect import bisect_left
from operator import itemgetter
from types import SimpleNamespace

from beta_engine.api.gen2_admin import _consistent_history
from beta_engine.api import gen2_saved_player_results as player_results
from beta_engine.api.gen2_saved_open_matches import player_open_matches
from beta_engine.api.gen2_saved_player_lifecycle import player_lifecycle
from beta_engine.api.gen2_saved_ranking_milestones import ranking_milestones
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
         "entry-editions", "entry-applications", "player-publications", "player-matches", "player-results", "player-open-matches", "player-lifecycle", "player-ranking-milestones")
PLAYER_PUBLICATIONS = ("player-rankings", "player-publications")
PLAYER_PAGE_LIMITS = dict.fromkeys(PLAYER_PUBLICATIONS, 8) | {"player-results": player_results.PAGE_SIZE, "player-open-matches": MAX_ROWS, "player-lifecycle": MAX_ROWS, "player-ranking-milestones": MAX_ROWS}
EDITION_VIEWS = ("results", "matches", "entry-applications", "player-matches")


def _sport_selectors(params):
    kind, edition, player = params.get("kind"), params.get("edition_id"), params.get("player_id")
    needs_player = kind in PLAYER_PAGE_LIMITS or kind == "player-matches"
    if kind not in VIEWS or (kind in EDITION_VIEWS) != (edition is not None) or needs_player != (player is not None):
        raise ValueError("Invalid history view")
    if edition is not None and not 3 <= len(edition) <= 80:
        raise ValueError("Invalid Saved Edition identity")
    if player is not None and not 1 <= len(player) <= 128:
        raise ValueError("Invalid Saved player identity")
    selected = {"kind": kind, "edition_id": edition, "player_id": player}
    if "q" in params:
        query = params["q"]
        if not 1 <= len(query) <= 128 or not query.isprintable() or not _search_key(query):
            raise ValueError("Invalid Saved player search")
        selected["query"] = query
    return selected


def read_options(params, *, view=False):
    """Reject ambiguous/repeated selectors before doing any historical work."""
    allowed = {"offset", "limit", *(("kind", "edition_id", "player_id") if view else ("ordinal", "player_id"))}
    if view and params.get("kind") == "players":
        allowed.add("q")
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
        result.update(_sport_selectors(params))
        if result["kind"] in PLAYER_PAGE_LIMITS:
            # Each row can read one entire publication or confirmed Edition.
            bound = PLAYER_PAGE_LIMITS[result["kind"]]
            result["limit"] = min(result.get("limit", bound), bound)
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


def _saved_ordinal(probe, week, label):
    """Use the selected revision's Run calendar even for closed evidence."""
    ordinal = probe.clock.ordinal(week.season_index, week.week)
    if ordinal > probe.signed.week.ordinal:
        raise G2IntegrityError(f"{label} is later than the Saved Tour")
    return ordinal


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
            return snapshot
    raise ValueError("No ranking was published at that Saved position")


def _names(probe):
    names = {pid: player.name for pid, player in native_tour_identities(probe.signed, probe.world).items()}
    if probe.source is not None:
        _add_admitted_names(probe, names)
    return names


def _add_admitted_names(probe, names):
    """Fill unnamed arrivals before their first match. A source is not a roster."""
    from beta_engine.domain.saved_run_prospect_source import _effective_birth_ordinal

    missing = {p.player_id for p in probe.cp.players if not names.get(p.player_id)}
    if not missing:
        return
    week = probe.signed.week
    life = probe.lifecycle.get(week.ordinal)
    if (life is None or life.week != week or probe.cp.week != week
            or life.fingerprint != probe.signed.lifecycle_fingerprint):
        raise G2IntegrityError("Saved prospect names require the selected lifecycle")
    history_lookup.owned(probe, life)
    history_lookup.owned(probe, probe.cp)
    source = probe.source.for_week(week.ordinal)
    if source.run_id != probe.run_id:
        raise G2IntegrityError("Saved prospect names belong to another Run")
    # The authenticated source enforces unique ascending IDs. Look up only
    # identities present in both the checkpoint and this week's lifecycle.
    records = source.records
    key = itemgetter("prospect_id")
    for person in life.players:
        pid = person.player_id
        if pid not in missing:
            continue
        index = bisect_left(records, pid, key=key)
        if index == len(records) or key(records[index]) != pid:
            continue
        row = records[index]
        if (_effective_birth_ordinal(row, probe.clock) > week.ordinal
                or (row["birth_year"], row["birth_year_week"]) != (person.birth_year, person.birth_year_week)):
            raise G2IntegrityError("Saved prospect name disagrees with the admitted birthday")
        name = row.get("display_name")
        if isinstance(name, str) and name.strip():
            names[pid] = name


def _player_ids(probe, names):
    # A signed lifecycle/checkpoint player without a frozen display name is
    # still an actual identity. Never substitute a later-version name.
    return sorted(names.keys() | {p.player_id for p in probe.cp.players})


def saved_ranking(runtime, target_id, *, ordinal=None, player_id=None, offset=0, limit=MAX_ROWS):
    """Default still returns the latest actual ranking on the selected revision."""
    def project(probe):
        snapshot = probe.signed.rankings[-1] if ordinal is None else _ranking_at(probe, ordinal)
        history_lookup.owned(probe, snapshot)
        publication = _saved_ordinal(probe, snapshot.week, "Ranking publication")
        if player_id is not None:
            row = next((item for item in snapshot.rows if item.player_id == player_id), None)
            if row is None:
                raise ValueError("Player is not ranked in this Saved publication")
            # The selected ranking can predate the Saved HEAD. Check the
            # whole breakdown before exposing even a page count or a total.
            for result in row.counted_results:
                completed = _saved_ordinal(probe, result.completed_week, "Counted result")
                first = _saved_ordinal(probe, result.first_publication_week, "First publication")
                if not completed < first <= publication:
                    raise G2IntegrityError("Counted result is unavailable at the selected ranking")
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


def _summary(probe, edition):
    # Scheduled Editions may be known in advance. Results cannot be.
    if edition.result_confirmed:
        _saved_ordinal(probe, edition.edition.week, "Confirmed Edition")
    return {"edition_id": edition.edition.edition_id, "name": edition.edition.name,
            "season_index": edition.edition.week.season_index, "week": edition.edition.week.week,
            "confirmed": edition.result_confirmed}


def _played(probe, edition_id):
    return saved_reader.shown(probe, ("played", edition_id), lambda: _read_played(probe, edition_id))


def _read_played(probe, edition_id):
    authority = probe.history_edition(edition_id)
    if authority is None or not authority.result_confirmed:
        raise ValueError("Edition is absent or not confirmed at this Saved position")
    _saved_ordinal(probe, authority.edition.week, "Confirmed Edition")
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


def _search_key(value):
    # Display and identity stay exact. Only comparison folds case, spaces and accents.
    folded = unicodedata.normalize("NFD", value.casefold())
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split())


def _roster(probe, names, query):
    ids = _player_ids(probe, names)
    if query is None:
        return ids
    needle = _search_key(query)
    return [pid for pid in ids if needle in _search_key(pid) or needle in _search_key(names.get(pid) or "")]


def _publication(probe, snapshot, *, with_source=True):
    week = snapshot.week
    ordinal = _saved_ordinal(probe, week, "Ranking publication")
    source = {"season_index": week.season_index, "week": week.week}
    if with_source:
        source.update(ordinal=ordinal, fingerprint=snapshot.fingerprint)
    return source


def _player_publication(probe, item, player_id, *, with_source):
    snapshot = history_lookup.owned(probe, _blob(probe, item, CalendarOfficialRankingSnapshot))
    source = _publication(probe, snapshot, with_source=with_source)
    row = next((r for r in snapshot.rows if r.player_id == player_id), None)
    return {**source, "rank": row.rank if row is not None else None, "points": row.points if row is not None else None}


def _entry_week(probe, publication):
    # This is the completed decision slot, not the scheduled tournament date.
    _saved_ordinal(probe, SimpleNamespace(**publication), "Entry publication")


def _entry_rows(probe, edition_id):
    if edition_id is None:
        source = ShownEditions(probe) if saved_reader.enabled() else published_entries(probe)[0]

        def checked(row):
            _entry_week(probe, row)
            return row

        return source, checked, {}
    published, publication = (shown_entries if saved_reader.enabled() else published_entries)(probe, edition_id)
    if publication is not None:
        _entry_week(probe, publication)
    elif published:
        raise G2IntegrityError("Applicants lack a Saved Entry publication")
    names = _names(probe) if published else {}
    # Never model or expose private priorities through ordering.
    source = sorted(published, key=lambda it: (names.get(it["player_id"], "").casefold(), it["player_id"]))

    def applicant(it):
        return {"player_id": it["player_id"], "display_name": names.get(it["player_id"]),
                "origin": it["origin"], "status": it["status"]}

    return source, applicant, {"entry_publication": publication}


def _named_match(it, names):
    return {**it, **{key.replace("_id", "_name"): names.get(it[key])
                    for key in ("player_a_id", "player_b_id", "winner_player_id")}}


def _confirmed_rows(probe, kind, edition_id, player_id):
    names = _names(probe)
    if kind == "results":
        results = _played(probe, edition_id)["results"]
        return results, lambda it: {**it, "display_name": names.get(it["player_id"])}, {}
    if player_id is not None and player_id not in _player_ids(probe, names):
        raise ValueError("Player is unavailable at this Saved position")
    matches = _played(probe, edition_id)["matches"]
    if player_id is not None:
        # Filter actual matches before pagination. No BYEs or inferred wins from ranking points.
        matches = [m for m in matches if player_id in (m["player_a_id"], m["player_b_id"])]

    return matches, lambda it: _named_match(it, names), {}


def _season_rows(probe):
    transitions = _members(probe, "tour.transitions", probe.signed.transitions)

    def checked_transitions():
        for item in transitions:
            transition = _blob(probe, item, CalendarTourTransition)
            if transition.public_event.get("kind") == "season_transition_completed":
                _saved_ordinal(probe, transition.target_week, "Season transition")
            yield transition

    closure = saved_final_closure(probe.payload, probe.pointer_id)
    if closure:
        completed = SimpleNamespace(**closure["completed_week"])
        _saved_ordinal(probe, completed, "Final closure")
        if completed.week != probe.clock.weeks_per_year:
            raise G2IntegrityError("Final closure is not at the season boundary")
    view = SimpleNamespace(week=probe.signed.week, transitions=checked_transitions())
    return completed_season_indices(view, closure)


def _player_result_rows(probe, player_id):
    if player_id not in _player_ids(probe, _names(probe)):
        raise ValueError("Player is unavailable at this Saved position")
    source = player_results.player_editions(probe, player_id)
    return source, lambda row: player_results.player_result(probe, row, player_id, _played), {}


def _open_match_rows(probe, player_id):
    names = _names(probe)
    if player_id not in _player_ids(probe, names):
        raise ValueError("Player is unavailable at this Saved position")
    return player_open_matches(probe, player_id), lambda it: _named_match(it, names), {}


def _lifecycle_rows(probe, player_id):
    if player_id not in _player_ids(probe, _names(probe)):
        raise ValueError("Player is unavailable at this Saved position")
    rows, coverage = player_lifecycle(probe, player_id)
    return rows, lambda row: row, {"lifecycle_coverage": coverage}


def _milestone_rows(probe, player_id):
    if player_id not in _player_ids(probe, _names(probe)):
        raise ValueError("Player is unavailable at this Saved position")
    rows, coverage = ranking_milestones(probe, player_id)
    return rows, lambda row: row, {"ranking_coverage": coverage}


def _sport_rows(probe, kind, edition_id, player_id, query):
    """Return a source, its single-row projection and any page metadata.

    Decode expensive authenticated objects only for the slice the caller requested.
    """
    if kind in ("entry-editions", "entry-applications"):
        return _entry_rows(probe, edition_id)
    if kind == "editions":
        source = _members(probe, "tour.editions", probe.signed.editions)
        return source, lambda it: _summary(probe, _blob(probe, it, CalendarEditionAuthority)), {}
    if kind == "seasons":
        return _season_rows(probe), lambda it: {"season_index": it}, {}
    if kind == "players":
        names = _names(probe)
        metadata = {"q": query} if query is not None else {}
        return _roster(probe, names, query), lambda it: {"player_id": it, "display_name": names.get(it)}, metadata
    if kind == "publications":
        def publication(it):
            snapshot = history_lookup.owned(probe, _blob(probe, it, CalendarOfficialRankingSnapshot))
            return _publication(probe, snapshot)
        return _rankings(probe), publication, {}
    if kind in PLAYER_PUBLICATIONS:
        if player_id not in _player_ids(probe, _names(probe)):
            raise ValueError("Player is unavailable at this Saved position")
        with_source = kind == "player-publications"
        return _rankings(probe)[::-1], lambda it: _player_publication(probe, it, player_id, with_source=with_source), {}
    if kind == "player-results":
        return _player_result_rows(probe, player_id)
    if kind == "player-open-matches":
        return _open_match_rows(probe, player_id)
    if kind == "player-lifecycle":
        return _lifecycle_rows(probe, player_id)
    if kind == "player-ranking-milestones":
        return _milestone_rows(probe, player_id)
    return _confirmed_rows(probe, kind, edition_id, player_id)


def saved_sport_history(runtime, target_id, *, kind, edition_id=None, player_id=None,
                        offset=0, limit=MAX_ROWS, query=None):
    def project(probe):
        source, project_row, metadata = _sport_rows(probe, kind, edition_id, player_id, query)
        part, page = _page(len(source), offset, min(limit, PLAYER_PAGE_LIMITS.get(kind, limit)))
        return {"schema_version": "gen2_managed_saved_sport_history.v1", "kind": kind,
                "edition_id": edition_id, "player_id": player_id, **metadata, **page,
                "rows": [project_row(it) for it in source[part]]}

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
        for record in records:
            _saved_ordinal(probe, record.week, "Recorded match")
        return {
            "schema_version": "gen2_managed_saved_match_details.v1",
            "matches": [_match_detail(record, rally_offset) for record in records],
        }

    return _revision(runtime, target_id, project)
