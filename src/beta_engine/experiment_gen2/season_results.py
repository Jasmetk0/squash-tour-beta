"""EXPERIMENT — DO NOT MERGE. Read the sporting evidence of a closed season.

No additional write path or archive format. Closing points use the outgoing
policy, while titles and matches come from confirmed, played Tour Editions.
The opening fixture in the competition root is outside this projection.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
import json

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, completed_tournaments
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    CalendarTourReceipt,
    edition_results,
)
from beta_engine.experiment_gen2.l2 import CP_KEY, LIFECYCLE_KEY
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l4 import NATIVE_WEEK_SCHEMA
from beta_engine.experiment_gen2.runtime_l5 import FP_DOMAIN
from beta_engine.experiment_gen2.saved_rankings import _History, _Sequence
from beta_engine.experiment_gen2.season_archive import KEY, read_closing
from beta_engine.infrastructure.db.initial_world_state import INITIAL_WORLD_COMPONENT_KEY, load_saved_initial_world
from beta_engine.infrastructure.db.player_lifecycle_state import _parse_lifecycle_json


def _countries(reader, header, summary, final_ordinal):
    key = INITIAL_WORLD_COMPONENT_KEY
    run = reader.get_json(header["top"]["run"])
    # Rebuild the same Saved envelope used by L5, pinning the lifecycle
    # to the outgoing week even if this HEAD already contains a later year.
    life_key = header["components"][LIFECYCLE_KEY]
    life_seq = _Sequence(reader, "lifecycle.states", summary, reader.get_json(life_key))
    digest = life_seq.digest(final_ordinal)
    text = reader.get_blob(digest)
    life = _parse_lifecycle_json(text)
    if life.week.ordinal != final_ordinal or life.fingerprint != digest:
        raise G2IntegrityError("Season population differs from the outgoing week")
    payload = {"run": run, "content": {
        key: reader.get_json(header["components"][key]),
        LIFECYCLE_KEY: {"fingerprint": life_key, "states": [json.loads(text)]},
    }}
    world = load_saved_initial_world(payload, run_id=header["run_id"], branch_id=header["sporting_branch_id"])
    countries = {p.player_id: p.country_code for p in world.players}
    for born, (_, players) in summary.get("k27", {}).get("births", {}).items():
        if int(born) <= final_ordinal:
            countries.update(players)
    return countries


def _confirmed(reader, history, summary, marker, start):
    """Use only the receipts up to, but excluding, this Season Transition."""
    receipts = _Sequence(reader, "tour.receipts", summary, history.tour)
    directory = summary.get(KEY)
    offset = marker["season_index"] - directory["start"] if directory is not None else 0
    first = directory["entries"][offset - 1]["marker"]["receipt_index"] + 1 if offset else 0
    confirmed = {}
    for i in range(first, marker["receipt_index"]):
        raw = reader.get_blob(receipts.digest(i))
        receipt = CalendarTourReceipt.model_validate_json(raw)
        command = receipt.request["command"]
        if command["action"] != "confirm-result":
            continue
        eid = command["edition_id"]
        rows = receipt.result["results"]
        # The first opt-in closure may follow already completed seasons.
        if rows and rows[0]["completed_week"]["season_index"] < marker["season_index"] and not offset:
            continue
        if not eid or eid in confirmed or command["command_id"] != receipt.command_id:
            raise G2IntegrityError("Duplicate or foreign Edition confirmation")
        confirmed[eid] = (receipt.command_id, rows)
    # Edition creation order need not match playing order. Filter segment
    # directories by their authenticated keys, not a calendar sort assumption.
    editions = _Sequence(reader, "tour.editions", summary, history.tour)
    wanted = {"ed:" + eid for eid in confirmed}
    digests = []
    for key in editions.seq.segments(reader):
        segment = editions._segment(key)
        if wanted.intersection(segment["keys"]):
            digests.extend(segment["elements"])
    result = {}
    for digest in (*digests, *editions.part["window"]):
        text = reader.get_blob(digest)
        if json.loads(text)["edition"]["edition_id"] not in confirmed:
            continue
        authority = CalendarEditionAuthority.model_validate_json(text)
        eid = authority.edition.edition_id
        week = authority.edition.week
        if week.ordinal < start and not offset and not confirmed[eid][1]:
            # Unranked Editions can have no result rows to date the receipt.
            del confirmed[eid]
            continue
        if (eid in result or not authority.result_confirmed
                or week.season_index != marker["season_index"] or week.ordinal < start):
            raise G2IntegrityError("Season confirmation is detached from its Edition")
        result[eid] = (authority, *confirmed[eid])
    if set(result) != set(confirmed):
        raise G2IntegrityError("Confirmed Edition is missing")
    return result


def _played(reader, history, header, summary, start, stop):
    """Decode a week of global slots at a time, never an entire year of rallies."""
    manifest = reader.get_json(header["components"][CP_KEY])
    frame = manifest["frame"]
    if (manifest["kind"] != FP_DOMAIN["cp"]
            or (frame["run_id"], frame["branch_id"]) != history.owner):
        raise G2IntegrityError("Foreign season checkpoint")
    events = _Sequence(reader, "cp.events", summary, manifest)
    positions = range(events.part["count"])

    def event_at(index):
        text = reader.get_blob(events.digest(index))
        data = json.loads(text)
        native = data["schema_version"] == NATIVE_WEEK_SCHEMA
        date = data["advance"]["target_week"] if native else data["week"]
        week = RunWeekPosition.model_validate_json(u_text(date))
        clock = history.clock
        if ((week.calendar.weeks_per_year, week.calendar.start_year, week.calendar.season_start_year_week)
                != (clock.weeks_per_year, clock.start_year, clock.season_start_year_week)
                or week.calendar.season_count > clock.season_count
                or week.ordinal != clock.ordinal(week.season_index, week.week)):
            raise G2IntegrityError("Season event has a different Run clock")
        return week.ordinal, native, text

    first = bisect_left(positions, start, key=lambda i: event_at(i)[0])
    last = bisect_left(positions, stop, lo=first, key=lambda i: event_at(i)[0])
    ordinal, slots = start, []
    for index in range(first, last):
        n, native, text = event_at(index)
        if not ordinal <= n < stop:
            raise G2IntegrityError("Season events out of order")
        if n != ordinal:
            if slots:
                yield from completed_tournaments(tuple(slots))
            slots, ordinal = [], n
        if native:
            continue
        slot = GlobalSlot.model_validate_json(text)
        if (slot.run_id, slot.branch_id) != history.owner or slot.remaining:
            raise G2IntegrityError("Foreign or incomplete slot in a closed season")
        slots.append(slot)
    if slots:
        yield from completed_tournaments(tuple(slots))


def _project(reader, header, marker, closing, *, reconstruction=None, publication_week=None):
    history = _History(reader, header)
    summary = reader.get_json(header["summary"])
    season = marker["season_index"]
    width = history.clock.weeks_per_year
    start = max(history.first, history.clock.ordinal(season, 1))
    last = width if publication_week is None else publication_week - 1
    stop = history.clock.ordinal(season, last) + 1
    countries = _countries(reader, header, summary, stop - 1)
    pending = _confirmed(reader, history, summary, marker, start)
    players, tournaments, match_ids = {}, [], set()
    ranked, awards, points, last_week = 0, 0, 0, 0

    def player(pid):
        return players.setdefault(pid, {
            "player_id": pid, "origin_country": countries.get(pid),
            "wins": 0, "losses": 0, "titles": [], "awarded_points": 0,
            "closing_rank": None, "closing_points": None,
        })

    for row in closing["rows"]:
        player(row["player_id"]).update(closing_rank=row["rank"], closing_points=row["points"])
    for event in _played(reader, history, header, summary, start, stop):
        eid = event.tournament_id
        if eid not in pending or (event.run_id, event.branch_id) != history.owner:
            raise G2IntegrityError("Unexpected played Edition")
        authority, command, confirmed = pending.pop(eid)
        derived = edition_results(authority, event)
        if [r.model_dump(mode="json") for r in derived] != confirmed:
            raise G2IntegrityError("Season result differs from the accepted confirmation")
        for r in derived:
            if r.ranked:
                player(r.player_id)["awarded_points"] += r.points
                awards += 1
                points += r.points
                last_week += int(event.week.week == width)
        ranked += int(any(r.ranked for r in derived))
        # The final is last only in the ordinary 4/8 knockout. Other
        # formats carry their own terminal or standings authority.
        champion = (event.matches[-1].result.winner_player_id
                    if authority.edition.schema_version.endswith(".v2") else event.winner_player_id)
        if champion is not None:
            player(champion)["titles"].append(eid)
        played = []
        for match in event.matches:
            if match.match_id in match_ids or match.week != event.week:
                raise G2IntegrityError("Duplicate or mistimed season match")
            match_ids.add(match.match_id)
            outcome = match.result
            player(outcome.winner_player_id)["wins"] += 1
            player(outcome.loser_player_id)["losses"] += 1
            played.append({"match_id": match.match_id, "winner": outcome.winner_player_id,
                           "loser": outcome.loser_player_id, "rallies": len(outcome.rally_log.events)})
        tournaments.append({
            "edition_id": eid, "name": authority.edition.name, "week": event.week.week,
            "winner": champion, "matches": played, "results": confirmed,
            "confirmation": command, "tournament_fingerprint": event.fingerprint,
            "walkovers": len(getattr(event, "walkovers", ())),
        })
    if pending or (ranked, awards, points, last_week) != (
            marker["ranked_editions"], marker["awards"], marker["awarded_points"], marker["last_week_awards"]):
        raise G2IntegrityError("Played season and sealed totals disagree")
    countries_seen = Counter(p["origin_country"] for p in players.values() if p["origin_country"] is not None)
    titles = Counter(p["origin_country"] for p in players.values() for _ in p["titles"])
    body = {
        "schema_version": "g2.l5.season_results.v1",
        "run_id": marker["run_id"], "branch_id": marker["branch_id"], "season_index": season,
        "closure": marker.get("fingerprint"), "policy": marker["outgoing_policy"],
        "coverage": {"scope": "confirmed_global_slots", "first_tour_week": start - season * width + 1,
                     "last_tour_week": last, "missing_start": start != season * width,
                     "opening_fixture": "excluded", "unknown_origin_players": len(players) - sum(countries_seen.values())},
        "number_one": closing["rows"][0]["player_id"] if closing["rows"] else None,
        "closing_ranking": closing, "tournaments": tournaments, "players": [players[k] for k in sorted(players)],
        "titles_by_origin": {k: titles[k] for k in sorted(countries_seen) if titles[k]},
        "matches": len(match_ids), "rallies": sum(m["rallies"] for t in tournaments for m in t["matches"]),
        "points_awarded": points, "points_counted": sum(r["points"] for r in closing["rows"]),
    }
    if reconstruction is not None:
        body.update(schema_version="g2.l5.season_projection.v1", reconstruction=reconstruction)
    if publication_week is not None:
        # Keep a live report visibly distinct from both closing formats.
        body["schema_version"] = "g2.l5.published_results.v1"
        body["publication_week"] = publication_week
        body["official_ranking"] = body.pop("closing_ranking")
        del body["closure"]
        for row in body["players"]:
            row["published_rank"] = row.pop("closing_rank")
            row["published_points"] = row.pop("closing_points")
    return {**body, "fingerprint": canonical_hash(body)}


def read_season_results(store, source, season_index):
    """Read an immutable, reproducible detail using the explicit Saved pin."""
    archive = read_closing(store, source, season_index)
    marker = archive["marker"]
    reader = store.fresh_reader()
    try:
        reader.db.execute("BEGIN")
        reader.assert_same_file()
        if reader.branch_head(source.run_id, source.pointer_id) != (source.revision_id, source.root):
            raise G2ConflictError("Saved season results HEAD moved")
        # Prefer the exact pre-transition revision when the command followed
        # a Save. For a multi-command draft use the receipt and week fences.
        single = marker["step"] == 1
        rid, root = ((marker["base_revision_id"], marker["base_root"]) if single
                     else (source.revision_id, source.root))
        header = reader.read_header(source.run_id, rid, root)
        if (header["sporting_branch_id"] != source.branch_id or (single and (
                header["checkpoint_fingerprint"] != marker["source_checkpoint"]
                or header["tour_fingerprint"] != marker["source_tour"]))):
            raise G2IntegrityError("Season results base differs from the confirmed transition")
        results = _project(reader, header, marker, archive["closing_ranking"])
        reader.assert_same_file()
        return results
    finally:
        reader.close()
