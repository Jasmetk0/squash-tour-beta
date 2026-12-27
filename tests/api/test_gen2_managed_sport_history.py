"""Read-only real HTTP reopens one signed snapshot and pages without recomputing sport."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest

from beta_engine.api.gen2_managed_history import _roster
from beta_engine.experiment_gen2 import saved_reader
from tests.support.gen2_http import run_cli, save_request
from tests.support.gen2_managed import call, create, route, serve_managed

POS = "X-Gen2-Managed-Snapshot"
EDITION = "synthetic-neutral-w52"


def test_saved_search_keeps_distinct_ids_and_unnamed_players():
    probe = SimpleNamespace(cp=SimpleNamespace(players=[SimpleNamespace(player_id="id-040")]))
    names = {f"id-{n:03}": "Other" for n in range(39)}
    names.update({"id-032": "Šimon Černý", "id-035": "Šimon Černý"})
    assert _roster(probe, names, " simon   cerny ") == ["id-032", "id-035"]
    assert _roster(probe, names, "ID-040") == ["id-040"]
    assert _roster(probe, names, ".*") == []


@pytest.mark.smoke
def test_saved_search_reaches_the_last_fax_roster_page_without_writes(tmp_path, monkeypatch):
    from tests.api.test_gen2_managed_viewer_entries import _saved_bytes

    monkeypatch.setenv(saved_reader.FLAG, "1")
    root = tmp_path / "fax-roster"
    with serve_managed(root) as (client, _, __):
        run = create(client, "FAX roster", "fax-reference-v03-season-v1", "fax-roster-search")
        tour = route(run, "calendar-tour")
        head = call(client, "GET", tour + "/opening-status", 200).json()["saved_head_revision_id"]
        url = f"{tour}/saved-revisions/{head}/sport-history?kind=players"
        before = _saved_bytes(root)
        tail = call(client, "GET", url + "&offset=1020", 200).json()
        assert tail["total_rows"] == 1040 and len(tail["rows"]) == 20
        player = tail["rows"][-1]
        query = urlencode({"q": player["player_id"]})
        times = []
        for _ in range(3):
            start = perf_counter()
            result = call(client, "GET", url + "&" + query, 200).json()
            times.append(round((perf_counter() - start) * 1000, 1))
            assert result["rows"] == [player] and result["root"] == tail["root"]
        assert _saved_bytes(root) == before
        print(f"FAX W1 Saved search, 1040 players, kept reader, three HTTP GETs (ms) = {times}")


def _check_player_reads(read, saved, early, old_match, leader, matches, breakdown, individual):
    pid = leader["player_id"]
    roster = read(saved, "/sport-history?kind=players")
    last = roster["rows"][-1]
    query = last["player_id"].upper()
    result = read(saved, "/sport-history?kind=players&limit=1&" + urlencode({"q": query}))
    assert result["rows"] == [last] and result["q"] == query and result["root"] == roster["root"]
    assert result["total_rows"] == 1 and result["next_offset"] is None
    missing = read(saved, "/sport-history?kind=players&q=nonexistent-player")
    assert missing["rows"] == [] and missing["total_rows"] == 0
    for invalid in ("players&q=", "players&q=%20", "players&q=a&q=b", "players&q=" + "a" * 129,
                    "seasons&q=a", "player-publications", "player-matches&player_id=a",
                    "player-publications&player_id=a&edition_id=aaa", "player-matches&edition_id=aaa"):
        read(saved, "/sport-history?kind=" + invalid, 422)
    history = "/sport-history?" + urlencode({"kind": "player-publications", "player_id": pid})
    profile = read(saved, history + "&limit=2")
    assert profile["next_offset"] == 2 and profile["total_rows"] == 5
    assert profile["rows"][0] == {**individual["rows"][0], "ordinal": 4,
                                  "fingerprint": breakdown["ranking_fingerprint"]}
    previous = profile["rows"][1]
    assert previous["ordinal"] == 3 and previous["points"] == 0
    assert previous["fingerprint"] == read(saved, "/ranking?ordinal=3")["ranking_fingerprint"]
    assert [r["week"] for r in read(saved, history + "&offset=2")["rows"]] == [3, 2, 1]
    assert [r["week"] for r in read(early, history)["rows"]] == [1]
    selected = "/sport-history?" + urlencode({"kind": "player-matches", "player_id": pid, "edition_id": EDITION})
    expected = [m for m in matches if pid in (m["player_a_id"], m["player_b_id"])]
    assert 0 < len(expected) < len(matches)
    played = read(saved, selected)
    assert played["rows"] == expected and played["total_rows"] == len(expected)
    assert read(saved, selected + "&limit=1")["rows"] == expected[:1]
    read(saved, selected + "&offset=" + str(len(expected)), 409)
    read(old_match, selected, 409)  # Saved slot, still no confirmed tournament.
    read(early, selected, 409)
    read(saved, "/sport-history?kind=player-publications&player_id=foreign-player", 409)
    read(saved, f"/sport-history?kind=player-matches&edition_id={EDITION}&player_id=foreign-player", 409)
    return history, selected, played


def _change(client, url, key, action, *, data=None, edition_id=None, save=True):
    before = call(client, "GET", url, 200)
    old = before.json()
    command = {"command_id": key, "action": action, "seed": 231, "operator_label": "Admin",
               "audit_reason": "Verify Saved history stays independent of the draft",
               "expected_saved_head": old["saved_head_revision_id"],
               "expected_checkpoint_fingerprint": old["checkpoint_fingerprint"],
               "expected_tour_fingerprint": old["tour_fingerprint"], "edition_id": edition_id, "data": data or {}}
    proof = call(client, "POST", url + "/preview", 200, data=command, snapshot=before.headers[POS]).json()
    execution = call(client, "POST", url + "/execute", 201, snapshot=before.headers[POS], data={
        "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    current = call(client, "GET", url, 200)
    assert execution.headers[POS] == current.headers[POS]
    if save:
        call(client, "POST", url + "/save", 201, data=save_request(current.json()), snapshot=current.headers[POS])
        current = call(client, "GET", url, 200)
    return current.json()


@pytest.mark.parametrize("kept_reader", [False, True], ids=["reopened", "kept-reader"])
def test_managed_sport_history_pages_are_revision_bound_even_during_draft(tmp_path, monkeypatch, kept_reader):
    monkeypatch.setenv(saved_reader.FLAG, str(int(kept_reader)))
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, __):
        run = create(client, "Historie kariéry", "synthetic-w52-w4-v1", "create-tour-history")
        url = route(run, "calendar-tour")
        initial = call(client, "GET", url, 200).json()
        early = f"{url}/saved-revisions/{initial['saved_head_revision_id']}"
        week_two = _change(client, url, "w2", "transition")
        entrants = [r["player_id"] for r in week_two["state"]["rankings"][-1]["rows"][:10]]
        _change(client, url, "adopt", "create-edition", data={
            "schema_version": "native_qmain_adoption.v2", "edition_id": EDITION, "player_ids": entrants,
        })
        _change(client, url, "w3", "transition")
        _change(client, url, "w4", "transition")
        first_slot = _change(client, url, "slot-1", "next-slot")
        first_slot_id = first_slot["saved_head_revision_id"]
        for slot in range(2, 5):
            _change(client, url, f"slot-{slot}", "next-slot")
        _change(client, url, "confirm", "confirm-result", edition_id=EDITION)
        state = _change(client, url, "w5", "transition")
        final_id = state["saved_head_revision_id"]
        saved = f"{url}/saved-revisions/{final_id}"

        def read(path, query, status=200):
            return call(client, "GET", f"{path}{query}", status).json()

        early_rank = read(early, "/ranking?limit=3")
        later_first = read(saved, "/ranking?limit=3")
        assert early_rank["ranking_week"]["week"] == 1 and later_first["ranking_week"]["week"] == 5
        assert later_first["next_offset"] == 3 and later_first["total_rows"] == 16
        all_rows = []
        for offset in range(0, 16, 3):
            page = read(saved, f"/ranking?limit=3&offset={offset}")
            all_rows.extend(page["rows"])
            assert page["offset"] == offset and page["root"] == later_first["root"]
            assert page["ranking_fingerprint"] == later_first["ranking_fingerprint"]
        assert [r["rank"] for r in all_rows] == list(range(1, 17))
        assert len({r["player_id"] for r in all_rows}) == 16
        read(saved, "/ranking?offset=16", 409)
        read(saved, "/ranking?limit=31", 422)
        read(saved, "/ranking?limit=1&limit=2", 422)
        read(saved, "/ranking?ordinal=6", 409)
        assert read(saved, "/ranking?limit=3&ordinal=0")["rows"] == early_rank["rows"]

        assert read(early, "/sport-history?kind=editions")["rows"] == []
        assert read(early, f"/sport-history?kind=results&edition_id={EDITION}", 409)
        assert read(saved, "/sport-history?kind=editions")["rows"] == [{
            "edition_id": EDITION, "name": f"Generated {EDITION}", "confirmed": True, "season_index": 0, "week": 4,
        }]
        matches = read(saved, f"/sport-history?kind=matches&edition_id={EDITION}")["rows"]
        assert len(matches) == 9
        assert Counter(m["match_id"] for m in matches) == Counter(
            m["match_id"] for m in state["edition_evidence"][EDITION]["matches"]
        )
        by_match = {m["match_id"]: m for m in matches}
        first_id = next(m["match_id"] for m in matches if m["slot"] == 1)
        later_id = max((m for m in matches if m["slot"] > 1), key=lambda m: m["rally_count"])["match_id"]
        match_route = "/match-details?"
        def params(*ids):
            return match_route + urlencode([("match_id", mid) for mid in ids])
        batch = read(saved, params(later_id, first_id))
        assert batch["root"] == later_first["root"] and batch["revision_id"] == final_id
        assert [m["match_id"] for m in batch["matches"]] == [later_id, first_id]
        for detail in batch["matches"]:
            summary = by_match[detail["match_id"]]
            assert detail["winner_player_id"] == summary["winner_player_id"]
            assert detail["rally_count"] == summary["rally_count"]
            assert detail["rallies"] and all(len(r["event_hash"]) == 64 for r in detail["rallies"])
            assert detail == read(saved, params(detail["match_id"]))["matches"][0]
            assert [g["number"] for g in detail["games"]] == list(range(1, len(detail["games"]) + 1))
            assert sum(g["points_a"] > g["points_b"] for g in detail["games"]) == detail["sets_a"]
            assert sum(g["points_a"] < g["points_b"] for g in detail["games"]) == detail["sets_b"]
        offset = batch["matches"][0]["next_rally_offset"]
        assert offset == 50
        page = read(saved, params(later_id) + f"&rally_offset={offset}")["matches"][0]
        assert page["rallies"][0]["index"] == 51 and page["rally_count"] == batch["matches"][0]["rally_count"]
        read(saved, params(later_id) + f"&rally_offset={page['rally_count']}", 409)
        assert read(saved, params(first_id, first_id), 422) == {"detail": "Invalid Saved history page"}
        read(saved, params(*(f"test-{n}" for n in range(9))), 422)
        read(saved, params(first_id, later_id) + "&rally_offset=50", 422)
        old_match = f"{url}/saved-revisions/{first_slot_id}"
        first_details = read(old_match, params(first_id))["matches"]
        assert first_details == batch["matches"][1:]
        read(old_match, params(first_id, later_id), 409)
        read(early, params(first_id), 409)
        results = read(saved, f"/sport-history?kind=results&edition_id={EDITION}")["rows"]
        expected = state["edition_evidence"][EDITION]["results"]
        assert [{k: v for k, v in row.items() if k != "display_name"} for row in results] == expected
        assert sum(r["stage"] == "champion" for r in results) == 1
        assert read(saved, "/sport-history?kind=seasons")["rows"] == []
        players = read(saved, "/sport-history?kind=players&limit=4&offset=8")
        assert len(players["rows"]) == 4 and players["next_offset"] == 12
        publication = read(saved, "/sport-history?kind=publications&limit=2")["rows"]
        assert [r["week"] for r in publication] == [1, 2]
        assert publication[0]["fingerprint"] == early_rank["ranking_fingerprint"]
        leader = later_first["rows"][0]
        contributions_query = "/ranking?" + urlencode({"player_id": leader["player_id"]})
        breakdown = read(saved, contributions_query + "&limit=1")
        assert breakdown["schema_version"] == "gen2_managed_saved_ranking_contributions.v1"
        assert breakdown["player_id"] == leader["player_id"]
        assert breakdown["ranking_fingerprint"] == later_first["ranking_fingerprint"]
        assert breakdown["ranking_week"] == later_first["ranking_week"]
        assert (breakdown["rank"], breakdown["points"]) == (leader["rank"], leader["points"])
        assert breakdown["total_rows"] == 1 and breakdown["next_offset"] is None
        match_result = next(r for r in results if r["player_id"] == leader["player_id"])
        assert breakdown["rows"] == [{
            "edition_id": EDITION, "completed_week": {"season_index": 0, "week": 4},
            "qualification_points": match_result["qualification_points"], "main_points": match_result["main_points"],
        }]
        assert breakdown["points"] == sum(breakdown["rows"][0][key] for key in ("qualification_points", "main_points"))
        earlier_breakdown = read(saved, contributions_query + "&ordinal=3")
        assert earlier_breakdown == read(old_match, contributions_query) | {"revision_id": final_id, "root": breakdown["root"]}
        read(early, contributions_query, 409)
        assert earlier_breakdown["points"] == 0 and not earlier_breakdown["rows"]
        read(saved, contributions_query + "&offset=1", 409)
        read(saved, contributions_query + "&player_id=duplicate", 422)
        read(saved, "/ranking?player_id=", 422)
        read(saved, "/ranking?player_id=foreign-player", 409)
        individual = read(saved, f"/sport-history?kind=player-rankings&limit=2&player_id={leader['player_id']}")
        assert individual["next_offset"] == 2 and individual["total_rows"] == 5
        assert individual["rows"][0] == {"season_index": 0, "week": 5, "rank": leader["rank"], "points": leader["points"]}
        assert individual["rows"][1]["week"] == 4 and individual["rows"][1]["points"] == 0
        read(saved, "/sport-history?kind=player-rankings&player_id=foreign-player", 409)

        player_history, player_matches, played = _check_player_reads(
            read, saved, early, old_match, leader, matches, breakdown, individual,
        )
        snapshot = call(client, "GET", url, 200).headers[POS]
        proof = call(client, "POST", url + "/fork/preview", 200, snapshot=snapshot, data={
            "command_id": "match-history-fork", "display_name": "Historický fork", "target_revision_id": first_slot_id,
        }).json()
        fork = call(client, "POST", url + "/fork/execute", 201, snapshot=snapshot, data={
            "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
            "explicit_confirmation": True,
        }).json()
        fork_url = route(fork, "calendar-tour")
        fork_history = f"{fork_url}/saved-revisions/"
        assert read(fork_history + first_slot_id, params(first_id))["matches"] == first_details
        read(fork_history + final_id, params(later_id), 409)
        read(fork_history + final_id, contributions_query, 409)
        read(fork_history + final_id, player_history, 409)
        read(fork_history + final_id, player_matches, 409)
        assert read(fork_history + first_slot_id, player_history)["rows"][0]["week"] == 4
        assert not read(fork_history + first_slot_id, contributions_query)["rows"]
        fork_snapshot = call(client, "GET", fork_url, 200).headers[POS]
        restore_at = fork_history + initial["saved_head_revision_id"]
        restore = read(restore_at, "/restore-preflight")["review"]
        restored = call(client, "POST", restore_at + "/restore", 201, snapshot=fork_snapshot, data={
            **restore, "explicit_confirmation": True,
        }).json()["saved_revision"]["revision_id"]
        read(fork_history + restored, params(first_id), 409)
        assert read(fork_history + first_slot_id, params(first_id))["matches"] == first_details
        read(fork_history + restored, contributions_query, 409)
        read(fork_history + restored, player_matches, 409)
        assert read(fork_history + restored, player_history)["rows"] == read(early, player_history)["rows"]
        assert read(saved, contributions_query) == breakdown

        stranger = create(client, "Izolovaná kariéra", "synthetic-w52-w4-v1", "another-tour")
        foreign_revision = f"{route(stranger, 'calendar-tour')}/saved-revisions/{final_id}"
        read(foreign_revision, "/ranking", 409)
        read(foreign_revision, contributions_query, 409)
        read(foreign_revision, player_matches, 409)
        read(foreign_revision, player_history, 409)
        assert _change(client, url, "dirty-w6", "transition", save=False)["state"]["week"]["week"] == 6
        assert read(saved, "/ranking?limit=3") == later_first
        assert read(saved, player_matches) == played
        assert read(saved, player_history)["total_rows"] == 5

    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", saved + "/ranking?limit=3", 200).json() == later_first
        assert read(saved, params(later_id, first_id)) == batch
        assert read(saved, player_matches) == played
        assert read(saved, player_history)["rows"][0]["fingerprint"] == breakdown["ranking_fingerprint"]
        assert read(saved, contributions_query) == breakdown
        with ThreadPoolExecutor(max_workers=2) as pool:
            parent_read = pool.submit(read, saved, params(later_id, first_id))
            fork_read = pool.submit(read, fork_history + first_slot_id, params(first_id))
            assert parent_read.result() == batch
            assert fork_read.result()["matches"] == first_details
        assert call(client, "GET", saved + f"/sport-history?kind=matches&edition_id={EDITION}", 200).json()["rows"] == matches
        view = call(client, "GET", url, 200)
        assert view.json()["saved"] is False
        assert view.json()["state"]["week"]["week"] == 6
    own = [db for db in root.rglob("career.sqlite") if db.parent.name == run["run_id"]]
    if not own:
        # Directory keys are backend-owned; use the established native audit
        # on the only SQLite containing this Run's identity.
        import sqlite3
        from contextlib import closing
        for db in root.rglob("career.sqlite"):
            with closing(sqlite3.connect(db)) as conn:
                if conn.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (run["branch_id"],)).fetchone():
                    own.append(db)
    (database,) = own
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == final_id
