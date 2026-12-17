"""Opt-in synthetic availability profile in the actual managed browser."""

import os

import pytest

from tests.api.test_gen2_managed_campaign_browser import browser
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, route, serve_managed

pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit real local Chromium smoke"),
]


def test_opt_in_profile_warns_at_cutoff_and_blocks_overlap_without_picking_a_tournament(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root, web=True) as (client, base, _):
        options = call(client, "GET", "/admin/gen2/capabilities", 200).json()["profiles"]
        assert options[0]["id"] == "manual-v1"
        assert options[-2]["id"] == "synthetic-w52-concrete-availability-v1"
        assert options[-1]["id"] == "synthetic-w52-entry-portfolio-v1"
        assert options[-2]["source_fingerprint"] != options[-1]["source_fingerprint"]
        browser_result = browser(base, "tour-entry-availability")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert run["profile_id"] == options[-2]["id"]
        tour = route(run, "calendar-tour")
        saved = call(client, "GET", tour, 200).json()
        assert saved["saved"] and saved["saved_head_revision_id"] == browser_result["saved"]
        assert saved["state"]["week"]["week"] == 9
        assert {row["draw_outcome"] for row in saved["entry_portfolio"]["edition_lists"]} == {"drawn"}
        assert saved["next_slot"]["conflicts"]
        assert not any(row["matches"] for row in saved["edition_evidence"].values())
    with serve_managed(root) as (client, _, _):
        cold = call(client, "GET", tour, 200).json()
        assert cold["saved_head_revision_id"] == browser_result["saved"]
        assert cold["next_slot"] == saved["next_slot"]
    (database,) = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert replay["anchor"] == "not-used" and replay["head"] == browser_result["saved"]
