"""Read-only real HTTP reopens one signed snapshot and pages without recomputing sport."""

import json
import sqlite3
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from time import perf_counter
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest

from beta_engine.api.gen2_managed_history import _roster
from beta_engine.api.gen2_saved_player_results import _entry, _entrants, player_result
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2 import saved_reader
from beta_engine.experiment_gen2.ledger import G2IntegrityError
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


def _check_ranking_milestones(read, saved, early, player_id, history):
    query = "/sport-history?" + urlencode({"kind": "player-ranking-milestones", "player_id": player_id})
    publications = read(saved, history)["rows"]
    expected, best = [], None
    for row in reversed(publications):
        rank = row["rank"]
        if rank is not None and (best is None or rank < best):
            expected.append({**row, "player_id": player_id,
                             "event": "first_recorded_rank" if best is None else "new_recorded_best",
                             "first_top_rank": rank <= 100 and (best is None or best > 100)})
            best = rank
    page = read(saved, query)
    assert page["rows"] == expected[::-1]
    assert page["ranking_coverage"] == {
        "as_of": {"ordinal": 4, "season_index": 0, "week": 5},
        "first_publication": {"ordinal": 0, "season_index": 0, "week": 1},
        "last_publication": {"ordinal": 4, "season_index": 0, "week": 5},
        "publication_count": 5, "top_rank_threshold": 100,
    }
    assert read(early, query)["rows"] == [r for r in expected if r["ordinal"] == 0]
    assert read(saved, query + "&limit=1")["rows"] == expected[::-1][:1]
    if len(expected) > 1:
        assert read(saved, query + "&offset=1")["rows"] == expected[::-1][1:]
    read(saved, query + "&edition_id=" + EDITION, 422)
    read(saved, "/sport-history?kind=player-ranking-milestones&player_id=foreign-player", 409)
    read(saved, "/sport-history?kind=player-ranking-milestones", 422)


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
    _check_ranking_milestones(read, saved, early, pid, history)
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
    lifecycle = "/sport-history?" + urlencode({"kind": "player-lifecycle", "player_id": pid})
    initial_events = read(early, lifecycle)
    assert initial_events["rows"] == [] and initial_events["lifecycle_coverage"]["transition_count"] == 0
    coverage = read(saved, lifecycle)["lifecycle_coverage"]
    assert coverage["as_of"] == {"season_index": 0, "week": 5, "ordinal": 4}
    assert coverage["first_transition"]["ordinal"] == 1
    assert coverage["last_transition"]["ordinal"] == coverage["transition_count"] == 4
    read(saved, "/sport-history?kind=player-lifecycle&player_id=foreign-player", 409)
    read(saved, "/sport-history?kind=player-lifecycle", 422)
    read(saved, f"/sport-history?kind=player-matches&edition_id={EDITION}&player_id=foreign-player", 409)
    return history, selected, played


def _result_query(player_id):
    return "/sport-history?" + urlencode({"kind": "player-results", "player_id": player_id})


def _check_player_results(read, saved, early, old_match, matches, results, entrants, roster):
    # Both a player who lost in Q and one who advanced into Main must appear.
    champion = next(row for row in results if row["stage"] == "champion")
    q_loser = next(m["player_a_id"] if m["winner_player_id"] == m["player_b_id"] else m["player_b_id"]
                   for m in matches if m["slot"] == 1)
    for pid in (champion["player_id"], q_loser):
        query = _result_query(pid)
        response = read(saved, query)
        assert response["total_rows"] == 1
        (row,) = response["rows"]
        award = next(r for r in results if r["player_id"] == pid)
        assert row["player_id"] == pid and row["edition_id"] == EDITION and row["ranked"]
        assert row["stage"] == award["stage"] and len(row["source_fingerprint"]) == 64
        assert row["qualification_points"] == award["qualification_points"]
        assert row["main_points"] == award["main_points"]
        played = [m for m in matches if pid in (m["player_a_id"], m["player_b_id"])]
        assert row["wins"] == sum(m["winner_player_id"] == pid for m in played)
        assert row["wins"] + row["losses"] == len(played)
        assert read(early, query)["rows"] == []
        assert read(old_match, query)["rows"] == []
        assert read(saved, query + "&limit=1") == response
        read(saved, query + "&offset=1", 409)
    outsider = next(row["player_id"] for row in roster if row["player_id"] not in entrants)
    assert read(saved, _result_query(outsider))["rows"] == []
    read(saved, _result_query("foreign-player"), 409)
    read(saved, "/sport-history?kind=player-results", 422)
    read(saved, _result_query(q_loser) + "&edition_id=" + EDITION, 422)
    query = _result_query(q_loser)
    return query, read(saved, query)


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


def _read_during_second_slot(client, url, root, first_slot_id, entrants):
    """The unsaved second slot must be invisible even within the same sporting week."""
    from tests.api.test_gen2_managed_viewer_entries import _saved_bytes

    draft = _change(client, url, "slot-2", "next-slot", save=False)
    assert draft["saved"] is False and draft["saved_head_revision_id"] == first_slot_id
    source = f"{url}/saved-revisions/{first_slot_id}"
    before = _saved_bytes(root)
    pages = {}
    for pid in entrants:
        query = "/sport-history?" + urlencode({"kind": "player-open-matches", "player_id": pid})
        page = call(client, "GET", source + query, 200).json()
        assert page["revision_id"] == first_slot_id and page["player_id"] == pid
        assert page["total_rows"] == len(page["rows"]) and page["next_offset"] is None
        pages[pid] = page["rows"]
    assert _saved_bytes(root) == before

    current = call(client, "GET", url, 200)
    assert save_request(current.json()) == save_request(draft)
    assert current.json()["checkpoint_fingerprint"] == draft["checkpoint_fingerprint"]
    call(client, "POST", url + "/save", 201, data=save_request(draft), snapshot=current.headers[POS])
    return pages


