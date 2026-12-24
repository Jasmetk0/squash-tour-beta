"""Actual Managed Viewer reads cannot follow a Working Draft or an Admin fork."""

import json
import os
import subprocess
import sys
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlencode

import pytest

from beta_engine.experiment_gen2 import saved_reader
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.api.test_gen2_managed_saved_entries import build_case
from tests.support import gen2_managed as managed_support
from tests.support.gen2_http import save_request
from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_managed_auto_runner import command_for

TOKEN = "X-Gen2-Managed-Snapshot"
A = "synthetic-portfolio-a"


def _saved_bytes(root):
    (path,) = root.rglob("career.sqlite")
    return [sha256(p.read_bytes() if p.exists() else b"").hexdigest()
            for p in (path, path.with_name("career.sqlite-wal"))]


@pytest.fixture
def managed_scan_probe(monkeypatch):
    # Exercise the production HTTP dispatch and Signed store while forcing
    # a pagination boundary in the same tiny, already used native fixture.
    # This limit is not a production option, and no authority is patched.
    runner = """
from beta_engine.experiment_gen2 import internal
internal.configure_internal_runtime()
from beta_engine.api import gen2_managed_viewer
gen2_managed_viewer._MAX_PUBLICATION_SCAN = 3
internal.main()
"""
    with ExitStack() as stack:
        def open_catalogue(root):
            with monkeypatch.context() as child:
                child.setattr(managed_support, "invoke", lambda *args: [sys.executable, "-c", runner, *map(str, args)])
                client, _, __ = stack.enter_context(serve_managed(root, web=os.environ.get("SQUASH_MANAGED_BROWSER") == "1"))
            return client
        yield open_catalogue


@pytest.mark.pr_critical
def test_managed_viewer_players_exact_saved_roster(tmp_path):
    """Small real HTTP/SQLite gate: native opening, bounded pages and exact ID."""
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, __):
        run = create(client, "Native public roster", "synthetic-w52-entry-portfolio-v1", "create-public-roster")
        path = f"/viewer/gen2/runs/{run['run_id']}/players"
        before = _saved_bytes(root)
        first = call(client, "GET", path, 200).json()
        rev = first["revision_id"]
        assert first["viewer_branch_id"] == run["branch_id"]
        assert first["week"] == {"season_index": 0, "week": 1}
        assert first["total_rows"] == 72 and len(first["rows"]) == 30 and first["next_offset"] == 30
        tail = call(client, "GET", f"{path}?revision_id={rev}&offset=60", 200).json()
        assert len(tail["rows"]) == 12 and tail["next_offset"] is None
        row = tail["rows"][-1]
        assert row["player_id"] not in {p["player_id"] for p in first["rows"]}
        assert set(row) == {"player_id", "display_name", "country_code", "age", "status",
                            "tour_entry_season_index", "tour_entry_week"}
        query = urlencode({"revision_id": rev, "player_id": row["player_id"]})
        exact = call(client, "GET", f"{path}?{query}", 200)
        assert exact.json()["rows"] == [row] and exact.json()["total_rows"] == 1
        assert TOKEN not in exact.headers and exact.headers["cache-control"] == "no-store"
        for invalid in ("offset=30", "player_id=unknown", f"{query}&offset=0",
                        f"{query}&player_id=other", f"revision_id={rev}&limit=31", "branch_id=other"):
            call(client, "GET", f"{path}?{invalid}", 422)
        call(client, "GET", f"{path}?revision_id={rev}&player_id=unknown-player", 404)
        call(client, "POST", path, 405, data={})
        assert _saved_bytes(root) == before


