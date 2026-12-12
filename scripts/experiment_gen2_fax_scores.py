"""Match evidence from the original knockout and the L5 slot ledger, in play order."""

import json
from collections import Counter

from beta_engine.domain.run_packages import canonical_hash


def score(match, week, slot):
    """Sets and their points always follow A/B order even if B won."""
    result = match["result"]
    mid = result["match_id"]
    assert match.get("match_id", mid) == mid and type(match["seed"]) is int
    a, b = result["player_a_id"], result["player_b_id"]
    assert {a, b} == {result["winner_player_id"], result["loser_player_id"]}
    lines = []
    for game in result["sets"]:
        assert {game["winner_player_id"], game["loser_player_id"]} == {a, b}
        points = [game["winner_games"], game["loser_games"]]
        lines.append(points if game["winner_player_id"] == a else points[::-1])
    won = result["sets_won"]
    assert len(lines) == won[a] + won[b]
    assert result["rally_log"]["events"]
    return {
        "week": week,
        "slot": slot,
        "edition": mid.split(":")[0] if "match_id" in match else None,
        "match_id": mid,
        "seed": match["seed"],
        "a": a,
        "b": b,
        "winner": result["winner_player_id"],
        "score_ab": [won[a], won[b]],
        "sets_ab": lines,
        "termination": result["termination_reason"],
        "rallies": len(result["rally_log"]["events"]),
        "record": canonical_hash(match),
    }


def current(rt):
    return [
        score(m.model_dump(mode="json"), 20, e.number)
        for e in rt.cp.events
        for m in getattr(e, "accepted", ())
    ]


def archive(rt):
    """Read the actual closed records after publication, including the inherited matches."""
    opening = rt.payload["content"]["calendar_standalone_match"]["state"]
    rows = [score(m, opening["week"]["week"], m["slot"]) for m in opening["matches"]]
    for digest in rt.closed["cp.events"].element_digests(rt.sink):
        event = rt.store.get_json(digest)
        for match in event.get("accepted", ()):
            assert match["week"] == event["week"]
            rows.append(score(match, event["week"]["week"], event["number"]))
    assert not any(getattr(e, "accepted", ()) for e in rt.cp.events)
    assert len({m["match_id"] for m in rows}) == len(rows)
    assert Counter(m["week"] for m in rows) == {1: 3, 4: 6, 6: 112, 7: 6, 8: 14, 13: 86, 20: 86}
    return rows


def write_matches(path, rows):
    with path.open("x") as out:
        for record in rows:
            print(json.dumps(record, sort_keys=True, separators=(",", ":")), file=out)
    return {
        "count": len(rows),
        "fingerprint": canonical_hash(rows),
        "rallies": sum(m["rallies"] for m in rows),
    }