def _check_draft_boundary(pages, matches):
    # Derive the oracle from the confirmed tournament, never the reader under test.
    visible = [match for match in matches if match["slot"] == 1]
    future = [match for match in matches if match["slot"] == 2]
    assert visible and future
    assert {m["winner_player_id"] for m in visible} <= {
        pid for m in future for pid in (m["player_a_id"], m["player_b_id"])
    }
    assert {pid for m in visible + future for pid in (m["player_a_id"], m["player_b_id"])} <= set(pages)
    for pid, rows in pages.items():
        assert rows == [
            match | {"edition_id": EDITION, "edition_name": f"Generated {EDITION}", "season_index": 0, "week": 4}
            for match in visible if pid in (match["player_a_id"], match["player_b_id"])
        ]


def _assert_open_pages(read, url, last_slot_id, confirmed_id, matches):
    # The final slot and confirmation are separate Saved revisions in the same week.
    counts = Counter(pid for m in matches for pid in (m["player_a_id"], m["player_b_id"]))
    (player_id, count), = counts.most_common(1)
    assert count > 1
    own = [m for m in matches if player_id in (m["player_a_id"], m["player_b_id"])]
    expected = sorted(own, key=lambda m: (m["slot"], m["match_id"]), reverse=True)
    query = "/sport-history?" + urlencode({"kind": "player-open-matches", "player_id": player_id, "limit": 1})
    source = f"{url}/saved-revisions/{last_slot_id}"
    for offset, match in enumerate(expected):
        page = read(source, f"{query}&offset={offset}")
        assert page["total_rows"] == count and page["offset"] == offset
        assert page["next_offset"] == (offset + 1 if offset + 1 < count else None)
        assert page["rows"] == [match | {
            "edition_id": EDITION, "edition_name": f"Generated {EDITION}", "season_index": 0, "week": 4,
        }]
    read(source, f"{query}&offset={count}", 409)
    closed = read(f"{url}/saved-revisions/{confirmed_id}", query)
    assert closed["rows"] == [] and closed["total_rows"] == 0 and closed["next_offset"] is None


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
        draft_pages = _read_during_second_slot(client, url, root, first_slot_id, entrants)
        for slot in range(3, 5):
            last_slot_id = _change(client, url, f"slot-{slot}", "next-slot")["saved_head_revision_id"]
        confirmed_id = _change(client, url, "confirm", "confirm-result", edition_id=EDITION)["saved_head_revision_id"]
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
        _check_draft_boundary(draft_pages, matches)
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
        open_player = first_details[0]["player_a_id"]
        open_query = "/sport-history?" + urlencode({"kind": "player-open-matches", "player_id": open_player})
        from tests.api.test_gen2_managed_viewer_entries import _saved_bytes

        before_open = _saved_bytes(root)
        _assert_open_pages(read, url, last_slot_id, confirmed_id, matches)
        open_page = read(old_match, open_query)
        assert _saved_bytes(root) == before_open
        assert open_page["total_rows"] == 1
        (open_row,) = open_page["rows"]
        assert open_row == by_match[first_id] | {
            "edition_id": EDITION, "edition_name": f"Generated {EDITION}", "season_index": 0, "week": 4,
        }
        assert read(early, open_query)["rows"] == []
        assert read(saved, open_query)["rows"] == []
        read(old_match, open_query + "&offset=1", 409)
        read(old_match, "/sport-history?kind=player-open-matches&player_id=foreign-player", 409)
        read(old_match, "/sport-history?kind=player-open-matches", 422)
        read(old_match, params(first_id, later_id), 409)
        read(early, params(first_id), 409)
        assert _saved_bytes(root) == before_open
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

        before_player_reads = _saved_bytes(root)
        player_history, player_matches, played = _check_player_reads(
            read, saved, early, old_match, leader, matches, breakdown, individual,
        )
        assert _saved_bytes(root) == before_player_reads
        result_query, result_page = _check_player_results(
            read, saved, early, old_match, matches, results, entrants,
            read(saved, "/sport-history?kind=players")["rows"],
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
        # Branch activation closes the previous SQLite connection. Keep a read-only
        # observer open so last-close checkpointing cannot move the fork POST's WAL
        # into the database during the GETs. No open read transaction or write lock.
        (database,) = root.rglob("career.sqlite")
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as observer:
            version = observer.execute("PRAGMA data_version").fetchone()
            before_fork_reads = _saved_bytes(root)
            assert read(fork_history + first_slot_id, params(first_id))["matches"] == first_details
            assert read(fork_history + first_slot_id, open_query)["rows"] == open_page["rows"]
            read(fork_history + final_id, params(later_id), 409)
            read(fork_history + final_id, contributions_query, 409)
            read(fork_history + final_id, player_history, 409)
            read(fork_history + final_id, player_matches, 409)
            read(fork_history + final_id, result_query, 409)
            assert read(fork_history + first_slot_id, result_query)["rows"] == []
            assert read(fork_history + first_slot_id, player_history)["rows"][0]["week"] == 4
            assert not read(fork_history + first_slot_id, contributions_query)["rows"]
            fork_view = call(client, "GET", fork_url, 200)
            own_id = fork_view.json()["saved_head_revision_id"]
            _check_fork_pages(read, fork_history[:-1], own_id, first_slot_id, final_id)
            fork_page = read(fork_history + own_id, open_query)
            assert fork_page["revision_id"] == own_id
            assert fork_page["branch_id"] == fork["branch_id"] != open_page["branch_id"]
            assert fork_page["rows"] == open_page["rows"]
            read(fork_history + final_id, open_query, 409)
            read(fork_history + last_slot_id, open_query, 409)
            read(fork_history + own_id, params(later_id), 409)
            assert read(old_match, open_query) == open_page
            assert _saved_bytes(root) == before_fork_reads
            assert observer.execute("PRAGMA data_version").fetchone() == version
        fork_snapshot = fork_view.headers[POS]
        restore_at = fork_history + initial["saved_head_revision_id"]
        restore = read(restore_at, "/restore-preflight")["review"]
        restored = call(client, "POST", restore_at + "/restore", 201, snapshot=fork_snapshot, data={
            **restore, "explicit_confirmation": True,
        }).json()["saved_revision"]["revision_id"]
        read(fork_history + restored, params(first_id), 409)
        assert read(fork_history + first_slot_id, params(first_id))["matches"] == first_details
        read(fork_history + restored, contributions_query, 409)
        read(fork_history + restored, player_matches, 409)
        assert read(fork_history + restored, result_query)["rows"] == []
        assert read(fork_history + restored, open_query)["rows"] == []
        assert read(fork_history + restored, player_history)["rows"] == read(early, player_history)["rows"]
        assert read(saved, contributions_query) == breakdown

        stranger = create(client, "Izolovaná kariéra", "synthetic-w52-w4-v1", "another-tour")
        foreign_revision = f"{route(stranger, 'calendar-tour')}/saved-revisions/{final_id}"
        read(foreign_revision, "/ranking", 409)
        read(foreign_revision, contributions_query, 409)
        read(foreign_revision, player_matches, 409)
        read(foreign_revision, player_history, 409)
        read(foreign_revision, result_query, 409)
        read(foreign_revision, open_query, 409)
        assert _change(client, url, "dirty-w6", "transition", save=False)["state"]["week"]["week"] == 6
        assert read(saved, "/ranking?limit=3") == later_first
        assert read(saved, player_matches) == played
        assert read(saved, player_history)["total_rows"] == 5
        assert read(saved, result_query) == result_page
        assert read(old_match, open_query) == open_page

    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", saved + "/ranking?limit=3", 200).json() == later_first
        assert read(old_match, open_query) == open_page
        assert read(saved, params(later_id, first_id)) == batch
        assert read(saved, player_matches) == played
        assert read(saved, player_history)["rows"][0]["fingerprint"] == breakdown["ranking_fingerprint"]
        assert read(saved, result_query) == result_page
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
        for db in root.rglob("career.sqlite"):
            with closing(sqlite3.connect(db)) as conn:
                if conn.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (run["branch_id"],)).fetchone():
                    own.append(db)
    (database,) = own
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == final_id
    _run_cold_history(
        "fork", str(int(kept_reader)), str(database), run["run_id"], run["branch_id"], fork["branch_id"],
        first_slot_id, own_id, restored, final_id, open_player, first_id,
    )


