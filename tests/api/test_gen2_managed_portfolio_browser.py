"""Opt-in browser proof of managing an explicitly created native Entry portfolio."""

import os

import pytest

from tests.api.test_gen2_managed_campaign_browser import browser
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, played_evidence, route, serve_managed


pytestmark = [pytest.mark.smoke,
              pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance")]


def test_play_two_portfolio_editions_in_managed_admin(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        played = browser(base, "tour-entry-portfolio-create")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert run["profile_id"] == "synthetic-w52-entry-portfolio-v1"
        assert played["writes"] > 2
        tour = route(run, "calendar-tour")
        saved = call(client, "GET", tour, 200).json()
        assert saved["saved"] and saved["state"]["week"]["week"] == 10
        assert saved["saved_head_revision_id"] == played["saved"]
        totals = {}
        for edition_id, last_q_slot in (("synthetic-portfolio-a", 2), ("synthetic-portfolio-b", 6)):
            evidence = played_evidence(client, tour, saved, edition_id)
            assert len(evidence["matches"]) == 6 and all(row["rally_count"] for row in evidence["matches"])
            assert len(evidence["results"]) == 7
            qualified = next(row for row in evidence["matches"] if row["slot"] == last_q_slot)
            assert any(row["slot"] > last_q_slot and qualified["winner_player_id"] in (row["player_a_id"], row["player_b_id"])
                       for row in evidence["matches"])
            for row in evidence["results"]:
                player = row["player_id"]
                totals[player] = totals.get(player, 0) + row["main_points"] + row["qualification_points"]
        assert {row["player_id"]: row["points"] for row in saved["state"]["rankings"][-1]["rows"] if row["points"]} == {
            player: points for player, points in totals.items() if points
        }
    with serve_managed(root, web=True) as (_, base, _):
        cold = browser(base, "tour-entry-portfolio-reopen")
    assert played == {**cold, "writes": played["writes"]} and played["writes"] and not cold["writes"]
    (database,) = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert replay["anchor"] == "not-used" and replay["head"] == played["saved"]
