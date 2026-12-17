"""Opt-in real Chromium acceptance for incomplete private Edition Drafts."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed

PROJECT = Path(__file__).resolve().parents[2]


def _browser(base, run, phase):
    complete = subprocess.run(
        ["node", str(PROJECT / "web/scripts/gen2-managed-drafts-browser.mjs"), base,
         run["run_id"], run["branch_id"], phase],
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
    with serve_managed(root, web=True) as (client, base, _):
        assert _browser(base, run, "reopen") == {"writes": 0}
        assert call(client, "GET", tour + "/edition-drafts", 200).json()["saved"] == [draft]
    (database,) = root.rglob("career.sqlite")
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == signed["saved_head_revision_id"] and audit["steps"] == 1