def _check_fork_pages(read, path, head, inherited, sibling):
    # Exercise the real read-only routes inside the existing before/after
    # Saved bytes check. The child sequence restarts at the fork.
    latest = read(path, "?limit=1")
    child, = latest["saved_revisions"]
    assert latest["next_before_revision_id"] == head == child["revision_id"]
    assert child["kind"] == "g2_ledger_fork" and child["sequence"] == 1
    assert child["is_branch_head"] and not child["is_shared_revision"]
    assert child["root"] == latest["head_root"]
    older = read(path, "?limit=1&" + urlencode({"before_revision_id": head}))
    parent, = older["saved_revisions"]
    assert parent["revision_id"] == inherited == child["parent_revision_id"]
    assert parent["root"] == child["parent_root"]
    assert parent["is_shared_revision"] and not parent["is_branch_head"]
    assert parent["revision_branch_id"] != child["revision_branch_id"]
    assert parent["sporting_branch_id"] == child["sporting_branch_id"] == latest["sporting_branch_id"]
    for field in ("run_id", "branch_id", "head_root", "saved_head_revision_id", "total_count"):
        assert older[field] == latest[field]
    detail = read(path + "/" + inherited, "")
    assert all(detail[key] == value for key, value in parent.items())
    read(path, "?limit=1&" + urlencode({"before_revision_id": sibling}), 409)
    assert read(path, "?limit=1") == latest


def _cold_fork_reads(path, run, source, pointer, inherited, own, restored, foreign, player, mid):
    from contextlib import closing
    from pathlib import Path

    from beta_engine.api.gen2_managed_history import saved_sport_history
    from beta_engine.experiment_gen2.ledger import G2ConflictError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(Path(path), run_id=run)) as store:
        expected = tuple(store.branch_head(run, pointer))
        chain = store.authenticated_lineage(run, pointer, expected_head=expected)
        assert [rid for rid, _, _ in chain[:3]] == [restored, own, inherited]
        owner = chain[0][2]["sporting_branch_id"]
        assert owner == source != pointer
        assert chain[1][2]["fork"]["sporting_branch_id"] == owner
        assert chain[2][2]["branch_id"] == source
        with pytest.raises(G2IntegrityError, match="another sporting Branch"):
            with closing(L5Runtime.open(store, run, pointer)):
                pytest.fail("A physical fork pointer cannot become the sporting owner")
        assert tuple(store.branch_head(run, pointer)) == expected
        with closing(L5Runtime.open(store, run, owner, pointer=pointer)) as runtime:
            assert (runtime.head_id, runtime.head_root) == expected
            assert (runtime.branch_id, runtime.pointer_id) == (source, pointer)

            def read(revision):
                page = saved_sport_history(runtime, revision, kind="player-open-matches", player_id=player)
                assert page["branch_id"] == pointer and page["revision_id"] == revision
                return page["rows"]

            changes = store.db.total_changes
            denied, reads = _guard_history_sql(store.db)
            try:
                assert read(restored) == []
                rows = read(own)
                assert [row["match_id"] for row in rows] == [mid]
                assert read(inherited) == rows
                with pytest.raises(G2ConflictError, match="outside this authenticated lineage"):
                    read(foreign)
                assert read(restored) == [] and read(own) == rows
                assert "l5_drafts" in reads and tuple(store.branch_head(run, pointer)) == expected
                assert store.db.total_changes == changes and not store.db.in_transaction
            finally:
                store.db.set_authorizer(None)
                assert not denied, denied


def test_catalogue_distinguishes_frozen_qmain_and_group_draws():
    def slot(pid):
        return {"player_id": pid, "entrant_kind": "player"}

    main = {"slots": [slot("main"), {"player_id": None, "entrant_kind": "bye"},
                      {"player_id": None, "entrant_kind": "qualifier_placeholder"}]}
    section = {"slots": [slot("q")]}
    assert _entrants({"draw": {"schema_version": "tournament_draw_authority.v1",
                               "main": main, "qualification": section}}) == {"main", "q"}
    assert _entrants({"draw": {"schema_version": "tournament_draw_authority.v2",
                               "main": main, "qualification_sections": [section]}}) == {"main", "q"}
    assert _entrants({"draw": {"schema_version": "native_group_draw.v1",
                               "topology": {"group_slots": [{"player_id": "group"}]}}}) == {"group"}
    source = {"direct_main_player_ids": ["one"], "qualification_player_ids": ["q", "q-wc"]}
    assert _entrants({"canonical_binding": {"draw_input": source}}) == {"one", "q", "q-wc"}
    source["wild_card_player_ids"] = ["main-wc"]
    assert _entrants({"canonical_binding": {"draw_input": source}}) == {"one", "q", "q-wc", "main-wc"}
    with pytest.raises(G2IntegrityError, match="Unsupported"):
        _entrants({"draw": {"schema_version": "unknown"}})


