"""Cross-check only the two four-player W80 restart fixtures against the Saved draw."""

from __future__ import annotations

from tools.release_standalone import require

# The existing fixtures use a reviewed four-player knockout. These values
# must not be used as a schedule for other tournaments or configurations.
POINTS = {"champion": 100, "finalist": 60, "semifinal": 30}


def _outcome(match):
    result = match["result"]
    require(match["match_id"] == result["match_id"], "Saved match identity differs")
    pair = result["winner_player_id"], result["loser_player_id"]
    players = {result["player_a_id"], result["player_b_id"]}
    require(len(players) == 2 and players == set(pair), "Saved match opponents differ")
    return pair


def _stages(tournament, players):
    matches = tournament["matches"]
    require(len(matches) == len({row["match_id"] for row in matches}) == 3, "Saved draw differs")
    final = tournament["tournament_id"] + ":final"
    outcomes = {row["match_id"]: _outcome(row) for row in matches}
    require(final in outcomes, "Saved final missing")
    champion, runner_up = outcomes.pop(final)
    require({p for pair in outcomes.values() for p in pair} == players, "Saved semifinals differ")
    require({winner for winner, _ in outcomes.values()} == {champion, runner_up}, "Saved finalists differ")
    stages = {loser: "semifinal" for _, loser in outcomes.values()}
    return {**stages, champion: "champion", runner_up: "finalist"}


def _by_player(rows, players):
    mapped = {row["player_id"]: row for row in rows}
    require(len(rows) == 4 and set(mapped) == players, "Cup population differs")
    return mapped


def _exact(value, expected):
    return type(value) is int and value == expected


def _check_prepared(tournament, stages):
    policy = tournament["prepared_policy"]
    for stage, points in POINTS.items():
        require(_exact(policy[stage], points), "Saved points policy differs")
    awards = _by_player(tournament["prepared_awards"], set(stages))
    for player, stage in stages.items():
        row = awards[player]
        require(row["reached_stage"] == stage, "Saved stage differs from played results")
        actual = row["main_points"]
        require(_exact(actual, POINTS[stage]), "Saved points differ from played results")


def _check_publication(selected, stages):
    edition = selected["editions"][0]
    require(stages.get(edition["champion_player_id"]) == "champion", "Season champion differs from Saved final")
    require(stages.get(edition["finalist_player_id"]) == "finalist", "Season finalist differs from Saved final")
    rows = _by_player(selected["players"], set(stages))
    for player, stage in stages.items():
        row = rows[player]
        points = row["awarded_points"]
        require(_exact(points, POINTS[stage]), "Season points differ from Saved finish")
        require(_exact(row["titles"], int(stage == "champion")), "Season titles differ")
        require(_exact(row["finals"], int(stage == "finalist")), "Season finals differ")


def _saved_cup(detail, edition):
    state = detail["payload"]["content"]["native_fork_runtime"]["state"]
    sources = [row for row in state["tournaments"] if row["tournament_id"] == edition]
    require(len(sources) == 1, "Missing or repeated Saved cup")
    return sources[0]


def _entrants(tournament, tour):
    players = {row["player_id"] for row in tour["players"]}
    require(len(players) == 4, "Invalid cup players")
    require(all(isinstance(p, str) and p for p in players), "Invalid cup player ID")
    entrants = tournament["entrant_ids"]
    require(len(entrants) == 4 and set(entrants) == players, "Saved entrants differ")
    return players


def check_restart_cup(detail, tour, selected):
    """Call only after authenticating the active Saved HEAD and the edition ID."""
    tournament = _saved_cup(detail, selected["editions"][0]["edition_id"])
    stages = _stages(tournament, _entrants(tournament, tour))
    _check_prepared(tournament, stages)
    _check_publication(selected, stages)
