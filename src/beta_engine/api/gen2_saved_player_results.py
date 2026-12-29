"""Bounded player history from authenticated draws and confirmed sporting evidence.

The catalogue touches Edition authorities only. Match/rally reconstruction is
restricted to the requested result page and the existing Saved reader.
"""

import json
from contextlib import closing
from operator import attrgetter

from beta_engine.domain.rankings.points import knockout_loss_point_stage
from beta_engine.experiment_gen2 import history_lookup, saved_reader
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.ledger import G2IntegrityError

PAGE_SIZE = 4
_ENTRY_FIELDS = {"edition", "draw", "canonical_binding", "result_confirmed", "tournament_fingerprint", "played_saved_head"}


def _brackets(draw):
    if draw["schema_version"] not in ("tournament_draw_authority.v1", "tournament_draw_authority.v2"):
        raise G2IntegrityError("Unsupported Saved draw for player results")
    qualification = [draw["qualification"]] if draw.get("qualification") else draw.get("qualification_sections", [])
    return (draw["main"], *qualification)


def _concrete_slots(bracket):
    return {slot["player_id"] for slot in bracket["slots"] if slot["entrant_kind"] == "player"}


def _draw_players(draw):
    if draw["schema_version"] == "native_group_draw.v1":
        return {slot["player_id"] for slot in draw["topology"]["group_slots"]}
    return set().union(*map(_concrete_slots, _brackets(draw)))


def _entrants(authority):
    binding = authority.get("canonical_binding")
    # Frozen template seats keep the original input alongside the effective
    # draw. A withdrawn direct entrant has no result in the latter.
    if binding is None or binding.get("main_repair") is not None:
        return _draw_players(authority["draw"])
    source = binding["draw_input"]
    return set(source["direct_main_player_ids"]) | set(source.get("wild_card_player_ids", ())) | set(source["qualification_player_ids"])


def _confirmed_summary(authority, clock, as_of):
    edition = authority["edition"]
    week = edition["week"]
    if clock.ordinal(week["season_index"], week["week"]) > as_of:
        raise G2IntegrityError("Confirmed Edition is later than the Saved Tour")
    if not all((authority["draw"], authority["tournament_fingerprint"], authority["played_saved_head"])):
        raise G2IntegrityError("Confirmed Edition lacks its frozen draw or terminal source")
    return {"edition_id": edition["edition_id"], "name": edition["name"],
            "season_index": week["season_index"], "week": week["week"], "ranked": edition["ranked"],
            "source_fingerprint": authority["tournament_fingerprint"]}


def _entry(authority, player_id, clock, as_of):
    if not authority["result_confirmed"]:
        return None
    summary = _confirmed_summary(authority, clock, as_of)
    return summary if player_id in _entrants(authority) else None


def _authorities(probe):
    with closing(history_lookup.read_all(probe.sink, _directory(probe, "tour.editions"))) as texts:
        for text in texts:
            yield json.loads(text)
    for authority in probe.signed.editions:
        yield authority.model_dump(mode="json", include=_ENTRY_FIELDS)


def _require_unique(rows, field, message):
    if len({r[field] for r in rows}) != len(rows):
        raise G2IntegrityError(message)


def _catalogue(probe, player_id):
    with closing(_authorities(probe)) as authorities:
        rows = (_entry(authority, player_id, probe.clock, probe.signed.week.ordinal) for authority in authorities)
        entries = list(filter(None, rows))
    _require_unique(entries, "edition_id", "Duplicate confirmed player Edition")
    return sorted(entries, key=lambda row: (row["season_index"], row["week"], row["edition_id"]), reverse=True)


def player_editions(probe, player_id):
    return saved_reader.shown(probe, ("player-editions", player_id), lambda: _catalogue(probe, player_id))


def _node_stage(draw_type, reached, final_round, won):
    if not won:
        return knockout_loss_point_stage(draw_type=draw_type, round_number=reached, final_round=final_round)
    if reached == final_round:
        return {"main": "champion", "qualification": "qualification_winner"}[draw_type]
    return None


def _bracket_stage(bracket, actual, player_id):
    final_round = max(node.round_number for node in bracket.nodes)
    nodes = sorted(bracket.nodes, key=attrgetter("round_number"), reverse=True)
    stages = (_node_stage(bracket.draw_type, node.round_number, final_round,
                          actual[node.node_id]["winner_player_id"] == player_id)
              for node in nodes if node.node_id in actual)
    return next(filter(None, stages), None)


def _main_stage(bracket, actual, player_id):
    stage = _bracket_stage(bracket, actual, player_id)
    if stage is not None:
        return stage
    return "main_draw_participant" if any(node.node_id in actual for node in bracket.nodes) else None


def _actual_stage(authority, matches, player_id):
    # Unranked canonical Editions have no ranking award. A recorded loss or
    # terminal win in the exact frozen bracket still proves sporting placement.
    if authority.canonical_binding is None:
        return None
    actual = {match["match_id"]: match for match in matches}
    main = _main_stage(authority.draw.main, actual, player_id)
    if main is not None:
        return main
    stages = (_bracket_stage(section, actual, player_id) for section in authority.draw.qualification_brackets)
    return next(filter(None, stages), None)


def _award_row(rows, player_id):
    awards = [row for row in rows if row["player_id"] == player_id]
    _require_unique(awards, "player_id", "Duplicate confirmed award for player")
    return next(iter(awards), None)


def _own_matches(matches, player_id):
    own = [row for row in matches if player_id in (row["player_a_id"], row["player_b_id"])]
    _require_unique(own, "match_id", "Duplicate confirmed player match")
    return own


def _ranked_points(entry, award):
    if entry["ranked"] and award is not None:
        return {key: award[key] for key in ("qualification_points", "main_points")}
    return {"qualification_points": None, "main_points": None}


def _confirmed_authority(probe, entry):
    authority = probe.history_edition(entry["edition_id"])
    if authority is None:
        raise G2IntegrityError("Player result lacks the selected confirmed Edition")
    if (authority.result_confirmed, authority.tournament_fingerprint) != (True, entry["source_fingerprint"]):
        raise G2IntegrityError("Player result differs from the selected confirmed Edition")
    return authority


def player_result(probe, entry, player_id, played):
    authority = _confirmed_authority(probe, entry)
    evidence = played(probe, entry["edition_id"])
    own = _own_matches(evidence["matches"], player_id)
    wins = sum(m["winner_player_id"] == player_id for m in own)
    award = _award_row(evidence["results"], player_id)
    stage = award["stage"] if award is not None else _actual_stage(authority, own, player_id)
    return {**entry, "player_id": player_id, "stage": stage, "wins": wins, "losses": len(own) - wins,
            **_ranked_points(entry, award)}
