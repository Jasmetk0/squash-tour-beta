"""Independent checks for the synthetic Native Cup and its current match format.

Derive the score from awarded points. No simulated probabilities, adjudication,
rehashing, or alternative interpretation of historical data lives here.
"""


def require(condition, rule, index=None):
    if not condition:
        raise AssertionError(rule if index is None else f"{rule} at index {index}")


def _check_links(mid, log, timeline, stamina):
    """MatchResult, MatchTimelineLog and MatchStaminaLog define these links."""
    require(
        mid == log["match_id"] == timeline["match_id"] == stamina["match_id"],
        "log identities",
    )
    require(log["input_snapshot_hash"] == timeline["input_snapshot_hash"], "log anchor")
    require(
        timeline["match_log_hash"] == stamina["timeline_log_hash"], "stamina anchor"
    )
    events, steps = timeline["events"], stamina["transitions"]
    require(
        len(events)
        == timeline["total_timeline_events"]
        == len(steps)
        == stamina["total_transitions"],
        "timeline length",
    )
    time_hash = timeline["input_snapshot_hash"]
    state_hash = stamina["timeline_log_hash"]
    states = stamina["initial_states"]
    for i, (event, step) in enumerate(zip(events, steps, strict=True), 1):
        require(mid == event["match_id"] == step["match_id"], "timeline identity", i)
        require(
            i
            == event["timeline_index"]
            == step["transition_index"]
            == step["source_timeline_index"],
            "timeline order",
            i,
        )
        require(
            event["previous_event_hash"] == time_hash
            and step["previous_transition_hash"] == state_hash,
            "timeline chain",
            i,
        )
        require(
            event["event_hash"] == step["source_timeline_event_hash"]
            and event["elapsed_seconds"] == step["elapsed_seconds"],
            "stamina reference",
            i,
        )
        require(step["states_before"] == states, "stamina continuity", i)
        states = step["states_after"]
        time_hash, state_hash = event["event_hash"], step["transition_hash"]
    require(
        states == stamina["final_states"]
        and state_hash == stamina["match_log_hash"]
        and time_hash == timeline["match_log_hash"],
        "log ends",
    )

    rallies = log["events"]
    markers = [event for event in events if event["event_type"] == "RALLY"]
    require(
        len(markers)
        == timeline["rally_event_count"]
        == len(rallies)
        == log["total_rallies"],
        "rally count",
    )
    previous = log["input_snapshot_hash"]
    for i, (rally, marker) in enumerate(zip(rallies, markers, strict=True), 1):
        require(
            rally["match_id"] == mid
            and i == rally["rally_index"] == marker["rally_index"],
            "rally order",
            i,
        )
        require(rally["previous_event_hash"] == previous, "rally chain", i)
        previous = rally["event_hash"]
        require(
            marker["rally_event_hash"] == previous
            and marker["set_number"] == rally["set_number"]
            and marker["elapsed_seconds"] == rally["elapsed_seconds"],
            "timeline rally reference",
            i,
        )
    require(previous == log["match_log_hash"], "rally log end")


def _check_score(record, players, games, points, index):
    a, b = players
    require(
        (record["player_a_id"], record["player_b_id"]) == players, "rally sides", index
    )
    observed = (
        record["sets_a"],
        record["sets_b"],
        record["points_a"],
        record["points_b"],
    )
    require(
        all(type(v) is int for v in observed)
        and observed == (games[a], games[b], points[a], points[b]),
        "rally score",
        index,
    )


def _award(event, points):
    # A v6 Yes Let replays the rally. It neither consumes nor awards a point.
    winner, mutations = event["winner_player_id"], event["score_mutations"]
    call = event["official_resolution"]
    if call == "YES_LET":
        require(winner is None and not mutations, "Yes Let point", event["rally_index"])
    else:
        require(
            winner in points
            and len(mutations) == 1
            and mutations[0]["player_id"] == winner
            and mutations[0]["mutation_type"] == "POINT_AWARDED",
            "point award",
            event["rally_index"],
        )
        points[winner] += 1
    decision = event["rules_resolution"]
    require(
        decision["final_call"] == call
        and decision["point_winner_player_id"] == winner
        and decision["replay_required"] is (call == "YES_LET"),
        "rally decision",
        event["rally_index"],
    )


def _check_game(played, number, points):
    require(number <= len(played), "missing played set", number)
    game = played[number - 1]
    winner, loser = sorted(points, key=points.get, reverse=True)
    require(
        game["set_number"] == number and not game["ended_by_retirement"],
        "played set boundary",
        number,
    )
    require(
        (game["winner_player_id"], game["loser_player_id"]) == (winner, loser),
        "set participants",
        number,
    )
    require(
        (game["winner_games"], game["loser_games"]) == (points[winner], points[loser]),
        "set and rally score",
        number,
    )
    return winner


