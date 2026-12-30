"""Independent, fixture-specific checks. Agreement between two builds is separate."""
from collections import Counter


def require(condition, rule):
    if not condition:
        raise AssertionError(rule)


def check_match(mid, match):
    result = match["result"]
    sides = {result["player_a_id"], result["player_b_id"]}
    require(len(sides) == 2 and sides == {result["winner_player_id"], result["loser_player_id"]},
            "match participants")
    require(mid == match["match_id"] == result["match_id"], "match identity")
    log = result["rally_log"]
    events = log["events"]
    require(len(events) == log["total_rallies"] > 0, "rally count")
    require(result["timeline_log"]["events"] and result["stamina_log"]["transitions"], "missing logs")
    set_wins = Counter()
    end = {}
    for i, event in enumerate(events, 1):
        require(event["match_id"] == mid and event["rally_index"] == i, "rally order")
        require(event["rally_seed"].isdigit(), "rally seed")
        before, after = event["score_before"], event["score_after"]
        require({before["player_a_id"], before["player_b_id"]} == sides, "rally sides")
        end[event["set_number"]] = {after["player_a_id"]: after["points_a"],
                                    after["player_b_id"]: after["points_b"]}
    for number, game in enumerate(result["sets"], 1):
        winner, loser = game["winner_player_id"], game["loser_player_id"]
        require({winner, loser} == sides and game["set_number"] == number, "set participants")
        if not game["ended_by_retirement"]:
            high, low = game["winner_games"], game["loser_games"]
            require(high >= result["games_to"] and high - low >= result["win_by"], "set margin")
            require(end.get(number) == {winner: high, loser: low}, "set and rally score")
            set_wins[winner] += 1
    if result["retired_player_id"] is None:
        require(set_wins[result["winner_player_id"]] == result["best_of"] // 2 + 1,
                "match winner")
        require(all(set_wins[p] == result["sets_won"][p] for p in sides), "game tally")


def check_round(operation, matches, entrants, semis):
    for mid, match in matches.items():
        check_match(mid, match)
    players = [m["result"][k] for m in matches.values() for k in ("player_a_id", "player_b_id")]
    if operation == "semis":
        require(len(players) == len(set(players)) == 4 and set(players) == set(entrants), "draw field")
        require(len({m["source_checkpoint_fingerprint"] for m in matches.values()}) == 1,
                "pre-slot snapshot")
    else:
        require(len(players) == 2 and set(players) == set(semis), "advancement")


def check_ranking(rows, entrants, finalists, champion):
    actual = {row["player_id"]: row["points"] for row in rows}
    require(len(rows) == len(actual) and set(entrants) <= actual.keys(), "ranking identities")
    require([row["points"] for row in rows] == sorted(actual.values(), reverse=True), "ranking order")
    for player, points in actual.items():
        expected = 100 if player == champion else 60 if player in finalists else 30 if player in entrants else 0
        require(points == expected, "Native Cup awards")
