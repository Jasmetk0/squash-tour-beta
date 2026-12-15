"""Recompute the W6 winners and published awards without the production ranking helpers."""

import hashlib
import json
from itertools import groupby
from operator import itemgetter

EDITIONS = ("parallel-a", "parallel-b")


def _check_score(score, players, points):
    a, b = players
    assert (score["player_a_id"], score["player_b_id"]) == players
    assert (score["points_a"], score["points_b"]) == (points[a], points[b])


def _set_winner(players, events, summary):
    points = dict.fromkeys(players, 0)
    for event in events:
        high, low = sorted(points.values(), reverse=True)
        assert high < 11 or high - low < 2
        _check_score(event["score_before"], players, points)
        scorer = event["winner_player_id"]
        if scorer is not None:  # A replay awards no point.
            assert scorer in points
            points[scorer] += 1
        _check_score(event["score_after"], players, points)
    winner, loser = sorted(players, key=points.__getitem__, reverse=True)
    assert points[winner] == max(11, points[loser] + 2)
    assert not summary["ended_by_retirement"]
    assert (summary["winner_player_id"], summary["loser_player_id"]) == (winner, loser)
    assert (summary["winner_games"], summary["loser_games"]) == (points[winner], points[loser])
    return winner


def _match_winner(result, displayed):
    players = (result["player_a_id"], result["player_b_id"])
    assert players == (displayed["player_a_id"], displayed["player_b_id"])
    assert players[0] != players[1]
    assert (result["best_of"], result["games_to"], result["win_by"]) == (5, 11, 2)
    assert result["termination_reason"] == "COMPLETED"
    events = result["rally_log"]["events"]
    assert len(events) == displayed["rally_count"] > 0
    sets = groupby(events, key=itemgetter("set_number"))
    wins = dict.fromkeys(players, 0)
    for number, (summary, group) in enumerate(zip(result["sets"], sets, strict=True), 1):
        assert number == summary["set_number"] == group[0]
        assert max(wins.values()) < 3
        wins[_set_winner(players, group[1], summary)] += 1
    winner, loser = sorted(players, key=wins.__getitem__, reverse=True)
    assert wins[winner] == 3 and wins == result["sets_won"]
    assert winner == result["winner_player_id"] == displayed["winner_player_id"]
    assert loser == result["loser_player_id"]


def check_rallies(matches, evidence):
    displayed = {row["match_id"]: row for edition in evidence.values() for row in edition["matches"]}
    assert len(displayed) == len(matches) == 6
    for match in matches:
        assert match["match_id"] == match["result"]["match_id"]
        _match_winner(match["result"], displayed[match["match_id"]])


def _finishers(match, slot):
    assert match["slot"] == slot and match["rally_count"] > 0
    players = {match["player_a_id"], match["player_b_id"]}
    winner = match["winner_player_id"]
    assert len(players) == 2 and winner in players
    (loser,) = players - {winner}
    return winner, loser


def _awards(edition_id, matches):
    by_id = {match["match_id"]: match for match in matches}
    assert len(by_id) == len(matches) == 3
    winner_a, loser_a = _finishers(by_id[edition_id + ":sf1"], 4)
    winner_b, loser_b = _finishers(by_id[edition_id + ":sf2"], 4)
    winner, runner_up = _finishers(by_id[edition_id + ":final"], 5)
    assert {winner, runner_up} == {winner_a, winner_b}
    assert len({winner, runner_up, loser_a, loser_b}) == 4
    return {
        winner: ("champion", 100),
        runner_up: ("finalist", 60),
        loser_a: ("semifinal", 30),
        loser_b: ("semifinal", 30),
    }


def _contribution(result, edition_id, expected):
    assert result["edition_id"] == edition_id
    assert (result["stage"], result["main_points"]) == expected
    assert result["qualification_points"] == 0
    assert result["completed_week"] == {"season_index": 0, "week": 4}
    assert result["first_publication_week"] == {"season_index": 0, "week": 5}
    assert result["validity_weeks"] == 6 and result["ranked"]
    assert result["terminal_status"] == "completed"
    return {key: value for key, value in result.items() if key != "stage"}


def _check_publication(rows, expected):
    assert len(rows) == 8
    assert [row["rank"] for row in rows] == list(range(1, 9))
    assert [row["points"] for row in rows] == [100, 100, 60, 60, 30, 30, 30, 30]
    assert {row["player_id"] for row in rows} == set(expected)
    for row in rows:
        item = expected[row["player_id"]]
        assert row["points"] == item["main_points"]
        assert row["counted_results"] == [item] and row["disciplinary_zeros"] == []


def player_token(view, player):
    identity = {"run": view["run_id"], "branch": view["branch_id"], "player": player}
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def check_first_publication_order(week4, week5):
    # Each player has one W4 result, no previous rank and no zeros. Equal points
    # therefore imply equal result and age profiles in this application-based fixture.
    assert week4["state"]["rankings"][-1]["rows"] == []
    tokens = {}
    for edition in week4["state"]["editions"]:
        for entry in edition["submissions"]:
            player = entry["player_id"]
            assert player not in tokens
            tokens[player] = player_token(week4, player)
            assert tokens[player] == entry["nr_tie_break_token"]
    assert set(tokens) == set(week5["contributions"]) and len(set(tokens.values())) == 8
    ranking = week5["state"]["rankings"][-1]
    assert ranking["policy"]["tie_break_version"] == "result_profile_age_previous_token.v1"
    points = {pid: rows[0]["main_points"] for pid, rows in week5["contributions"].items()}
    expected_order = sorted(tokens, key=lambda pid: (-points[pid], tokens[pid]))
    assert [row["player_id"] for row in ranking["rows"]] == expected_order


def check_awards(view, status):
    evidence = view["edition_evidence"]
    assert set(evidence) == set(EDITIONS)
    expected = {}
    for edition_id, edition in evidence.items():
        awards = _awards(edition_id, edition["matches"])
        assert len(edition["results"]) == 4
        for result in edition["results"]:
            player = result["player_id"]
            assert player not in expected
            expected[player] = _contribution(result, edition_id, awards[player])
            assert view["contributions"][player] == [dict(expected[player], status=status)]
    assert set(expected) == set(view["contributions"]) and len(expected) == 8
    if status == "counted":
        _check_publication(view["state"]["rankings"][-1]["rows"], expected)