def test_future_or_unconfirmed_draw_never_becomes_a_player_result():
    clock = RunCalendar(52, 1, 2030, 2)
    raw = {"result_confirmed": False, "edition": {"week": {"season_index": 0, "week": 4}}}
    assert _entry(raw, "p", clock, 0) is None
    raw["result_confirmed"] = True
    with pytest.raises(G2IntegrityError, match="later than"):
        _entry(raw, "p", clock, 0)


@pytest.mark.parametrize(("width", "offset"), [(52, 1), (61, 37)])
def test_saved_projection_rejects_next_season_evidence_before_rendering(monkeypatch, width, offset):
    """Inject conflicting evidence at the projection boundary, without changing any Saved bytes."""
    from beta_engine.api import gen2_managed_history as history

    clock = RunCalendar(width, offset, 2030, 2)
    last = SimpleNamespace(season_index=0, week=width, ordinal=width - 1)
    future = SimpleNamespace(season_index=1, week=1)
    snapshot = SimpleNamespace(run_id="r", branch_id="b", week=future, rows=(), fingerprint="a" * 64)
    probe = SimpleNamespace(
        run_id="r", branch_id="b", clock=clock, head_id="selected", head_root="root",
        signed=SimpleNamespace(week=last, rankings=(snapshot,)),
    )
    monkeypatch.setattr(history, "_revision", lambda runtime, target, project: project(probe))
    monkeypatch.setattr(history, "_directory", lambda selected, name: ())
    for player in (None, "p"):
        for ordinal in (None, width):
            with pytest.raises(G2IntegrityError, match="Ranking publication is later"):
                history.saved_ranking(None, "selected", player_id=player, ordinal=ordinal)
    for with_source in (False, True):
        with pytest.raises(G2IntegrityError, match="Ranking publication is later"):
            history._player_publication(probe, snapshot, "p", with_source=with_source)

    edition = SimpleNamespace(
        result_confirmed=False, edition=SimpleNamespace(edition_id="e", name="Scheduled", week=future),
    )
    assert history._summary(probe, edition)["confirmed"] is False
    edition.result_confirmed = True
    probe.history_edition = lambda eid: edition
    with pytest.raises(G2IntegrityError, match="Confirmed Edition is later"):
        history._summary(probe, edition)
    with pytest.raises(G2IntegrityError, match="Confirmed Edition is later"):
        history._read_played(probe, "e")

    probe.match_details = lambda *args, **kwargs: (SimpleNamespace(week=last), SimpleNamespace(week=future))
    with pytest.raises(G2IntegrityError, match="Recorded match is later"):
        history.saved_match_details(None, "selected", match_ids=("now", "later"), rally_offset=0)

    snapshot.week = last
    assert history._player_publication(probe, snapshot, "p", with_source=False) == {
        "season_index": 0, "week": width, "rank": None, "points": None,
    }
    assert history._publication(probe, snapshot)["ordinal"] == width - 1
    snapshot.branch_id = "foreign"
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        history.saved_ranking(None, "selected")


def test_unranked_canonical_terminal_and_missing_award_are_not_fabricated_zeros():
    fingerprint = "a" * 64
    main = SimpleNamespace(draw_type="main", nodes=[SimpleNamespace(node_id="final", round_number=1)])
    qualifier = SimpleNamespace(draw_type="qualification", nodes=[SimpleNamespace(node_id="q-final", round_number=1)])
    draw = SimpleNamespace(main=main, qualification_brackets=(qualifier,))
    authority = SimpleNamespace(result_confirmed=True, tournament_fingerprint=fingerprint,
                                canonical_binding=object(), draw=draw)
    probe = SimpleNamespace(history_edition=lambda eid: authority)
    entry = {"edition_id": "unranked", "ranked": False, "source_fingerprint": fingerprint}
    actual = [{"match_id": "final", "player_a_id": "a", "player_b_id": "b", "winner_player_id": "a"}]
    evidence = {"matches": actual, "results": []}
    def played(probe, eid):
        return evidence

    winner = player_result(probe, entry, "a", played)
    assert (winner["stage"], winner["wins"], winner["losses"]) == ("champion", 1, 0)
    assert winner["main_points"] is None and winner["qualification_points"] is None
    loser = player_result(probe, entry, "b", played)
    assert (loser["stage"], loser["wins"], loser["losses"]) == ("finalist", 0, 1)
    actual.append({"match_id": "q-final", "player_a_id": "a", "player_b_id": "q-loser", "winner_player_id": "a"})
    q_loser = player_result(probe, entry, "q-loser", played)
    assert (q_loser["stage"], q_loser["wins"], q_loser["losses"]) == ("qualification_final", 0, 1)
    assert player_result(probe, entry, "a", played)["stage"] == "champion"
    absent = player_result(probe, entry, "draw-only", played)
    assert (absent["stage"], absent["wins"], absent["losses"]) == (None, 0, 0)
    ranked_missing = player_result(probe, {**entry, "ranked": True}, "draw-only", played)
    assert ranked_missing["main_points"] is None


def _unranked_group_data(opened, view):
    from beta_engine.domain.tournaments.format_authority import TournamentGroupRulesPolicy
    from tests.api.test_calendar_native_groups import configuration

    config = configuration(1, 2, hybrid=False, group_win_points=0)
    rules = TournamentGroupRulesPolicy.model_validate({
        **config["rules"], "run_id": opened["run_id"], "branch_id": opened["branch_id"],
    })
    config["rules"] = rules.model_dump(mode="json")
    config["groups"]["group_rules_policy_fingerprint"] = rules.fingerprint
    week = view["state"]["week"]
    return {"schema_version": "calendar_tournament_edition.v3", "simulation_seed": 891,
            "edition_id": "unranked-groups", "name": "Unranked national group",
            "week": {**week, "week": 3}, "announcement_week": {**week, "week": 2},
            "start_slot": 1, "main_entrant_count": 2, "ranked": False,
            "validity_weeks": 52, "point_table": {}, "group_configuration": config}


