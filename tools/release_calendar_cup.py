"""Cross-check only the two four-player W80 restart fixtures against the Saved draw."""

from __future__ import annotations

from beta_engine.domain.run_packages import canonical_hash
from tools.release_standalone import _json_bytes, require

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
    expected = {tournament["tournament_id"] + suffix for suffix in (":sf1", ":sf2", ":final")}
    require(set(outcomes) == expected, "Saved round IDs differ")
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
    require(_exact(policy["validity_weeks"], 80), "Saved validity differs")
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
        require(_exact(row["edition_appearances"], 1), "Season appearances differ")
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
    require(isinstance(entrants, list) and len(entrants) == 4 and set(entrants) == players, "Saved entrants differ")
    return players


def check_restart_cup(detail, tour, selected):
    """Call only after authenticating the active Saved HEAD and the edition ID."""
    tournament = _saved_cup(detail, selected["editions"][0]["edition_id"])
    stages = _stages(tournament, _entrants(tournament, tour))
    _check_prepared(tournament, stages)
    _check_publication(selected, stages)


def _scope(row):
    return row["run_id"], row["branch_id"]


def _check_archive(archive, selected, tour):
    require(_scope(archive) == _scope(selected) == _scope(tour), "Closed season scope differs")
    require(archive["saved_head_revision_id"] == tour["saved_head_revision_id"], "Archive HEAD differs")
    record = archive["seasons"][0]
    require(record["boundary_command_id"] == selected["boundary_command_id"], "Season boundary differs")
    require(record["season_label"] == selected["season_label"] == "2100/2101", "Archive season label differs")
    leader = record["leading_player"]
    require(leader["player_id"] == selected["editions"][0]["champion_player_id"], "Archive leader differs")
    require(_exact(leader["awarded_points"], POINTS["champion"]), "Archive champion points differ")
    require(_exact(leader["titles"], 1), "Archive champion titles differ")
    # These are the fingerprints of the serialized state. The outer Tour
    # fingerprint includes other data, and the last ranking may predate the final.
    expected = canonical_hash(tour["state"])
    for row in (selected, record, archive):
        require(row["source_tour_fingerprint"] == expected, "Closed season Tour fingerprint differs")


def _check_authority(tour, edition, event):
    require(event["scope"] == "configured_tour_knockout", "Saved tournament authority differs")
    require(_scope(event) == _scope(tour), "Saved tournament scope differs")
    week = event["week"]
    require(_exact(week["season_index"], 0) and _exact(week["week"], edition["week"]), "Saved cup week differs")
    items = [r for r in tour["state"]["editions"] if r["edition"]["edition_id"] == event["tournament_id"]]
    require(len(items) == 1 and items[0]["result_confirmed"] is True, "Saved cup is not uniquely confirmed")
    expected = canonical_hash(event)
    require(items[0]["tournament_fingerprint"] == edition["source_tournament_fingerprint"] == expected,
            "Tournament fingerprint differs")


def _check_sources(event):
    sporting = canonical_hash({k: v for k, v in event.items() if k != "prepared_awards"})
    policy = canonical_hash(event["prepared_policy"])
    for award in event["prepared_awards"]:
        require(award["source_policy_fingerprint"] == policy, "Award policy source differs")
        require(award["source_tournament_fingerprint"] == sporting, "Award sporting source differs")


def _check_draw(event):
    # Role derivation above is order independent. Check the actual frozen
    # draw separately, including the side of each entrant and the winners.
    first, second, final = event["matches"]
    winners = [m["result"]["winner_player_id"] for m in (first, second)]
    entrants = event["entrant_ids"]
    pairs = [entrants[:2], entrants[2:], winners]
    for suffix, match, expected in zip(("sf1", "sf2", "final"), (first, second, final), pairs, strict=True):
        require(_scope(match) == _scope(event), "Saved match scope differs")
        require(_json_bytes(match["week"]) == _json_bytes(event["week"]), "Saved match week differs")
        require(match["match_id"] == event["tournament_id"] + ":" + suffix, "Saved match order differs")
        result = match["result"]
        require([result["player_a_id"], result["player_b_id"]] == expected, "Saved match sides differ")


def check_cup_source(detail, tour, selected, archive):
    '''Check both the Saved source and the cross-endpoint projection for W80 only.'''
    state = detail["payload"]["content"]["native_fork_runtime"]["state"]
    require(_json_bytes(state["tour"]) == _json_bytes(tour["state"]), "Tour state differs from Saved HEAD")
    require(_scope(state["tour"]) == _scope(tour), "Saved Tour scope differs")
    _check_archive(archive, selected, tour)
    edition = selected["editions"][0]
    event = _saved_cup(detail, edition["edition_id"])
    _check_draw(event)
    _check_sources(event)
    _check_authority(tour, edition, event)


def _position(row, season, week):
    return _exact(row["season_index"], season) and _exact(row["week"], week)


def _signed_boundary(row):
    return (
        _position(row["completed_week"], 0, 80)
        and _position(row["target_week"], 1, 1)
        and row["public_event"]["kind"] == "season_transition_completed"
    )


def _check_terminal_marker(marker, selected):
    require(_scope(marker) == _scope(selected), "Closure scope differs")
    require(_position(marker["completed_week"], 0, 80), "Closure position differs")
    require(marker["parent_command_id"] == selected["boundary_command_id"] == "finish-original-run",
            "Original closure command differs")
    require(selected["next_season_index"] is None, "Original closure became a transition")
    require(marker["fingerprint"] == selected["closure_marker_fingerprint"], "Closure fingerprint differs")
    require(_json_bytes(marker["closing_ranking"]) == _json_bytes(selected["closing_ranking"]),
            "Closed ranking differs from Saved marker")


def check_closed_boundary(detail, selected, kind):
    # The extension has since advanced to S2W1 as well. Only its earlier
    # terminal marker can identify the original W80 closure and ranking.
    if kind == "extension":
        marker = detail["payload"]["run"]["native_branch_closures"][selected["branch_id"]]
        _check_terminal_marker(marker, selected)
        return
    state = detail["payload"]["content"]["native_fork_runtime"]["state"]["tour"]
    signed = [row for row in state["transitions"] if _signed_boundary(row)]
    require(len(signed) == 1, "Missing or duplicate signed W80 boundary")
    command = selected["boundary_command_id"]
    require(isinstance(command, str) and command == signed[0]["command_id"] and command.strip(),
            "Signed W80 command differs")
    require(_exact(selected["next_season_index"], 1), "Signed W80 target season differs")
    require("closure_marker_fingerprint" not in selected and "closing_ranking" not in selected,
            "Unexpected terminal closure for worker")