def _tally(result, players):
    """Reconstruct v6 game ends at the *first* legal margin, including deuce."""
    target = result["best_of"] // 2 + 1
    games = dict.fromkeys(players, 0)
    points = dict.fromkeys(players, 0)
    number, within, scored = 1, 0, 0
    log = result["rally_log"]
    for i, event in enumerate(log["events"], 1):
        require(max(games.values()) < target, "rally after match", i)
        within += 1
        require(
            (event["set_number"], event["rally_in_set"]) == (number, within),
            "rally boundary",
            i,
        )
        seed = event["rally_seed"]
        require(
            isinstance(seed, str) and seed.isascii() and seed.isdigit(), "rally seed", i
        )
        _check_score(event["score_before"], players, games, points, i)
        _award(event, points)
        scored += len(event["score_mutations"])
        high, low = max(points.values()), min(points.values())
        complete = high >= result["games_to"] and high - low >= result["win_by"]
        if complete:
            games[_check_game(result["sets"], number, points)] += 1
        _check_score(event["score_after"], players, games, points, i)
        post = event["post_rally_state"]
        require(
            post["score"] == event["score_after"]
            and post["set_complete"] is complete
            and post["match_complete"] is (max(games.values()) == target),
            "rally boundary flags",
            i,
        )
        if complete:
            points = dict.fromkeys(players, 0)
            number, within = number + 1, 0
    require(
        within == 0 and number == len(result["sets"]) + 1, "unfinished or extra set"
    )
    require(
        scored == log["scoring_rallies"]
        and len(log["events"]) - scored == log["replay_rallies"],
        "replay count",
    )
    require(result["sets_won"] == games, "game tally")
    winner, loser = result["winner_player_id"], result["loser_player_id"]
    if result["termination_reason"] == "COMPLETED":
        require(
            result["retired_player_id"] is None
            and result["retired_at_set_start"] is None
            and games[winner] == target > games[loser],
            "match winner",
        )
    else:
        # MatchEngine tests retirement before a set, including before set one.
        require(
            result["termination_reason"] == "RETIREMENT"
            and result["retired_player_id"] == loser
            and result["retired_at_set_start"] == number
            and max(games.values()) < target,
            "retirement",
        )


def check_match(mid, match):
    try:
        _check_match(mid, match)
    except AssertionError as error:
        raise AssertionError(f"match {mid}: {error}") from error


def _check_match(mid, match):
    result = match["result"]
    players = (result["player_a_id"], result["player_b_id"])
    require(
        players[0] != players[1]
        and set(players) == {result["winner_player_id"], result["loser_player_id"]},
        "match participants",
    )
    require(mid == match["match_id"] == result["match_id"], "match identity")
    log, timeline, stamina = (
        result["rally_log"],
        result["timeline_log"],
        result["stamina_log"],
    )
    require(log and timeline and stamina, "missing logs")
    if log["schema_version"] != "match_rally_log.v6":
        raise NotImplementedError("Y score oracle supports match_rally_log.v6 only")
    _check_links(mid, log, timeline, stamina)
    require(
        result["best_of"] > 0
        and result["best_of"] % 2 == 1
        and min(result["games_to"], result["win_by"]) > 0,
        "match format",
    )
    _tally(result, players)


def check_round(operation, matches, entrants, semis):
    for mid, match in matches.items():
        check_match(mid, match)
    players = [
        m["result"][k] for m in matches.values() for k in ("player_a_id", "player_b_id")
    ]
    if operation == "semis":
        require(
            len(players) == len(set(players)) == 4 and set(players) == set(entrants),
            "draw field",
        )
        require(
            len({m["source_checkpoint_fingerprint"] for m in matches.values()}) == 1,
            "pre-slot snapshot",
        )
    else:
        require(len(players) == 2 and set(players) == set(semis), "advancement")


def check_ranking(rows, entrants, finalists, champion):
    actual = {row["player_id"]: row["points"] for row in rows}
    require(
        len(rows) == len(actual) and set(entrants) <= actual.keys(),
        "ranking identities",
    )
    require(
        [row["points"] for row in rows] == sorted(actual.values(), reverse=True),
        "ranking order",
    )
    for player, points in actual.items():
        expected = (
            100
            if player == champion
            else 60
            if player in finalists
            else 30
            if player in entrants
            else 0
        )
        require(points == expected, "Native Cup awards")