@pytest.mark.smoke
def test_saved_player_results_native_unranked_group_after_restart(tmp_path):
    # The Managed catalogue currently admits Ranked configured Q/Main. Build a
    # disposable ordinary native L5 Tour through actual HTTP instead, and call
    # the same production Saved projection in an independent cold process.
    from tests.api.test_gen2_native_sporting import _package, _save, _step
    from tests.support.gen2_http import call as native_call, serve

    source = tmp_path / "source.json"
    source.write_text(json.dumps(_package()), encoding="utf-8")
    db = tmp_path / "career.sqlite"
    args = ("create", db, "--name", "Unranked test", "--world", "official_fax_world",
            "--players", "8", "--seed", "802", "--year", "2030", "--edition-package", source)
    preview = run_cli(*args)
    opened = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    event = "unranked-groups"
    scope = ("--run", opened["run_id"], "--branch", opened["branch_id"])
    path = f"/admin/runs/{opened['run_id']}/branches/{opened['branch_id']}/calendar-tour"
    with serve(db, *scope) as (base, _):
        url = base + path
        view = native_call("GET", url, 200)
        _step(url, "create-edition", "schedule-group", data=_unranked_group_data(opened, view))
        _save(url)
        for week in (2, 3):
            _step(url, "transition", f"open-w{week}")
            current = _save(url)
        players = [player["player_id"] for player in current["players"][:2]]
        _step(url, "submit", "group-submit", edition_id=event, data={"player_ids": players})
        for action in ("approve", "draw"):
            _step(url, action, "group-" + action, edition_id=event)
        unconfirmed = _save(url)["saved_head_revision_id"]
        _step(url, "next-slot", "single-group-match")
        played = _save(url)["saved_head_revision_id"]
        _step(url, "confirm-result", "group-confirm", edition_id=event)
        posted = _save(url)["saved_head_revision_id"]
        _step(url, "transition", "after-group")
        confirmed = _save(url)
        (match,) = confirmed["edition_evidence"][event]["matches"]
        winner = match["winner_player_id"]
        assert winner in players and match["rally_count"] > 0
        assert all(r["points"] == 0 for r in confirmed["state"]["rankings"][-1]["rows"])

    # Configure the real internal runtime inside this child only. No injected
    # results or authority, and no new Save from the historical reader.
    for mode in ("0", "1"):
        _run_cold_history(
            "group", mode, str(db), opened["run_id"], opened["branch_id"],
            unconfirmed, played, posted, confirmed["saved_head_revision_id"], event, winner,
            match["match_id"], str(match["rally_count"]),
        )


def _run_cold_history(case, mode, *args):
    check = """
import os
import sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2 import saved_reader
from tests.api.test_gen2_managed_sport_history import _cold_fork_reads, _cold_group_reads, _cold_intake_reads
os.environ[saved_reader.FLAG] = sys.argv[1]
assert saved_reader.enabled() == (sys.argv[1] == "1")
cases = {"group": _cold_group_reads, "fork": _cold_fork_reads, "intake": _cold_intake_reads}
cases[sys.argv[2]](*sys.argv[3:])
"""
    subprocess.run([sys.executable, "-c", check, mode, case, *args], check=True, timeout=120)


def _guard_history_sql(db):
    """Observe statement preparation, including attempts rolled back or caught by the reader."""
    import sqlite3

    denied = []
    reads = set()

    def authorize(action, name, arg, database, trigger):
        if action == sqlite3.SQLITE_READ:
            reads.add(name)
            return sqlite3.SQLITE_OK
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_PRAGMA and name.lower() in ("data_version", "query_only") and arg is None:
            return sqlite3.SQLITE_OK
        denied.append((action, name, arg))
        return sqlite3.SQLITE_DENY

    db.set_authorizer(authorize)
    # EXPLAIN compiles the operation without executing it, even if the guard breaks.
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("EXPLAIN UPDATE l5_drafts SET seq=seq WHERE 0")
    assert (sqlite3.SQLITE_UPDATE, "l5_drafts", "seq") in denied
    denied.clear()
    reads.clear()
    return denied, reads


