"""Opt-in real Chromium through Managed Admin withdrawal, matches, restart and replay."""

import os

import pytest

from tests.api.test_gen2_managed_campaign_browser import browser
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, played_evidence, route, serve_managed

pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance"),
]


def test_managed_withdrawal_stays_in_draft_until_manual_save_and_survives_restart(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        result = browser(base, "tour-auto-withdraw")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        saved = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert saved["saved"] and saved["state"]["week"]["week"] == 8
        assert saved["saved_head_revision_id"] == result["saved"]
        assert "pre_draw_withdrawal_options" not in saved
        evidence = played_evidence(client, route(run, "calendar-tour"), saved, "synthetic-automatic-entry")
        assert len(evidence["matches"]) == 6 and all(item["rally_count"] for item in evidence["matches"])
        assert len(evidence["results"]) == 7
        assert result["withdrawn"] not in {row["player_id"] for row in evidence["results"]}
        assert all(result["withdrawn"] not in (m["player_a_id"], m["player_b_id"]) for m in evidence["matches"])
    with serve_managed(root, web=True) as (_, base, _):
        restarted = browser(base, "tour-auto-withdraw-reopen")
    assert restarted["saved"] == result["saved"] and restarted["result"] == result["result"]
    assert not restarted["writes"]
    (database,) = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert replay["anchor"] == "not-used" and replay["head"] == result["saved"]
    assert replay["steps"] == 17