@pytest.mark.pr_critical
def test_native_player_projection_never_promotes_future_prospect_or_missing_identity():
    """Pure projection test; synthetic authorities are not Saved/HTTP evidence."""
    from types import SimpleNamespace as NS

    from beta_engine.api.gen2_managed_viewer import ViewerUnavailable, _player_page
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    owner = {"run_id": "run", "branch_id": "branch"}
    week = NS(ordinal=4, season_index=0, week=5)
    opening = NS(player_id="a", name="Opening player", country_code="CZE", potential_ability=99)
    active = NS(player_id="a", age=18, status="active", tour_entry_week=None)
    born = NS(player_id="b", age=15, status="active", tour_entry_week=None)
    life = NS(**owner, week=week, players=(active, born), fingerprint="life", source_initial_world_fingerprint="world")
    cp = NS(**owner, week=week, players=(NS(player_id="a"), NS(player_id="b")), source_initial_world_fingerprint="world")
    source = NS(records=(
        {"prospect_id": "b", "display_name": "Born player", "country_code": "GBR", "secret": "private"},
        {"prospect_id": "c", "display_name": "Future player", "country_code": "GBR"},
    ))
    probe = NS(run_id="run", pointer_id="branch", head_id="saved", world=NS(**owner, players=(opening,), fingerprint="world"),
               signed=NS(week=week, lifecycle_fingerprint="life"), cp=cp, lifecycle={4: life}, source=source)
    result = _player_page(probe, player_id=None, offset=0, limit=30)
    assert [row["player_id"] for row in result["rows"]] == ["a", "b"]
    assert result["rows"][1]["display_name"] == "Born player"
    assert "secret" not in result["rows"][1] and "potential_ability" not in result["rows"][0]
    with pytest.raises(ViewerUnavailable):
        _player_page(probe, player_id="c", offset=0, limit=30)
    with pytest.raises(G2IntegrityError):
        probe.source = None
        _player_page(probe, player_id=None, offset=0, limit=30)
    probe.source = source
    with pytest.raises(G2IntegrityError):
        probe.cp.players = (NS(player_id="a"),)
        _player_page(probe, player_id=None, offset=0, limit=30)


@pytest.mark.smoke
def test_managed_viewer_only_reads_saved_public_entries_from_its_own_lineage(tmp_path, managed_scan_probe):
    _viewer_reads_only_its_own_lineage(tmp_path, managed_scan_probe)


@pytest.mark.smoke
def test_kept_reader_also_reads_only_its_own_lineage(tmp_path, managed_scan_probe, monkeypatch):
    monkeypatch.setenv(saved_reader.FLAG, "1")
    _viewer_reads_only_its_own_lineage(tmp_path, managed_scan_probe)