def _cold_group_reads(path, run, branch, before, played, posted, head, eid, winner, mid, rallies):
    from contextlib import closing
    from pathlib import Path

    from beta_engine.api.gen2_managed_history import saved_match_details, saved_sport_history
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(Path(path), run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as runtime:
        assert runtime.head_id == head and len({before, played, posted, head}) == 4
        changes = store.db.total_changes
        denied, reads = _guard_history_sql(store.db)
        try:
            _check_group_revisions(runtime, saved_sport_history, saved_match_details,
                                   before, played, posted, head, eid, winner, mid, int(rallies))
            assert "l5_drafts" in reads
            assert store.db.total_changes == changes and runtime.head_id == head
            assert not store.db.in_transaction and not runtime.pending and not runtime.sink.pending
        finally:
            store.db.set_authorizer(None)
            assert not denied, denied


def _check_group_revisions(runtime, history, details, before, played, posted, head, eid, winner, mid, rallies):
    def rows(revision, kind):
        page = history(runtime, revision, kind=kind, player_id=winner)
        assert page["revision_id"] == revision and page["branch_id"] == runtime.pointer_id
        return page["rows"]

    def detail(revision):
        page = details(runtime, revision, match_ids=(mid,), rally_offset=0)
        assert page["revision_id"] == revision
        (match,) = page["matches"]
        return match

    for revision in (before, played):
        assert rows(revision, "player-results") == []
    (record,) = rows(played, "player-open-matches")
    assert (record["edition_id"], record["match_id"], record["winner_player_id"]) == (eid, mid, winner)
    assert record["rally_count"] == rallies > 0
    evidence = detail(played)
    assert evidence["match_id"] == mid and evidence["rally_count"] == rallies
    for revision in (posted, head):
        assert rows(revision, "player-open-matches") == []
        (result,) = rows(revision, "player-results")
        assert result["edition_id"] == eid and result["ranked"] is False
        assert result["stage"] == "champion" and result["wins"] == 1 and result["losses"] == 0
        assert result["main_points"] is None and result["qualification_points"] is None
        assert detail(revision) == evidence
    # Return through the cache after observing both later revisions.
    assert rows(before, "player-open-matches") == []
    with pytest.raises(ValueError, match="absent at this Saved position"):
        detail(before)
    assert rows(played, "player-open-matches") == [record]


def test_player_results_selects_page_before_opening_match_evidence(monkeypatch):
    from starlette.datastructures import QueryParams
    from beta_engine.api import gen2_managed_history as history

    player = "p"
    entries = [{"edition_id": f"edition-{i}"} for i in range(10)]
    opened = []
    probe = SimpleNamespace(cp=SimpleNamespace(players=[SimpleNamespace(player_id=player)]))
    monkeypatch.setattr(history, "_revision", lambda runtime, target, project: project(probe))
    monkeypatch.setattr(history, "_names", lambda probe: {})
    monkeypatch.setattr(history.player_results, "player_editions", lambda probe, pid: entries)

    def project(probe, entry, pid, played):
        assert pid == player
        opened.append(entry["edition_id"])
        return entry

    monkeypatch.setattr(history.player_results, "player_result", project)
    selectors = history.read_options(QueryParams("kind=player-results&player_id=p&limit=30&offset=4"), view=True)
    assert selectors["limit"] == 4
    page = history.saved_sport_history(None, "saved", **selectors)
    assert page["rows"] == entries[4:8] and page["next_offset"] == 8
    assert opened == [row["edition_id"] for row in entries[4:8]]


@pytest.mark.smoke
def test_saved_player_lifecycle_native_closed_transitions_after_restart(tmp_path):
    from tests.support.gen2_native import NativeScenario

    # The existing 96-player lifecycle reference has genuine AI decisions and
    # retirements in its first eight weeks, without any tournament simulation.
    db = tmp_path / "career.sqlite"
    career = NativeScenario(name="Synthetic season lifecycle", width=8, population=96).create(db)
    events = {}
    with career.serve() as tour:
        opening_ids = {row["player_id"] for row in tour.view()["players"]}
        for index in range(1, 9):
            prior = tour.view()["saved_head_revision_id"]
            action = "season-transition" if index == 8 else "transition"
            tour.step(action, f"career-week-{index + 1}")
            saved = tour.save()
            record = saved["state"]["transitions"][-1]
            for decision in record.get("turn_pro_decisions", ()):
                if decision["player_id"] in opening_ids:
                    events.setdefault("turn_pro", [decision["player_id"], index, record["command_id"], prior])
            for player in record["retired_player_ids"]:
                events.setdefault("retirement", [player, index, record["command_id"], prior])
    assert set(events) == {"turn_pro", "retirement"} and events["turn_pro"][1] <= 3
    head = saved["saved_head_revision_id"]
    fork, fork_head = "career-recorded-events-fork", "career-recorded-events-fork-root"
    career.fork(branch=fork, revision=fork_head)
    check = """
from contextlib import closing
from pathlib import Path
import json
import os
import sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.experiment_gen2 import saved_reader
from beta_engine.api.gen2_managed_history import saved_sport_history
path, run, branch, root, head, fork, fork_head, encoded = sys.argv[1:]
events = json.loads(encoded)
for flag, pointer, selected in (("0", branch, head), ("1", branch, head), ("0", fork, fork_head), ("1", fork, fork_head)):
    os.environ[saved_reader.FLAG] = flag
    with closing(L5Store(Path(path), run_id=run)) as store, closing(L5Runtime.open(store, run, branch, pointer=pointer)) as runtime:
        assert (runtime.branch_id, runtime.pointer_id) == (branch, pointer)
        assert (runtime.head_id, runtime.head_root) == tuple(store.branch_head(run, pointer))
        assert runtime.head_id == selected and runtime.windows["tour.transitions"].base > 0
        changes = store.db.total_changes
        for kind, (player, ordinal, command_id, prior) in events.items():
            def read(revision):
                return saved_sport_history(runtime, revision, kind="player-lifecycle", player_id=player)
            assert read(root)["rows"] == []
            assert kind not in {r["event"] for r in read(prior)["rows"]}
            page = read(selected)
            assert page["branch_id"] == pointer and page["revision_id"] == selected
            (row,) = [r for r in page["rows"] if r["event"] == kind]
            assert row["player_id"] == player and row["ordinal"] == ordinal
            assert row["source"] == "tour" and row["command_id"] == command_id
            assert len(row["source_fingerprint"]) == 64
            coverage = page["lifecycle_coverage"]
            assert coverage["first_transition"]["ordinal"] == 1
            assert coverage["as_of"]["ordinal"] == coverage["last_transition"]["ordinal"] == coverage["transition_count"] == 8
        player = events["turn_pro"][0]
        assert runtime.windows["tour.rankings"].base > 0
        def history(kind, offset=0):
            return saved_sport_history(runtime, selected, kind=kind, player_id=player, offset=offset)
        publications = history("player-publications")
        rows = list(publications["rows"])
        if publications["next_offset"] is not None:
            rows.extend(history("player-publications", publications["next_offset"])["rows"])
        milestones = history("player-ranking-milestones")
        assert milestones["ranking_coverage"]["publication_count"] == len(rows)
        best, expected = None, []
        for record in reversed(rows):
            rank = record["rank"]
            if rank is not None and (best is None or rank < best):
                expected.append((record["ordinal"], rank, record["fingerprint"]))
                best = rank
        assert [(r["ordinal"], r["rank"], r["fingerprint"]) for r in milestones["rows"]] == expected[::-1]
        assert store.db.total_changes == changes and runtime.head_id == selected
"""
    subprocess.run([sys.executable, "-c", check, str(db), career.run, career.source, career.root, head,
                    fork, fork_head, json.dumps(events)], check=True, timeout=180)


def test_player_lifecycle_pre_tour_records_and_opening_state(monkeypatch):
    from beta_engine.api import gen2_saved_player_lifecycle as lifecycle
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition
    from beta_engine.domain.tournaments.calendar_tour import CalendarPreTourTurnProWeek, CalendarTourTransition

    clock = RunCalendar(52, 1, 2030, 2)
    opening = RunWeekPosition(calendar=clock, season_index=0, week=1)
    target = RunWeekPosition(calendar=clock, season_index=0, week=2)
    event = CalendarPreTourTurnProWeek(command_id="exhibition", completed_week=opening, target_week=target,
                                       seed=123, retired_player_ids=("retired",),
                                       sporting_advance_fingerprint="a" * 64)
    current = SimpleNamespace(policy=SimpleNamespace(requires_turn_pro=True), players=[
        SimpleNamespace(player_id="already-pro", tour_entry_week=opening),
        SimpleNamespace(player_id="retired", tour_entry_week=None, retirement_effective_week=target),
    ])
    later = RunWeekPosition(calendar=clock, season_index=0, week=3)
    cumulative = CalendarTourTransition(command_id="later-week", completed_week=target, target_week=later,
                                        sporting_advance_fingerprint="b" * 64, ranking_fingerprint="c" * 64,
                                        health_fingerprint="d" * 64, ages=(), retired_player_ids=("retired",),
                                        public_event={})
    probe = SimpleNamespace(clock=clock, sink=None, lifecycle={2: current},
                            signed=SimpleNamespace(week=later, transitions=(cumulative,),
                                                   pre_tour_turn_pro=SimpleNamespace(weeks=(event,))))
    monkeypatch.setattr(lifecycle, "_directory", lambda *_: ())
    monkeypatch.setattr(lifecycle.history_lookup, "read_all", lambda *_: (x for x in ()))
    (row,), coverage = lifecycle.player_lifecycle(probe, "retired")
    assert row["event"] == "retirement" and row["source"] == "pre-tour"
    assert row["ordinal"] == 1 and row["source_fingerprint"] == "a" * 64
    assert coverage["first_transition"]["ordinal"] == 1
    assert coverage["last_transition"] == coverage["as_of"] and coverage["transition_count"] == 2
    rows, already = lifecycle.player_lifecycle(probe, "already-pro")
    assert rows == [] and already["opening_professional"] is True


@pytest.mark.parametrize("width", (52, 61))
def test_saved_intake_name_visible_only_from_its_actual_week_on_closed_copy(tmp_path, width):
    import sqlite3
    from contextlib import closing
    from hashlib import sha256

    from tests.experiment_gen2.test_gen2_sport_rng_v3 import BIRTHS, _phase

    # Reuse the reviewed W2 birth vector on an isolated generated career.
    source = tmp_path / "source.sqlite"
    run, branch, opening = _phase(source, "create", "other", (str(width), "1"))
    folder = tmp_path / "inspection"
    folder.mkdir()
    copy = folder / "career.sqlite"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(copy)) as dst:
            src.backup(dst)

    def capture():
        stat = copy.stat()
        return (stat.st_size, stat.st_mtime_ns, sha256(copy.read_bytes()).hexdigest())

    # Only this private, closed backup is immutable. No original WAL is ignored.
    assert list(folder.iterdir()) == [copy]
    before = capture()
    for mode in ("0", "1"):
        _run_cold_history("intake", mode, str(copy), run, branch, opening, BIRTHS[width])
        assert list(folder.iterdir()) == [copy]
        assert capture() == before


