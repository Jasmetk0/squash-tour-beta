"""Opt-in Linux witness of actual Managed CLI W52, receipts, and restart."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_auto_saved_receipt import read_receipt

SCRIPT = Path(__file__).resolve().parents[2] / "tools/gen2_managed_auto_runner.py"
EDITION_IDS = {"synthetic-portfolio-a", "synthetic-portfolio-b"}


def cli(base, career, receipts, *starting):
    args = [sys.executable, str(SCRIPT), base, career["run_id"], career["branch_id"],
            "--target-ordinal", "52", "--seed", "231", "--checkpoint-dir", str(receipts),
            "--execute-reviewed", "--confirm-results", *starting]
    completed = subprocess.run(args, check=True, capture_output=True, text=True, timeout=300)
    return json.loads(completed.stdout)


@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_SEASON_PROOF") != "1", reason="Explicit local full-season CLI witness")
def test_managed_cli_completes_synthetic_w52_from_a_clean_receipt(tmp_path):
    root, receipts = tmp_path / "owned", tmp_path / "receipts"
    receipts.mkdir(mode=0o700)
    with serve_managed(root) as (client, origin, _):
        career = create(client, "Native CLI overnight full W52", "synthetic-w52-entry-portfolio-v1", "night-cli-w52")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        first = cli(origin, career, receipts, "--expected-head", birth["saved_head_revision_id"], "--max-steps", "30")
        assert first["reason"] == "step_budget" and first["ordinal"] == 9
        assert sum(step["action"] == "next-slot" for step in first["steps"]) == 8
        checkpoint = receipts / f"saved-{first['saved_position']}.json"
        assert read_receipt(checkpoint)["saved_head"] == first["saved_head"]
    with serve_managed(root) as (client, origin, _):
        reached = cli(origin, career, receipts, "--resume-checkpoint", str(checkpoint), "--max-steps", "90")
        assert reached["reason"] == "target_reached" and reached["ordinal"] == 52
        assert reached["steps"][-1]["action"] == "season-transition"
        reached_receipt = read_receipt(receipts / f"saved-{reached['saved_position']}.json")
        assert reached_receipt["saved_head"] == reached["saved_head"]
    with serve_managed(root) as (client, _origin, _):
        view = call(client, "GET", url, 200).json()
        assert view["saved"] and view["saved_head_revision_id"] == reached["saved_head"]
        week = view["state"]["week"]
        assert (week["season_index"], week["week"]) == (1, 1)
        assert view["saved_completed_seasons"] == [0]
        assert set(view["edition_evidence"]) == EDITION_IDS
        assert all(len(evidence["matches"]) == 6 and len(evidence["results"]) == 7
                   for evidence in view["edition_evidence"].values())
    completed = first["steps"] + reached["steps"]
    assert len({step["revision_id"] for step in completed}) == len(completed)
    assert len(list(receipts.glob("saved-*.json"))) == len(completed) + 1
    database, = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", career["run_id"], "--branch", career["branch_id"])
    assert replay["anchor"] == "not-used" and replay["steps"] == len(completed) == 73
    assert replay["head"] == reached["saved_head"]