def _viewer_reads_only_its_own_lineage(tmp_path, managed_scan_probe):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, base, _):
        run = create(client, "Native Viewer proof", "synthetic-w52-entry-portfolio-v1", "create-viewer-proof")
        tour = route(run, "calendar-tour")
        viewer = f"/viewer/gen2/runs/{run['run_id']}/entries"
        ranking = f"/viewer/gen2/runs/{run['run_id']}/ranking"
        players = f"/viewer/gen2/runs/{run['run_id']}/players"
        publications = ranking + '-history'
        entry_path = f"/viewer/gen2/runs/{run['run_id']}/entry-history"
        entry_history = f"{entry_path}?edition_id={A}"
        opening = call(client, "GET", tour, 200).json()["saved_head_revision_id"]
        initial = call(client, "GET", viewer, 200).json()
        assert initial["revision_id"] == opening and initial["rows"] == []
        initial_ranking = call(client, "GET", ranking, 200).json()
        assert initial_ranking["revision_id"] == opening and initial_ranking["ranking_week"] == {
            "season_index": 0, "week": 1,
        }

        roster = call(client, "GET", players, 200).json()
        assert roster["revision_id"] == opening and roster["week"] == {"season_index": 0, "week": 1}
        exact_query = urlencode({"revision_id": opening, "player_id": roster["rows"][0]["player_id"]})
        exact = call(client, "GET", f"{players}?{exact_query}", 200)

        schedule = invoke(base, run, opening, budget=1, target=9, flags=("--execute-reviewed",))
        assert schedule["steps"][0]["command_id"] == "native-portfolio:schedule:0:1"
        scheduled_roster = call(client, "GET", players, 200).json()
        assert scheduled_roster == {**roster, "revision_id": schedule["saved_head"]}
        scheduled_ranking = call(client, "GET", ranking, 200).json()
        assert scheduled_ranking == {**initial_ranking, "revision_id": schedule["saved_head"]}
        assert call(client, "GET", publications, 200).json()["rows"] == [
            {"revision_id": opening, "season_index": 0, "week": 1},
        ]
        birth = call(client, "GET", tour, 200)
        advance = command_for(birth.json(), ("transition", None, {}, None), 231, 0)
        review = call(client, "POST", tour + "/preview", 200, data=advance, snapshot=birth.headers[TOKEN]).json()
        changed = call(client, "POST", tour + "/execute", 201, snapshot=birth.headers[TOKEN], data={
            "command": advance, "expected_preview_fingerprint": review["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        unsaved = call(client, "GET", tour, 200).json()
        assert not unsaved["saved"] and unsaved["state"]["week"]["week"] == 2
        assert call(client, "GET", ranking, 200).json() == scheduled_ranking
        assert call(client, "GET", players, 200).json() == scheduled_roster
        week2 = call(client, "POST", tour + "/save", 201, data=save_request(unsaved),
                     snapshot=changed.headers[TOKEN]).json()["saved_revision"]["revision_id"]
        roster_week2 = call(client, "GET", players, 200).json()
        assert roster_week2["revision_id"] == week2 and roster_week2["week"] == {"season_index": 0, "week": 2}
        assert call(client, "GET", f"{players}?{exact_query}", 200).json() == exact.json()
        saved_week2 = call(client, "GET", ranking, 200).json()
        assert saved_week2["revision_id"] == week2 and saved_week2["ranking_week"] == {"season_index": 0, "week": 2}

        report = invoke(base, run, week2, budget=1, target=9, flags=("--execute-reviewed",))
        before = call(client, "GET", tour, 200)
        saved = before.json()
        assert saved["saved_head_revision_id"] == report["saved_head"]
        early = call(client, "GET", viewer, 200).json()
        assert early["revision_id"] == report["saved_head"] and early["rows"] == []
        early_ranking = call(client, "GET", ranking, 200).json()
        assert early_ranking["revision_id"] == early["revision_id"]
        assert early_ranking["ranking_week"] == {"season_index": 0, "week": 3}
        assert call(client, "GET", f"{ranking}?revision_id={opening}", 200).json() == initial_ranking

        scan = managed_scan_probe(root)
        pinned = f"{publications}?revision_id={early['revision_id']}"
        initial_history = scan.get(pinned)
        assert initial_history.status_code == 200 and initial_history.headers["cache-control"] == "no-store"
        first_page = initial_history.json()
        ticket = first_page["scan_continuation"]
        assert first_page["history_limited"] and ticket
        assert first_page["rows"] == [
            {"revision_id": early["revision_id"], "season_index": 0, "week": 3},
            {"revision_id": week2, "season_index": 0, "week": 2},
        ]
        assert scan.get(f"{pinned}&scan_continuation={ticket}").status_code == 422
        assert scan.request("GET", publications, headers={"X-Gen2-Viewer-Scan": ticket}).status_code == 422

        pending = saved["pending_auto_entry"]
        cmd = command_for(saved, ("resolve-live-entry", None, pending["data"], pending["command_id"]), 231, 2)
        reviewed = call(client, "POST", tour + "/preview", 200, data=cmd, snapshot=before.headers[TOKEN]).json()
        executed = call(client, "POST", tour + "/execute", 201, snapshot=before.headers[TOKEN], data={
            "command": cmd, "expected_preview_fingerprint": reviewed["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        draft = call(client, "GET", tour, 200)
        assert not draft.json()["saved"]
        prior = _saved_bytes(root)
        assert call(client, "GET", viewer, 200).json() == early
        assert call(client, "GET", ranking, 200).json() == early_ranking
        assert call(client, "GET", entry_history, 200).json()["rows"] == []
        assert _saved_bytes(root) == prior and call(client, "GET", tour, 200).headers[TOKEN] == draft.headers[TOKEN]

        committed = call(client, "POST", tour + "/save", 201, data=save_request(draft.json()),
                         snapshot=executed.headers[TOKEN]).json()["saved_revision"]["revision_id"]
        public = call(client, "GET", viewer, 200)
        row, = public.json()["rows"]
        # The real Save above advanced HEAD. The old ticket still selects the
        # exact anchor, never the appended W3 revision.
        continued = scan.request("GET", pinned, headers={"X-Gen2-Viewer-Scan": ticket})
        assert continued.status_code == 200
        assert continued.json()["rows"] == [{"revision_id": opening, "season_index": 0, "week": 1}]
        assert continued.json()["revision_id"] == early["revision_id"]
        assert not continued.json()["history_limited"] and continued.json()["scan_continuation"] is None
        manual = scan.get(f"{pinned}&before_revision_id={week2}")
        assert manual.status_code == 200 and manual.json() == continued.json()
        discarded_path = f"{publications}?revision_id={committed}"
        discarded_first_page = scan.get(discarded_path)
        assert discarded_first_page.status_code == 200 and discarded_first_page.json()["history_limited"]
        discarded_ticket = discarded_first_page.json()["scan_continuation"]
        assert discarded_ticket
        restarted_scan = managed_scan_probe(root)
        lost = restarted_scan.request("GET", pinned, headers={"X-Gen2-Viewer-Scan": ticket})
        assert lost.status_code == 410 and "Start again" in lost.json()["detail"]
        entry_public = call(client, "GET", entry_history, 200).json()
        assert entry_public["rows"] == [{"revision_id": committed, "season_index": 0, "week": 3, "slot": 1}]
        assert entry_public["next_before_revision_id"] is None
        assert entry_public["revision_id"] == committed and entry_public["viewer_branch_id"] == run["branch_id"]
        hidden = call(client, "GET", f"{entry_path}?edition_id=synthetic-portfolio-b", 200).json()
        unknown = call(client, "GET", f"{entry_path}?edition_id=unknown-edition", 200).json()
        assert hidden == {**unknown, "edition_id": "synthetic-portfolio-b"} and hidden["rows"] == []
        public_ranking = call(client, "GET", ranking, 200).json()
        assert public_ranking == {**early_ranking, "revision_id": committed}
        for invalid in ("player_id=private", "ordinal=8", f"edition_id={A}", "limit=31", "offset=-1"):
            call(client, "GET", f"{ranking}?{invalid}", 422)
        assert TOKEN not in public.headers
        assert public.headers["cache-control"] == "no-store"
        assert public.json()["revision_id"] == committed and public.json()["viewer_branch_id"] == run["branch_id"]
        assert row == {"edition_id": A, "name": "Generated native portfolio A", "season_index": 0,
                       "week": 3, "slot": 1, "draw_outcome": None}
        assert call(client, "GET", f"{viewer}?revision_id={opening}", 200).json() == initial
        published = call(client, "GET", f"{viewer}?edition_id={A}&limit=1", 200).json()
        assert published["next_offset"] == 1
        assert {k for k in published["rows"][0]} == {"player_id", "display_name", "origin", "status"}
        assert published["rows"][0]["origin"] == "main" and published["rows"][0]["status"] == "provisional"
        unlisted = call(client, "GET", f"{viewer}?edition_id={A}&revision_id={opening}", 200).json()
        assert unlisted["publication"] is None and unlisted["rows"] == []

        pos = call(client, "GET", tour, 200)
        fork = {"command_id": "viewer-proof-fork", "display_name": "Private Admin fork", "target_revision_id": opening}
        proof = call(client, "POST", tour + "/fork/preview", 200, data=fork, snapshot=pos.headers[TOKEN]).json()
        forked = call(client, "POST", tour + "/fork/execute", 201, snapshot=pos.headers[TOKEN], data={
            "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
            "explicit_confirmation": True,
        }).json()
        child_head = call(client, "GET", route(forked, "calendar-tour"), 200).json()["saved_head_revision_id"]
        assert child_head != opening
        assert call(client, "GET", viewer, 200).json() == public.json()
        for unknown in (child_head, "not-a-saved-revision"):
            call(client, "GET", f"{viewer}?revision_id={unknown}", 404)
            call(client, "GET", f"{ranking}?revision_id={unknown}", 404)
            call(client, "GET", f"{players}?revision_id={unknown}", 404)
            call(client, "GET", f"{entry_history}&revision_id={unknown}", 404)
        for invalid in (f"branch_id={forked['branch_id']}", "revision_id=a&revision_id=b", "limit=31", "offset=-1"):
            call(client, "GET", f"{viewer}?{invalid}", 422)
        call(client, "POST", viewer, 405, data={})
        assert client.request("GET", viewer, headers={"Origin": "https://another.invalid"}).status_code == 403
    before_restart = _saved_bytes(root)
    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", viewer, 200).json() == public.json()
        assert call(client, "GET", f"{viewer}?revision_id={opening}", 200).json() == initial
        assert call(client, "GET", ranking, 200).json() == public_ranking
        assert call(client, "GET", f"{players}?{exact_query}", 200).json() == exact.json()
        roster_before_restore = call(client, "GET", f"{players}?revision_id={early['revision_id']}", 200).json()
        assert _saved_bytes(root) == before_restart

        # Restore within the very same week to before Entry was committed.
        # The superseded publication stays available in Admin audit/history,
        # but selecting its former revision in Viewer must not leak it.
        restored_path = f"{tour}/saved-revisions/{early['revision_id']}"
        pos = call(client, "GET", tour, 200).headers[TOKEN]
        review = call(client, "GET", restored_path + "/restore-preflight", 200).json()["review"]
        restored = call(client, "POST", restored_path + "/restore", 201, snapshot=pos, data={
            **review, "explicit_confirmation": True,
        }).json()["saved_revision"]["revision_id"]
        clean = call(client, "GET", viewer, 200).json()
        assert clean == {**early, "revision_id": restored}
        call(client, "GET", f"{viewer}?revision_id={committed}", 404)
        call(client, "GET", f"{ranking}?revision_id={committed}", 404)
        call(client, "GET", f"{players}?revision_id={committed}", 404)
        assert call(client, "GET", players, 200).json() == {**roster_before_restore, "revision_id": restored}
        call(client, "GET", f"{publications}?revision_id={committed}", 404)
        assert scan.request("GET", discarded_path, headers={"X-Gen2-Viewer-Scan": discarded_ticket}).status_code == 404
        assert scan.request("GET", pinned, headers={"X-Gen2-Viewer-Scan": ticket}).json() == continued.json()
        call(client, "GET", f"{entry_history}&revision_id={committed}", 404)
        assert call(client, "GET", entry_history, 200).json()["rows"] == []
        catalog = call(client, "GET", publications, 200).json()
        assert catalog["rows"] == [
            {"revision_id": early["revision_id"], "season_index": 0, "week": 3},
            {"revision_id": week2, "season_index": 0, "week": 2},
            {"revision_id": opening, "season_index": 0, "week": 1},
        ]
        assert call(client, "GET", ranking, 200).json() == {**early_ranking, "revision_id": restored}
        assert call(client, "GET", f"{viewer}?revision_id={early['revision_id']}", 200).json() == early
        assert call(client, "GET", f"{tour}/saved-revisions/{committed}/sport-history?kind=entry-editions",
                    200).json()["rows"] == [row]
    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", viewer, 200).json() == clean
        call(client, "GET", f"{viewer}?revision_id={committed}", 404)
    if os.environ.get("SQUASH_MANAGED_BROWSER") == "1":
        before_browser = _saved_bytes(root)
        script = Path(__file__).resolve().parents[2] / "web/scripts/gen2-managed-ranking-continuation-browser.mjs"
        gesture = subprocess.run(
            ["node", str(script), scan.base_url, restarted_scan.base_url, run["run_id"], early["revision_id"], opening],
            text=True, stdout=subprocess.PIPE, check=True, timeout=100,
        )
        assert json.loads(gesture.stdout) == {"canonicalOlder": True, "restart": True, "writes": 0}
        assert _saved_bytes(root) == before_browser


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit real local Chromium smoke")
def test_chromium_viewer_catalog_link_scope_and_historical_pages_are_read_only(tmp_path):
    root = tmp_path / "owned"
    run, tour, first, latest, _, _ = build_case(root, web=True)
    before = _saved_bytes(root)
    with serve_managed(root, web=True) as (client, base, _):
        script = Path(__file__).resolve().parents[2] / "web/scripts/gen2-managed-viewer-entries-browser.mjs"
        completed = subprocess.run(["node", str(script), base, run["run_id"], first, latest],
                                   text=True, stdout=subprocess.PIPE, check=True, timeout=100)
        assert json.loads(completed.stdout) == {"latest": latest, "historic": first, "writes": 0}
        assert _saved_bytes(root) == before
        assert call(client, "GET", tour, 200).json()["saved_head_revision_id"] == latest


@pytest.mark.smoke
def test_actual_ranking_is_paginated_and_never_uses_future_awards(tmp_path):
    root = tmp_path / "owned"
    run, tour, first, before_matches, _, _ = build_case(root)
    with serve_managed(root) as (client, base, _):
        pending = invoke(base, run, before_matches, budget=30, target=9,
                         flags=("--execute-reviewed",), expected=2)
        assert pending["reason"] == "result_confirmation_required"
        delayed = pending["edition_id"]
        score_url = f"/viewer/gen2/runs/{run['run_id']}/edition-scores?edition_id={delayed}"
        before_confirmation = pending["saved_head"]
        early_score = call(client, "GET", score_url, 200).json()
        assert early_score["confirmed"] is False and early_score["rows"] == []

        current = call(client, "GET", tour, 200)
        confirm = command_for(current.json(), ("confirm-result", delayed, {}, None), 231, pending["ordinal"])
        review = call(client, "POST", tour + "/preview", 200, data=confirm, snapshot=current.headers[TOKEN]).json()
        executed = call(client, "POST", tour + "/execute", 201, snapshot=current.headers[TOKEN], data={
            "command": confirm, "expected_preview_fingerprint": review["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        draft = call(client, "GET", tour, 200).json()
        assert not draft["saved"] and call(client, "GET", score_url, 200).json() == early_score
        confirmed = call(client, "POST", tour + "/save", 201, data=save_request(draft),
                         snapshot=executed.headers[TOKEN]).json()["saved_revision"]["revision_id"]
        assert call(client, "GET", score_url, 200).json()["confirmed"] is True

        complete = invoke(base, run, confirmed, budget=30, target=9,
                          flags=("--execute-reviewed", "--confirm-results"))
        assert complete["reason"] == "target_reached"
        latest = complete["saved_head"]
    route = f"/viewer/gen2/runs/{run['run_id']}/ranking"
    before = _saved_bytes(root)
    with serve_managed(root) as (client, _, __):
        public = call(client, "GET", route, 200)
        saved = public.json()
        assert public.headers["cache-control"] == "no-store" and TOKEN not in public.headers
        assert set(saved) == {"schema_version", "run_id", "viewer_branch_id", "revision_id",
                              "ranking_week", "offset", "next_offset", "total_rows", "rows"}
        assert saved["revision_id"] == latest and saved["viewer_branch_id"] == run["branch_id"]
        assert saved["ranking_week"] == {"season_index": 0, "week": 10}
        assert any(row["points"] > 0 for row in saved["rows"])
        assert all(set(row) == {"rank", "player_id", "display_name", "points"} for row in saved["rows"])
        authority = call(client, "GET", f"{tour}/saved-revisions/{latest}/ranking", 200).json()
        assert authority["rows"] == saved["rows"]
        viewer = route.removesuffix("/ranking")
        entry = viewer + "/entry-history"
        scores = call(client, "GET", f"{score_url}&revision_id={latest}", 200).json()
        assert scores["confirmed"] and scores["edition_id"] == delayed and scores["revision_id"] == latest
        assert scores["viewer_branch_id"] == run["branch_id"]
        assert len(scores["rows"]) == scores["total_rows"] == 6 and scores["next_offset"] is None
        admin = call(client, "GET", f"{tour}/saved-revisions/{latest}/sport-history?kind=matches&edition_id={delayed}",
                     200).json()
        for row, proof in zip(scores["rows"], admin["rows"], strict=True):
            detail, = call(client, "GET", f"{tour}/saved-revisions/{latest}/match-details?match_id={proof['match_id']}",
                           200).json()["matches"]
            assert set(row) == {"season_index", "week", "slot", "player_a_id", "player_b_id",
                                "winner_player_id", "player_a_name", "player_b_name", "games_a", "games_b", "retired"}
            assert row["games_a"] == detail["sets_a"] and row["games_b"] == detail["sets_b"]
            assert row["slot"] == proof["slot"] and row["week"] == detail["week"]
            assert row["winner_player_id"] == proof["winner_player_id"] and not row["retired"]
        assert call(client, "GET", f"{score_url}&revision_id={before_confirmation}", 200).json() == early_score
        part = call(client, "GET", f"{score_url}&revision_id={latest}&offset=1&limit=1", 200).json()
        assert part["rows"] == scores["rows"][1:2] and part["next_offset"] == 2
        call(client, "GET", f"{score_url}&limit=9", 422)
        a = call(client, "GET", f"{entry}?edition_id={A}&limit=1", 200).json()
        link, = a["rows"]
        assert link["week"] == 5 and link["slot"] == 2 and a["revision_id"] == latest
        assert set(link) == {"revision_id", "season_index", "week", "slot"}
        cursor_a = a["next_before_revision_id"]
        a2 = call(client, "GET", f"{entry}?edition_id={A}&revision_id={latest}&before_revision_id={cursor_a}&limit=1",
                  200).json()
        assert a2["rows"] != a["rows"]
        for selected in a["rows"] + a2["rows"]:
            details = call(client, "GET", f"{viewer}/entries?edition_id={A}&revision_id={selected['revision_id']}",
                           200).json()
            assert details["publication"] == {key: selected[key] for key in ("season_index", "week", "slot")} | {
                "draw_outcome": None,
            }
            assert all(set(row) == {"player_id", "display_name", "origin", "status"} for row in details["rows"])
        b = call(client, "GET", f"{entry}?edition_id=synthetic-portfolio-b&limit=1", 200).json()
        assert b["rows"][0]["week"] == 6 and b["rows"][0]["slot"] == 2
        shared = call(client, "GET",
                      f"{entry}?edition_id=synthetic-portfolio-b&revision_id={latest}&before_revision_id={cursor_a}",
                      200).json()
        assert shared["rows"][0]["week"] == 5 and shared["rows"][0]["slot"] == 1
        call(client, "GET", f"{entry}?edition_id=synthetic-portfolio-b&revision_id={latest}&before_revision_id={first}",
             404)  # A had already published; B's first publication is W4.
        call(client, "GET", f"{entry}?edition_id={A}&before_revision_id={cursor_a}", 422)
        publications = route + "-history"
        listing = call(client, "GET", f"{publications}?limit=2", 200).json()
        assert listing["revision_id"] == latest
        assert listing["rows"] == [
            {"revision_id": latest, "season_index": 0, "week": 10},
            {"revision_id": before_matches, "season_index": 0, "week": 9},
        ]
        cursor = listing["next_before_revision_id"]
        pinned = call(client, "GET", f"{publications}?revision_id={latest}&before_revision_id={cursor}&limit=2",
                      200).json()
        assert [row["week"] for row in pinned["rows"]] == [8, 7] and not pinned["history_limited"]
        for row in listing["rows"] + pinned["rows"]:
            verified = call(client, "GET", f"{route}?revision_id={row['revision_id']}", 200).json()
            assert verified["ranking_week"] == {key: row[key] for key in ("season_index", "week")}
        call(client, "GET", f"{publications}?before_revision_id={cursor}", 422)
        call(client, "GET", f"{publications}?revision_id={first}&before_revision_id={cursor}", 404)
        call(client, "GET", f"{publications}?revision_id={latest}&before_revision_id={first}", 404)
        early = call(client, "GET", f"{route}?revision_id={first}", 200).json()
        assert early["ranking_week"] == {"season_index": 0, "week": 3}
        assert not any(row["points"] > 0 for row in early["rows"])
        for i in range(2):
            pinned = call(client, "GET", f"{route}?revision_id={latest}&offset={i}&limit=1", 200).json()
            assert pinned["rows"] == saved["rows"][i:i+1]
            assert pinned["next_offset"] == i + 1
        assert _saved_bytes(root) == before

        restored_path = f"{tour}/saved-revisions/{before_confirmation}"
        view = call(client, "GET", tour, 200)
        review = call(client, "GET", restored_path + "/restore-preflight", 200).json()["review"]
        restored = call(client, "POST", restored_path + "/restore", 201, snapshot=view.headers[TOKEN], data={
            **review, "explicit_confirmation": True,
        }).json()["saved_revision"]["revision_id"]
        assert call(client, "GET", score_url, 200).json() == {**early_score, "revision_id": restored}
        call(client, "GET", f"{score_url}&revision_id={confirmed}", 404)
