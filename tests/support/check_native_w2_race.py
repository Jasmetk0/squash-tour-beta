"""Exercise the diagnostic combination without writing any standings or authority into the Run."""

from collections import Counter
import json


def _url(url, head, week):
    return url.removesuffix("/calendar-tour") + f"/finals-race/0/fax-standings?expected_revision_id={head}&week={week}"


def before_publication(tmp_path, view, url, http, digest):
    before = digest(tmp_path)
    head = view["saved_head_revision_id"]
    assert view["saved"] and len(view["state"]["rankings"]) == 1
    assert all(a["result_confirmed"] for a in view["state"]["editions"])
    early = http(_url(url, head, 2), expected=409)
    assert "future" in str(early), early
    one = http(_url(url, head, 1))
    assert one["saved_revision_id"] == head and one["eligible_result_count"] == 0
    assert all(r["race_points"] == 0 and not r["counted_results"] for r in one["rows"])
    assert digest(tmp_path) == before
    (tmp_path / "opening-race.json").write_text(json.dumps(one))
    print("SAVED_W1_RACE", len(one["rows"]), "points", 0, "ahead", early, flush=True)


def during_working_transition(tmp_path, view, url, http, digest):
    one = json.loads((tmp_path / "opening-race.json").read_text())
    head = view["saved_head_revision_id"]
    assert head == one["saved_revision_id"]
    assert len(view["state"]["rankings"]) == 2
    before = digest(tmp_path)
    assert http(_url(url, head, 1)) == one
    early = http(_url(url, head, 2), expected=409)
    assert "future" in str(early), early
    assert digest(tmp_path) == before
    print("SAVED_W1_DURING_WORKING_W2", head, "future", early, flush=True)


def after_publication(tmp_path, view, url, http, digest):
    before = digest(tmp_path)
    head = view["saved_head_revision_id"]
    one = json.loads((tmp_path / "opening-race.json").read_text())
    stale = http(_url(url, one["saved_revision_id"], 2), expected=409)
    assert "head changed" in str(stale), stale
    historical = http(_url(url, head, 1))
    assert historical == dict(one, saved_revision_id=head)
    two = http(_url(url, head, 2))
    assert two["as_of_week"] == {"season_index": 0, "week": 2}
    assert two["planned_cutoff_week"] == 60 and two["best_n"] == 15
    state = view["state"]
    assert two["official_fingerprint"] == state["transitions"][0]["ranking_fingerprint"]
    assert two["saved_revision_id"] == head and two["eligible_result_count"] == 88
    assert "tie_break_token" not in json.dumps(two)
    expected = {}
    qualifiers = 0
    groups = Counter()
    for r in state["receipts"]:
        for eid, played in r["result"].get("completed_editions", {}).items():
            for award in played["prepared_awards"]:
                pid = award["player_id"]
                assert pid not in expected
                expected[pid] = (eid, award["ranking_points_awarded"], award["award_fingerprint"])
                groups[eid] += award["ranking_points_awarded"]
                qualifiers += int(bool(award.get("qualification_points_awarded")))
    assert len(expected) == 88 and qualifiers == 8
    rows = {r["player_id"]: r for r in two["rows"]}
    assert len(rows) == len(two["rows"])
    assert [(r["rank"], r["race_points"]) for r in two["rows"]] == list(
        enumerate(sorted([r["race_points"] for r in rows.values()], reverse=True), start=1)
    )
    for pid, row in rows.items():
        if pid not in expected:
            assert not row["counted_results"] and row["race_points"] == 0
            continue
        result, = row["counted_results"]
        assert (result["edition_id"], result["race_points"], result["source_award_fingerprint"]) == expected[pid]
        assert result["event_id"] == result["edition_id"]
        assert row["race_points"] == result["race_points"]
    assert set(expected) <= rows.keys()
    assert {r["player_id"]: r["points"] for r in state["rankings"][-1]["rows"]} == {
        pid: row["race_points"] for pid, row in rows.items()
    }
    assert http(_url(url, head, 2)) == two
    frozen = http(url.removesuffix("/calendar-tour") + "/finals-race/0")
    assert frozen["configuration"] is None and frozen["snapshot"] is None
    assert digest(tmp_path) == before
    print("SAVED_W2_RACE", "players", len(rows), "awards", len(expected), "q", qualifiers,
          "points", dict(groups), sum(groups.values()), "hash", two["race_fingerprint"],
          "unchanged SQLite and W1", head, flush=True)