def _cold_intake_reads(path, run, branch, opening, player):
    from contextlib import closing
    from pathlib import Path

    from beta_engine.api.gen2_managed_history import saved_sport_history
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    stat = Path(path).stat()
    with closing(L5Store.inspection_reader(path, run, (stat.st_dev, stat.st_ino), immutable=True)) as store:
        store.db.execute("PRAGMA query_only=ON")
        with closing(L5Runtime.open(store, run, branch, recover=False)) as runtime:
            assert runtime.cp.week.ordinal == 1
            snapshot = runtime.source.for_week(1)
            (birth,) = [row for row in snapshot.records if row["prospect_id"] == player]
            later = next(row["prospect_id"] for row in snapshot.records if row["season_week"] > 2)
            assert any(b.player_id == player for b in runtime.lifecycle[1].birth_event.births)
            denied, reads = _guard_history_sql(store.db)
            try:
                def search(revision, query):
                    page = saved_sport_history(runtime, revision, kind="players", query=query)
                    assert page["revision_id"] == revision and page["q"] == query
                    return page["rows"]

                expected = {"player_id": player, "display_name": birth["display_name"]}
                for revision in (opening, runtime.head_id, opening, runtime.head_id):
                    arrived = revision == runtime.head_id
                    assert search(revision, player) == ([expected] if arrived else [])
                    assert (expected in search(revision, birth["display_name"])) == arrived
                    assert search(revision, later) == []
                    if not arrived:
                        with pytest.raises(ValueError, match="unavailable at this Saved position"):
                            saved_sport_history(runtime, revision, kind="player-open-matches", player_id=player)
                assert "l5_drafts" in reads and store.db.total_changes == 0
            finally:
                store.db.set_authorizer(None)
                assert not denied, denied


def test_admitted_names_do_not_enumerate_future_source_or_override_existing_names():
    from beta_engine.api.gen2_managed_history import _add_admitted_names

    clock = RunCalendar(61, 37, 2030, 2)
    week = SimpleNamespace(ordinal=1)
    owner = {"run_id": "r", "branch_id": "b"}
    players = [SimpleNamespace(player_id=pid, birth_year=2015, birth_year_week=38)
               for pid in ("a", "b", "c")]
    records = tuple(
        dict(prospect_id=pid, birth_year=2015, birth_year_week=year_week, season_start_year=2030,
             season_week=year_week - 36, calendar_year=2030, year_week=year_week, age=15, display_name=pid.upper())
        for pid, year_week in (("a", 38), ("b", 38), ("future", 39))
    )
    def source_at(ordinal):
        assert ordinal == 1
        return SimpleNamespace(run_id="r", records=records)

    probe = SimpleNamespace(
        **owner, clock=clock, signed=SimpleNamespace(week=week, lifecycle_fingerprint="life"),
        source=SimpleNamespace(for_week=source_at),
        cp=SimpleNamespace(**owner, week=week, players=players),
        lifecycle={1: SimpleNamespace(**owner, week=week, players=players, fingerprint="life")},
    )
    names = {"a": "Already recorded"}
    _add_admitted_names(probe, names)
    assert names == {"a": "Already recorded", "b": "B"}
    assert _roster(probe, names, None) == ["a", "b", "c"]
    assert _roster(probe, names, "future") == []
    probe.lifecycle[1].fingerprint = "foreign"
    with pytest.raises(G2IntegrityError, match="selected lifecycle"):
        _add_admitted_names(probe, names)
    probe.lifecycle[1].fingerprint = "life"
    players.append(SimpleNamespace(player_id="future", birth_year=2015, birth_year_week=39))
    with pytest.raises(G2IntegrityError, match="admitted birthday"):
        _add_admitted_names(probe, names)
    assert "future" not in names


