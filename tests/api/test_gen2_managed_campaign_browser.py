"""Opt-in real managed Admin campaign acceptance."""

import json
import os
import subprocess

import pytest

from tests.api.test_gen2_managed_browser import PROJECT
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, route, serve_managed

pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance"),
]


def browser(base, phase):
    result = subprocess.run(
        ["node", str(PROJECT / "web/scripts/gen2-managed-browser.mjs"), base, phase],
        check=True, stdout=subprocess.PIPE, text=True, timeout=360,
    )
    return json.loads(result.stdout)


def test_managed_campaign_explicit_entries_shared_slots_and_restart(tmp_path):
    assert (PROJECT / "web/dist/index.html").is_file()
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        created = browser(base, "tour-campaign")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        state = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert state["saved"] and state["state"]["week"]["week"] == 10
        assert state["saved_head_revision_id"] == created["saved"]
        for week in (4, 8):
            evidence = [state["edition_evidence"][f"synthetic-reviewed-w{week:02d}-{suffix}"] for suffix in ("a", "b")]
            assert all(len(item["matches"]) == 6 and item["results"] for item in evidence)
            fields = [
                {m[key] for m in item["matches"] for key in ("player_a_id", "player_b_id")}
                for item in evidence
            ]
            assert not fields[0] & fields[1]
    with serve_managed(root, web=True) as (_, base, _):
        reopened = browser(base, "tour-campaign-reopen")
    assert created == {**reopened, "writes": created["writes"]}
    assert created["writes"] and not reopened["writes"]
    (database,) = root.rglob("career.sqlite")
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == created["saved"]
