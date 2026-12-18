"""Actual Managed CLI streams only exact Saved evidence, never previews or draft tokens."""

import json
import subprocess
import sys

import pytest

from tests.api.test_gen2_managed_auto_runner import SCRIPT
from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_auto_saved_receipt import read_receipt
from tools.gen2_managed_auto_runner import ManagedTour, Policy, run


@pytest.mark.smoke
def test_cli_exposes_verified_progress_without_changing_final_report_or_receipts(tmp_path):
    root, receipts = tmp_path / "owned", tmp_path / "receipts"
    receipts.mkdir(mode=0o700)
    with serve_managed(root) as (client, origin, _):
        career = create(client, "Monitored synthetic Tour", "synthetic-w52-auto-entry-v1", "runner-progress")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        exit_result = subprocess.run(
            [sys.executable, str(SCRIPT), origin, career["run_id"], career["branch_id"],
             "--target-ordinal", "1", "--max-steps", "4", "--seed", "231", "--execute-reviewed",
             "--expected-head", birth["saved_head_revision_id"], "--checkpoint-dir", str(receipts),
             "--progress-jsonl"], capture_output=True, text=True, timeout=100, check=False,
        )
        assert exit_result.returncode == 0, (exit_result.stdout, exit_result.stderr)
        report = json.loads(exit_result.stdout)
        progress = [json.loads(line) for line in exit_result.stderr.splitlines()]
        assert report["reason"] == "target_reached"
        assert len(progress) == len(report["steps"]) + 1
        assert progress[0]["saved_head"] == birth["saved_head_revision_id"]
        assert progress[-1]["saved_head"] == report["saved_head"]
        assert progress[-1]["saved_position"] == report["saved_position"]
        assert [row["signed_steps"] for row in progress] == list(range(len(progress)))
        assert [row["saved_head"] for row in progress[1:]] == [row["revision_id"] for row in report["steps"]]
        for row in progress:
            assert set(row) == {"schema_version", "event", "run_id", "branch_id", "saved_head", "saved_position",
                                "ordinal", "signed_steps"}
            assert row["schema_version"] == "managed-auto-progress.v1" and row["event"] == "clean_saved_position"
            receipt = read_receipt(receipts / f"saved-{row['saved_position']}.json")
            assert all(receipt[key] == row[key] for key in ("run_id", "branch_id", "saved_head", "ordinal"))
        assert call(client, "GET", url, 200).json()["saved_head_revision_id"] == report["saved_head"]


def test_lost_monitored_progress_channel_stops_at_clean_position_before_mutation(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, origin, _):
        career = create(client, "Progress stream disconnect", "synthetic-w52-auto-entry-v1", "progress-disconnect")
        url = route(career, "calendar-tour")
        original = call(client, "GET", url, 200).json()
        tour = ManagedTour(origin, career["run_id"], career["branch_id"])

        def unavailable(_event):
            raise BrokenPipeError

        result = run(tour, Policy(original["saved_head_revision_id"], 3, 5, 231, True), progress=unavailable)
        assert result["reason"] == "progress_stream_unavailable" and not result["steps"]
        assert result["saved_position"] and result["ordinal"] == 0
        assert call(client, "GET", url, 200).json() == original
