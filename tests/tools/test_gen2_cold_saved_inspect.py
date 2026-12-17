"""One real read-only Admin profile on an owned generated Save."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from tests.support.gen2_native import NativeScenario

PROJECT = Path(__file__).resolve().parents[2]


def test_profile_exact_generated_saved_copy_and_refuse_wrong_digest(tmp_path):
    career = NativeScenario().create(tmp_path / "source.sqlite")
    with career.serve() as tour:
        tour.step("transition", "cold-profile-w2")
        view = tour.save()
    with career.sqlite() as db:
        head, root = db.execute("SELECT head_revision_id,head_root FROM l5_branches").fetchone()
    assert head == view["saved_head_revision_id"]
    expected = hashlib.sha256(career.database.read_bytes()).hexdigest()
    cmd = [sys.executable, "-m", "tools.gen2_controlled_bench.cold_saved_inspect",
           "--synthetic", str(career.database), "--run-id", career.run,
           "--branch-id", career.source, "--saved-head", head, "--saved-root", root]
    refused = subprocess.run([*cmd, "--sha256", "0" * 64], check=False, capture_output=True,
                             text=True, cwd=PROJECT, timeout=30)
    assert refused.returncode != 0 and not refused.stdout
    checked = subprocess.run([*cmd, "--sha256", expected, "--profile"], check=True, capture_output=True,
                             text=True, cwd=PROJECT, timeout=45)
    row = json.loads(checked.stdout)
    assert row["mode"] == "profiled" and row["status"] == 200 and row["revisions"] == 2
    assert row["checked_sha256"] == expected and row["saved_head"] == head
    assert row["tour_fingerprint"] == view["tour_fingerprint"]
    assert row["checkpoint_fingerprint"] == view["checkpoint_fingerprint"]
    assert row["cold_get"]["largest_project_cumulative"]
    assert row["startup"]["largest_project_cumulative"]
    assert hashlib.sha256(career.database.read_bytes()).hexdigest() == expected
