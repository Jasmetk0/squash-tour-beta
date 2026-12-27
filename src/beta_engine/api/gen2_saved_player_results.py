"""Bounded player history from authenticated draws and confirmed sporting evidence.

The catalogue touches Edition authorities only. Match/rally reconstruction is
restricted to the requested result page and the existing Saved reader.
"""

import json
from contextlib import closing

from beta_engine.domain.rankings.points import knockout_loss_point_stage
from beta_engine.experiment_gen2 import history_lookup, saved_reader
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.ledger import G2IntegrityError

PAGE_SIZE = 4
_ENTRY_FIELDS = {"edition", "draw", "canonical_binding", "result_confirmed", "tournament_fingerprint", "played_saved_head"}


def _draw_players(draw):
    if draw["schema_version"] == "native_group_draw.v1":
        return {slot["player_id"] for slot in draw["topology"]["group_slots"]}
    if draw["schema_version"] not in ("tournament_draw_authority.v1", "tournament_draw_authority.v2"):
        raise G2IntegrityError("Unsupported Saved draw for player results")
    qualification = [draw["qualification"]] if draw.get("qualification") else draw.get("qualification_sections", [])
    return {slot["player_id"] for bracket in [draw["main"], *qualification]
            for slot in bracket["slots"] if slot["entrant_kind"] == "player"}


def _entrants(authority):
    binding = authority.get("canonical_binding")
    if binding is None:
        return _draw_players(authority["draw"])
    source = binding["draw_input"]
    return set(source["direct_main_player_ids"]) | set(source.get("wild_card_player_ids", ())) | set(source["qualification_player_ids"])


def _entry(authority, player_id, clock, as_of):
    if not authority["result_confirmed"]:
        return None
    edition = authority["edition"]
    week = edition["week"]
    if clock.ordinal(week["season_index"], week["week"]) > as_of:
        raise G2IntegrityError("Confirmed Edition is later than the Saved Tour")
    if not all(authority[key] for key in ("draw", "tournament_fingerprint", "played_saved_head")):
        raise G2IntegrityError("Confirmed Edition lacks its frozen draw or terminal source")
    if player_id not in _entrants(authority):
        return None
    return {"edition_id": edition["edition_id"], "name": edition["name"],
            "season_index": week["season_index"], "week": week["week"], "ranked": edition["ranked"],
            "source_fingerprint": authority["tournament_fingerprint"]}


def _authorities(probe):
    with closing(history_lookup.read_all(probe.sink, _directory(probe, "tour.editions"))) as texts:
        for text in texts:
            yield json.loads(text)
    for authority in probe.signed.editions:
        yield authority.model_dump(mode="json", include=_ENTRY_FIELDS)


def _catalogue(probe, player_id):
    entries = []
    with closing(_authorities(probe)) as authorities:
        for authority in authorities:
            row = _entry(authority, player_id, probe.clock, probe.signed.week.ordinal)
            if row is not None:
                entries.append(row)
    if len({r["edition_id"] for r in entries}) != len(entries):
        raise G2IntegrityError("Duplicate confirmed player Edition")
    return sorted(entries, key=lambda row: (row["season_index"], row["week"], row["edition_id"]), reverse=True)


def player_editions(probe, player_id):
    return saved_reader.shown(probe, ("player-editions", player_id), lambda: _catalogue(probe, player_id))


def _bracket_stage(bracket, actual, player_id):
    final_round = max(node.round_number for node in bracket.nodes)
    for node in sorted(bracket.nodes, key=lambda node: node.round_number, reverse=True):
        match = actual.get(node.node_id)
        if match is None:
            continue
        if match["winner_player_id"] != player_id:
            return knockout_loss_point_stage(draw_type=bracket.draw_type, round_number=node.round_number,
                                             final_round=final_round)
        if node.round_number == final_round:
            return "champion" if bracket.draw_type == "main" else "qualification_winner"
    return None


def _actual_stage(authority, matches, player_id):
    # Unranked canonical Editions have no ranking award. A recorded loss or
    # terminal win in the exact frozen bracket still proves sporting placement.
    if authority.canonical_binding is None:
        return None
    actual = {match["match_id"]: match for match in matches}
    main = authority.draw.main
    stage = _bracket_stage(main, actual, player_id)
    if stage is not None:
        return stage
    if any(node.node_id in actual for node in main.nodes):
        return "main_draw_participant"
    for section in authority.draw.qualification_brackets:
        stage = _bracket_stage(section, actual, player_id)
        if stage is not None:
            return stage
    return None


def _award_row(rows, player_id):
    awards = [row for row in rows if row["player_id"] == player_id]
    if len(awards) > 1:
        raise G2IntegrityError("Duplicate confirmed award for player")
    return awards[0] if awards else None


def _match_counts(matches, player_id):
    own = [row for row in matches if player_id in (row["player_a_id"], row["player_b_id"])]
    if len({m["match_id"] for m in own}) != len(own):
        raise G2IntegrityError("Duplicate confirmed player match")
    wins = sum(m["winner_player_id"] == player_id for m in own)
    return own, wins


def player_result(probe, entry, player_id, played):
    authority = probe.history_edition(entry["edition_id"])
    if authority is None or not authority.result_confirmed or authority.tournament_fingerprint != entry["source_fingerprint"]:
        raise G2IntegrityError("Player result differs from the selected confirmed Edition")
    evidence = played(probe, entry["edition_id"])
    own, wins = _match_counts(evidence["matches"], player_id)
    award = _award_row(evidence["results"], player_id)
    if award is not None:
        stage = award["stage"]
    else:
        stage = _actual_stage(authority, own, player_id)
    ranked_award = award if entry["ranked"] else None
    return {**entry, "player_id": player_id, "stage": stage, "wins": wins, "losses": len(own) - wins,
            "main_points": ranked_award["main_points"] if ranked_award else None,
            "qualification_points": ranked_award["qualification_points"] if ranked_award else None}
