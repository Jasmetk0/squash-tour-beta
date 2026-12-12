"""Run in two independent processes, on a fresh artifact copy."""
import json
import sqlite3
import sys
from pathlib import Path

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_fax_native_opening import _restart, _http, _tour, _save, _execute
from tests.api.test_fax_native_eleven_notice import _joint
from tests.api.test_calendar_tour_flow import command
from tests.api.test_fax_opening_competition import _verify_points
from tests.api.test_fax_native_opening import EVENTS as OPENING_PAIR
from tests.api.test_fax_native_following import EVENTS as FOUR
def _verify_v5(server, scope, view, tables):
    from collections import Counter

    from beta_engine.infrastructure.db.player_health_state import load_saved_health
    from beta_engine.infrastructure.db.player_lifecycle_state import (
        load_saved_lifecycle,
    )

    state = view["state"]
    repo = server.app.state.runtime.repository
    rev = repo.get_branch_saved_revision(revision_id=view["saved_head_revision_id"])
    content = rev.payload["content"]
    assert content["calendar_tour_authority"]["state"] == state
    checkpoint = content["calendar_player_sporting_checkpoint"]["state"]
    assert "calendar_standalone_match" not in content
    slots = checkpoint["events"][:-1]
    assert [s["number"] for s in slots] == list(range(1, 9))
    matches = {}
    played = Counter()
    for slot in slots:
        for m in slot["accepted"]:
            mid = m["match_id"]
            result = m["result"]
            assert mid not in matches and mid == result["match_id"]
            assert result["rally_log"]["events"] and result["sets"]
            matches[mid] = result
            played.update((result["player_a_id"], result["player_b_id"]))
    assert len(matches) == 86
    week = checkpoint["events"][-1]
    advance = week["advance"]
    assert Counter(dict(advance["played_counts"])) == played
    prior, life = load_saved_lifecycle(rev.payload, **scope)
    initial, health = load_saved_health(rev.payload, **scope)
    (transition,) = state["transitions"]
    assert advance["source_lifecycle_fingerprint"] == prior.fingerprint
    assert (
        checkpoint["competition_root"]["source_health_fingerprint"]
        == initial.fingerprint
    )
    assert (
        week["lifecycle_fingerprint"]
        == state["lifecycle_fingerprint"]
        == life.fingerprint
    )
    assert (
        week["health_fingerprint"]
        == transition["health_fingerprint"]
        == health.fingerprint
    )
    assert life.week == health.week and life.week.week == 2
    players = {p["player_id"]: p for p in advance["target_players"]}
    assert len(view["players"]) == len(players) == len(life.players) == 1000
    for p in view["players"]:
        sport = players[p["player_id"]]
        assert (p["form"], p["sharpness"], p["fatigue"]) == (
            sport["current_form"],
            sport["match_sharpness"],
            sport["long_term_fatigue"],
        )
    editions = []
    one, two = state["rankings"]
    counted = {
        row["player_id"]: row["counted_results"][0]
        for row in two["rows"]
        if row["counted_results"]
    }
    assert view["contributions"] == {
        pid: [dict(row, status="counted")] for pid, row in counted.items()
    }
    for eid in OPENING_PAIR:
        (event,) = [
            r["result"]["completed_editions"][eid]
            for r in state["receipts"]
            if eid in r["result"].get("completed_editions", {})
        ]
        evidence = view["edition_evidence"][eid]
        for m in evidence["matches"]:
            actual = matches[m["match_id"]]
            assert m["rally_count"] == len(actual["rally_log"]["events"])
            assert all(
                m[key] == actual[key]
                for key in ("player_a_id", "player_b_id", "winner_player_id")
            )
        for row in evidence["results"]:
            assert counted[row["player_id"]] == {
                k: v for k, v in row.items() if k != "stage"
            }
        assert set(event["match_ids"]) == {m["match_id"] for m in evidence["matches"]}
        awards = event["prepared_awards"]
        editions.append(
            {
                "event_id": eid,
                "stages": awards,
                "awards": len(awards),
                "matches": len(event["match_ids"]),
                "winner": event["winner_player_id"],
                "result_fingerprint": event["fingerprint"],
            }
        )
    _verify_points(
        {
            "week_one": one,
            "official": two,
            "opening_finals_race": state["opening_finals_race"],
            "editions": editions,
        },
        tables,
        matches,
    )
    print("Saved W2", rev.revision_id, transition["ranking_fingerprint"], flush=True)
    for ordinal, ranking in enumerate((one, two)):
        public = _http(
            server.base_url
            + f"/viewer/runs/{scope['run_id']}/calendar-tour?week_ordinal={ordinal}"
        )
        assert (
            public["official_ranking"] == ranking
            and len(public["public_events"]) == ordinal + 1 and public["public_events"][0]["announced_edition_ids"] == ["FAX-ACCEPT-WT-012"]
        )
        assert [e["edition_id"] for e in public["editions"] if e["completed"]] == OPENING_PAIR
from tests.api.test_fax_native_following import EVENTS, _play_week

directory = Path(sys.argv[1])
candidates = tuple(directory.rglob("pair.db"))
print("Input candidates", candidates)
db, = (p for p in candidates if p.parent.name.endswith("0"))
root = db.parent
with sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True) as conn:
    run, branch, head = conn.execute(
        "SELECT run_id,branch_id,revision_id FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1"
    ).fetchone()
scope = {"run_id": run, "branch_id": branch}
capture = directory / "w1-to-w2.json"
print("Physical input", scope, head)
config = json.loads((root / "fax-test-points-v1.json").read_text())
tables = {r["category"]: r["ranking_points_table"] for r in config["seasons"]["2000/2001"]}
with _restart(root) as server:
    if sys.argv[2] == "open":
        new_head, fp = _joint(server, scope, head, execute=True)
        print("Saved joint W1", new_head, fp)
        sys.exit(0)
    url = _tour(server, scope)
    view = _http(url)
    assert view["saved_head_revision_id"] == head
    state = view["state"]
    receipt = state["receipts"][0]
    entry = receipt["result"]["entry"]
    assert entry["main_count"] > 0 and entry["qualification_count"] > 0
    fp = canonical_hash(receipt)
    print("Original receipt", fp, entry["main_count"], entry["qualification_count"])
    if sys.argv[2] == "play":
        assert state["week"]["week"] == 1
        ids = tuple(a["edition"]["edition_id"] for a in state["editions"])
        assert ids in ((), EVENTS[:1])
        print("Adopted", ids, "Pending", view["transition_blockers"])
        new_head = _play_week(url, view, 1, EVENTS[:2], expected=EVENTS[len(ids):3])
        capture.write_text(json.dumps({"start": head, "head": new_head, "receipt": fp}))
        print("Saved after W1", new_head)
    else:
        expected = json.loads(capture.read_text())
        assert head == expected["head"] and fp == expected["receipt"]
        assert state["week"]["week"] == 2
        _verify_v5(server, scope, view, tables)
        assert "opening_entry_required:W2" in view["transition_blockers"]
        path = url.removesuffix("/calendar-tour") + "/packages/fax-opening/"
        _http(path + "adoptions?expected_revision_id=" + head, expected=409)
        print("Verified 8 slots, 86 real matches, original live receipt, 1000 players, ranking + lifecycle + health + viewer", view["tour_fingerprint"], view["transition_blockers"])
