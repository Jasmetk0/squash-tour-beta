"""Bind the Shell browser evidence to immutable Saved revisions in its own SQLite."""
from __future__ import annotations

import json
import sqlite3

from beta_engine.infrastructure.db.saved_v2_store import read_payload
from tools.release_calendar_checks import check_fields, mapping, nonempty, require, sequence
from tools.release_calendar_shell import CLOCK


def player_ids(players: list) -> set[str]:
    rows = sequence(players, "Missing Shell players")
    require(len(rows) == 1000, "Shell requires 1,000 actual players")
    ids = {mapping(row, "Malformed player").get("player_id") for row in rows}
    require(len(ids) == 1000 and all(map(nonempty, ids)), "Shell player identities differ")
    return ids


def _content(db: sqlite3.Connection, run: str, revision: str) -> dict:
    row = db.execute(
        "SELECT payload_json FROM branch_saved_revisions WHERE run_id=? AND revision_id=?",
        (run, revision),
    ).fetchone()
    require(row is not None, "Missing Shell Saved revision")
    payload = json.loads(read_payload(db, run, row[0]))
    return mapping(payload.get("content"), "Missing Saved content")


def _population(content: dict, expected_pros: int) -> set[str]:
    state = content["initial_world"]["state"]
    check_fields(state, {"schema_version": "initial_world_state.v2"})
    require(len(state["players"]) == 1000, "Initial world population differs")
    life = content["player_lifecycle"]["states"][0]
    check_fields(life, {"initialization_stage": "population_only"})
    check_fields(life["week"], {"calendar": CLOCK})
    identities = player_ids(life["players"])
    opened = state["initial_turn_pro"]
    check_fields(opened, {"schema_version": "initial_turn_pro.v2"})
    pros = {p["player_id"] for p in life["players"] if "tour_entry_week" in p}
    require(type(expected_pros) is int and len(pros) == expected_pros,
            "Opening professional count differs")
    require(pros == set(opened["professional_player_ids"]), "Opening professional identities differ")
    return identities


def revision_ids(evidence: dict) -> dict:
    bracket = evidence["calendar_native_four_player_knockout"]
    refs = {
        "population": evidence["custom_calendar_population_adopt_save_reload"]["saved_revision_id"],
        "health": evidence["custom_calendar_initial_health"]["saved_revision_id"],
        "edited": evidence["custom_calendar_health_edit"]["saved_revision_id"],
        "extension": evidence["custom_calendar_horizon_extension"]["new_saved_head"],
        "match": evidence["calendar_native_match_save_replay"]["new_saved_revision"],
        "knockout": bracket["saved_revision"],
        "points": bracket["prepared_awards_manual_second_save"],
        "extended_points": bracket["extended_scored_saved_head"],
    }
    require(all(map(nonempty, refs.values())) and len(set(refs.values())) == len(refs),
            "Shell requires distinct Saved outcomes")
    return refs


def _chain(history: dict, revisions: list[str]) -> str:
    branch = history[revisions[0]][0]
    for previous, current in zip(revisions, revisions[1:]):
        require(history[current] == (branch, previous), "Shell revision ancestry differs")
    return branch


def _forks(db: sqlite3.Connection, run: str, refs: dict, match: dict) -> tuple[str, str]:
    history = {rid: (owner, parent) for rid, owner, parent in db.execute(
        "SELECT revision_id, branch_id, parent_revision_id FROM branch_saved_revisions WHERE run_id=?",
        (run,),
    )}
    require(set(refs.values()) <= history.keys(), "Shell revisions belong to a different Run")
    source = _chain(history, [refs[k] for k in ("population", "health", "edited", "extension")])
    bracket = _chain(history, [refs[k] for k in ("knockout", "points", "extended_points")])
    exhibition = history[refs["match"]][0]
    require(len({source, bracket, exhibition}) == 3, "Shell requires two separate sporting forks")
    check_fields(match, {"branch_id": exhibition})
    branches = {bid: (owner, start, head) for bid, owner, start, head in db.execute(
        "SELECT branch_id, forked_from_branch_id, forked_from_saved_revision_id, "
        "saved_head_revision_id FROM run_branches WHERE run_id=?", (run,),
    )}
    for branch, role in ((exhibition, "population"), (bracket, "extension")):
        require(branches[branch][:2] == (source, refs[role]), "Wrong Shell fork origin")
    _chain(history, [refs["extension"], branches[source][2]])
    _chain(history, [refs["match"], branches[exhibition][2]])
    head = branches[bracket][2]
    week_save = history[head][1]
    first_continuation = history[week_save][1]
    _chain(history, [refs["extended_points"], first_continuation, week_save, head])
    return week_save, head


def _health(content: dict, ids: set[str], records: list) -> None:
    health = content["player_health_state"]["state"]["players"]
    require(player_ids(health) == ids, "Saved Health population differs")
    edits = [record for row in health for record in row["records"]]
    require(edits == records, "Saved Health edit differs")


def validate_shell_state(db: sqlite3.Connection, evidence: dict) -> dict:
    run = evidence["custom_calendar_creation"]["run_id"]
    refs = revision_ids(evidence)
    weekly, head = _forks(db, run, refs, evidence["calendar_native_match_save_replay"])
    count = evidence["custom_calendar_population_adopt_save_reload"]["opening_professionals_preserved"]
    ids = _population(_content(db, run, refs["population"]), count)
    _health(_content(db, run, refs["health"]), ids, [])
    _health(_content(db, run, refs["edited"]), ids, [evidence["custom_calendar_health_edit"]["record"]])
    state = _content(db, run, weekly)["calendar_player_sporting_checkpoint"]["state"]
    check_fields(state, {"schema_version": "calendar_sporting_checkpoint.v3",
                         "annual_development_applied": True})
    check_fields(state["week"], {"week": 2, "season_index": 0})
    require(player_ids(state["players"]) == ids, "Sporting Week 2 roster differs")
    return {"run_id": run, "players": len(ids), "opening_professionals": count,
            "revisions": refs, "week_two_save": weekly, "final_match_save": head}
