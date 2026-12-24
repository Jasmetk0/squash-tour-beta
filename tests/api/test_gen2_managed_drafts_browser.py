"""Opt-in real Chromium acceptance for incomplete private Edition Drafts."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, played_evidence, route, serve_managed

PROJECT = Path(__file__).resolve().parents[2]


def _browser(base, run, phase, *args):
    complete = subprocess.run(
        ["node", str(PROJECT / "web/scripts/gen2-managed-drafts-browser.mjs"), base,
         run["run_id"], run["branch_id"], phase, *args],
        check=True, stdout=subprocess.PIPE, text=True, timeout=100,
    )
    return json.loads(complete.stdout)


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit real local Chromium smoke")
def test_incomplete_managed_edition_remains_private_and_saved_after_browser_restart(tmp_path):
    assert (PROJECT / "web/dist/index.html").is_file(), "Build the real Admin before running this smoke"
    root = tmp_path / "owned"
    with serve_managed(root, web=True) as (client, base, _):
        run = create(client, "Internal managed Draft", "synthetic-w52-w4-v1", "draft-book")
        tour = route(run, "calendar-tour")
        opening = call(client, "GET", tour, 200).json()
        assert _browser(base, run, "edit") == {"writes": 3}
        signed = call(client, "GET", tour, 200).json()
        assert signed["saved"] and signed["state"]["editions"] == []
        assert signed["saved_head_revision_id"] != opening["saved_head_revision_id"]
        assert signed["tour_fingerprint"] == opening["tour_fingerprint"]
        draft = call(client, "GET", tour + "/edition-drafts", 200).json()["saved"][0]
        assert draft["public_stage"] == "hidden"
        assert set(draft["blocked_operations"]) == {"schedule", "announce", "entries", "draw", "simulate"}
        assert draft["draft"]["qualification_slots"] == [1, 2]
        (database,) = root.rglob("career.sqlite")
    with serve_managed(root, web=True) as (client, base, _):
        assert _browser(base, run, "reopen") == {"writes": 0}
        assert call(client, "GET", tour + "/edition-drafts", 200).json()["saved"] == [draft]
        other = create(client, "Separate Draft career", "synthetic-w52-w4-v1", "draft-book-isolation")
        assert _browser(base, other, "empty") == {"writes": 0}
        assert _browser(base, run, "advance") == {"writes": 3}
        advanced = call(client, "GET", tour, 200).json()
        assert advanced["saved"] and advanced["state"]["week"]["week"] == 2
        assert call(client, "GET", tour + "/edition-drafts", 200).json()["saved"][0]["draft"] == draft["draft"]
        assert _browser(base, run, "restore", opening["saved_head_revision_id"]) == {"writes": 1}
        restored = call(client, "GET", tour, 200).json()
        assert restored["saved"] and restored["tour_fingerprint"] == opening["tour_fingerprint"]
        assert not call(client, "GET", tour + "/edition-drafts", 200).json()["saved"]
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == restored["saved_head_revision_id"] and audit["steps"] == 2
    with serve_managed(root, web=True) as (client, base, _):
        assert _browser(base, run, "empty") == {"writes": 0}


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit real local Chromium smoke")
@pytest.mark.parametrize("padded", [False, True], ids=("opening", "padded"))
def test_promoted_managed_draft_plays_qualifiers_main_and_publishes_official_points(tmp_path, padded):
    """Actual browser -> native command -> SQLite; default/other sources stay separate."""
    from tests.support.gen2_native import NativeCareer
    from tests.support.gen2_native_qmain import complete_match_hashes

    assert (PROJECT / "web/dist/index.html").is_file(), "Build the real Admin before running this smoke"
    root = tmp_path / "owned"
    edition = "synthetic-neutral-w52-padded" if padded else "synthetic-neutral-w52"
    profile = "synthetic-w52-padded-qmain-v1" if padded else "synthetic-w52-w4-v1"
    scenario = ("padded",) if padded else ()
    last_q = 2 if padded else 1
    with serve_managed(root, web=True) as (client, base, _):
        run = create(client, "Reviewed playable Draft", profile, "draft-promotion-browser")
        tour = route(run, "calendar-tour")
        assert _browser(base, run, "promote", *scenario) == {"writes": 24 if padded else 21}
        qualified = call(client, "GET", tour, 200).json()
        assert qualified["saved"] and qualified["next_slot"]["number"] == last_q + 1
        assert qualified["draft_promotion"]["state"] == "entered"
        assert sum(item["edition"]["edition_id"] == edition for item in qualified["state"]["editions"]) == 1
        assert any(
            item["target_week"]["week"] == 3 and edition in item["public_event"].get("announced_edition_ids", [])
            for item in qualified["state"]["transitions"]
        )
    with serve_managed(root, web=True) as (client, base, _):
        assert _browser(base, run, "promoted-reopen", *scenario) == {"writes": 0}
        cached = call(client, "GET", tour, 200).json()
        assert cached["saved_head_revision_id"] == qualified["saved_head_revision_id"]
        assert cached["checkpoint_fingerprint"] == qualified["checkpoint_fingerprint"]
        assert _browser(base, run, "promoted-main", *scenario) == {"writes": 15 if padded else 13}
        final = call(client, "GET", tour, 200).json()
        evidence = played_evidence(client, tour, final, edition)
        q_matches = [row for row in evidence["matches"] if row["slot"] == last_q]
        main_first_players = {row[side] for row in evidence["matches"] if row["slot"] > last_q
                              for side in ("player_a_id", "player_b_id")}
        assert len(q_matches) == (4 if padded else 2) and {row["winner_player_id"] for row in q_matches} <= main_first_players
        assert len(evidence["matches"]) == (20 if padded else 9) and all(row["rally_count"] for row in evidence["matches"])
        ranking = final["state"]["rankings"][-1]
        points = {row["player_id"]: row["qualification_points"] + row["main_points"] for row in evidence["results"]}
        assert ranking["week"]["week"] == 5
        assert all(row["points"] == points.get(row["player_id"], 0) for row in ranking["rows"])
    (database,) = root.rglob("career.sqlite")
    match_ids = [row["match_id"] for row in evidence["matches"]]
    records = complete_match_hashes(NativeCareer(database, run), final["saved_head_revision_id"], match_ids)
    assert set(records) == set(match_ids)
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == final["saved_head_revision_id"] and audit["steps"] == (14 if padded else 12)
