"""Opt-in real managed W61 boundary witness; not an original FAX data package."""

from contextlib import closing
import sqlite3

from beta_engine.experiment_gen2.managed_profiles import FAX_CLOCK
from tests.api.test_gen2_managed_profiles import SNAPSHOT, _operate, _save
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed
from tests.support.gen2_native_qmain import published_professionals


def _position(saved):
    week = saved["state"]["week"]
    return week["season_index"], week["week"]


def _play_slot(client, url, slot, count):
    played = _operate(client, url, f"fax-clock-slot-{slot}", "next-slot")
    assert played["slot"] == slot and len(set(played["match_ids"])) == count
    return played["match_ids"]


def test_managed_fax_clock_native_creation_season_rollover_restore(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, __):
        listed = call(client, "GET", "/admin/gen2/capabilities", 200).json()
        assert FAX_CLOCK not in {p["id"] for p in listed["profiles"]}
        cap = call(client, "GET", "/admin/gen2/profiles/" + FAX_CLOCK, 200).json()
        assert cap["entry_count"] == 7 and cap["adoption_schema"] == "native_qmain_adoption.v2"
        created = create(client, "Synthetic native W61 boundary", FAX_CLOCK, "create-w61")
        url = route(created, "calendar-tour")
        saved = call(client, "GET", url, 200).json()
        assert _position(saved) == (0, 1)
        for week in range(2, 60):
            _operate(client, url, f"season-one-open-{week}", "transition")
            saved = _save(client, url)
            assert _position(saved) == (0, week)
        entrants = published_professionals(saved)[:cap["entry_count"]]
        assert len(entrants) == 7
        edition = cap["edition_id"]
        _operate(client, url, "fax-clock-draw", "create-edition", data={
            "schema_version": cap["adoption_schema"], "edition_id": edition,
            "player_ids": entrants,
        })
        _save(client, url)
        for week in (60, 61):
            _operate(client, url, f"season-one-open-{week}", "transition")
            assert _position(_save(client, url)) == (0, week)
        q1 = _play_slot(client, url, 1, 2)
        q2 = _play_slot(client, url, 2, 1)
        qualified = _save(client, url)
        q_revision = qualified["saved_head_revision_id"]

    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", url, 200).json() == {**qualified, "draft_version": 0}
        main1 = _play_slot(client, url, 3, 2)
        main2 = _play_slot(client, url, 4, 1)
        _save(client, url)
        _operate(client, url, "fax-clock-confirm", "confirm-result", edition_id=edition)
        _save(client, url)
        _operate(client, url, "open-season-two", "season-transition")
        published = _save(client, url)
        assert _position(published) == (1, 1)
        events = published["edition_evidence"][edition]
        by_id = {row["match_id"]: row for row in events["matches"]}
        assert set(by_id) == set(q1 + q2 + main1 + main2)
        assert all(m["rally_count"] > 0 for m in by_id.values())
        winner = by_id[q2[0]]["winner_player_id"]
        assert any(winner in {by_id[mid]["player_a_id"], by_id[mid]["player_b_id"]} for mid in main1)
        published_id = published["saved_head_revision_id"]
        rank_url = url + "/saved-revisions/" + published_id + "/ranking"
        ranking = call(client, "GET", rank_url, 200).json()
        assert ranking["ranking_week"] == published["state"]["rankings"][-1]["week"]
        assert all(any(row["player_id"] == pid and row["points"] > 0 for row in ranking["rows"])
                   for pid in entrants)

    with serve_managed(root) as (client, _, __):
        cold = call(client, "GET", url, 200)
        assert cold.json() == {**published, "draft_version": 0}
        target = url + "/saved-revisions/" + q_revision
        proof = call(client, "GET", target + "/restore-preflight", 200).json()["review"]
        call(client, "POST", target + "/restore", 201, snapshot=cold.headers[SNAPSHOT], data={
            **proof, "explicit_confirmation": True,
        })
        restored = call(client, "GET", url, 200).json()
        assert _position(restored) == (0, 61)
        assert restored["next_slot"]["number"] == 3
        assert restored["edition_evidence"] == qualified["edition_evidence"]
        assert call(client, "GET", rank_url, 200).json() == ranking
        _play_slot(client, url, 3, 2)
        continued = _save(client, url)
        assert continued["next_slot"]["number"] == 4

    (database,) = root.rglob("career.sqlite")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert tables and all(t.startswith(("l5_", "sqlite_")) for t in tables)
    audit = run_cli("audit", database, "--run", created["run_id"], "--branch", created["branch_id"])
    assert audit["anchor"] == "not-used"
    assert audit["head"] == continued["saved_head_revision_id"]
    assert audit["steps"] == 68