@pytest.mark.parametrize(("width", "offset"), [(52, 1), (61, 37)])
@pytest.mark.parametrize("kept", [False, True])
def test_saved_entry_publication_boundary_even_for_empty_lists(monkeypatch, width, offset, kept):
    from beta_engine.api import gen2_managed_history as history

    clock = RunCalendar(width, offset, 2030, 2)
    probe = SimpleNamespace(clock=clock, signed=SimpleNamespace(week=SimpleNamespace(ordinal=width - 1)))
    publication = dict(season_index=1, week=1, slot=1, draw_outcome=None)
    rows = [dict(edition_id="e", name="Cup", **publication)]
    monkeypatch.setattr(history, "_revision", lambda runtime, target, project: project(probe))
    monkeypatch.setattr(history.saved_reader, "enabled", lambda: kept)
    monkeypatch.setattr(history, "ShownEditions", lambda rt: rows)
    monkeypatch.setattr(history, "published_entries", lambda rt, eid=None: (rows, None) if eid is None else ([], publication))
    monkeypatch.setattr(history, "shown_entries", lambda rt, eid: ([], publication))

    def read(eid):
        kind = "entry-applications" if eid else "entry-editions"
        return history.saved_sport_history(None, "selected", kind=kind, edition_id=eid)

    for eid in (None, "e"):
        with pytest.raises(G2IntegrityError, match="Entry publication is later"):
            read(eid)
    probe.signed.week.ordinal = width
    assert read(None)["rows"] == rows
    empty = read("e")
    assert empty["rows"] == [] and empty["entry_publication"] == publication
    probe.signed.week.ordinal -= 1
    with pytest.raises(G2IntegrityError, match="Entry publication is later"):
        read("e")


@pytest.mark.parametrize(("width", "offset"), [(52, 1), (61, 37)])
def test_saved_seasons_require_a_visible_transition_or_actual_final_closure(monkeypatch, width, offset):
    from beta_engine.api import gen2_managed_history as history
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition

    clock = RunCalendar(width, offset, 2030, 2)
    last = RunWeekPosition(calendar=clock, season_index=0, week=width)
    first = RunWeekPosition(calendar=clock, season_index=1, week=1)
    transition = SimpleNamespace(completed_week=last, target_week=first,
                                 public_event={"kind": "season_transition_completed"})
    probe = SimpleNamespace(clock=clock, signed=SimpleNamespace(week=last, transitions=(transition,)),
                            pointer_id="b", payload={})
    monkeypatch.setattr(history, "_directory", lambda rt, name: ())
    with pytest.raises(G2IntegrityError, match="Season transition is later"):
        history._season_rows(probe)
    probe.signed.week = first
    assert history._season_rows(probe) == (0,)
    closure = {"completed_week": {"season_index": 1, "week": width}}
    probe.payload = {"run": {"native_branch_closures": {"b": closure}}}
    with pytest.raises(G2IntegrityError, match="Final closure is later"):
        history._season_rows(probe)
    probe.signed.week = RunWeekPosition(calendar=clock, season_index=1, week=width)
    assert history._season_rows(probe) == (0, 1)
    closure["completed_week"]["week"] -= 1
    with pytest.raises(G2IntegrityError, match="season boundary"):
        history._season_rows(probe)


@pytest.mark.parametrize(("width", "offset"), [(52, 1), (61, 37)])
def test_saved_breakdown_checks_first_publication_before_paging(monkeypatch, width, offset):
    from beta_engine.api import gen2_managed_history as history
    from beta_engine.domain.rankings.calendar_official import CalendarRankingWeek

    clock = RunCalendar(width, offset, 2030, 2)
    last = CalendarRankingWeek(season_index=0, week=width)
    first = CalendarRankingWeek(season_index=1, week=1)
    later = CalendarRankingWeek(season_index=1, week=2)
    results = tuple(SimpleNamespace(edition_id=eid, completed_week=last, first_publication_week=first,
                                    qualification_points=0, main_points=10) for eid in ("one", "two"))
    player = SimpleNamespace(player_id="p", rank=1, points=20, disciplinary_zeros=(), counted_results=results)
    snapshot = SimpleNamespace(run_id="r", branch_id="b", week=first, rows=(player,), fingerprint="a" * 64)
    probe = SimpleNamespace(run_id="r", branch_id="b", clock=clock,
                            signed=SimpleNamespace(week=SimpleNamespace(ordinal=width + 1), rankings=(snapshot,)))
    monkeypatch.setattr(history, "_revision", lambda runtime, target, project: project(probe))
    monkeypatch.setattr(history, "_directory", lambda selected, name: ())

    def read(page):
        return history.saved_ranking(None, "saved", ordinal=width, player_id="p", offset=page, limit=1)

    assert read(0)["next_offset"] == 1
    assert read(1)["rows"][0]["edition_id"] == "two"
    # W2 is visible at HEAD but not in the W1 ranking. Corrupt only the
    # second contribution. Even page one must not expose the combined total.
    results[1].first_publication_week = later
    for page in (0, 1):
        with pytest.raises(G2IntegrityError, match="selected ranking"):
            read(page)
    results[1].first_publication_week = first
    results[1].completed_week = first
    with pytest.raises(G2IntegrityError, match="selected ranking"):
        read(0)
    results[1].completed_week = last
    assert read(0)["points"] == 20
