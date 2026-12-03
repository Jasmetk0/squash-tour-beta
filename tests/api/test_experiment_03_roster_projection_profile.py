"""Experiment 03: one short authenticated roster-projection diagnostic."""
import json
import os
from pathlib import Path
import sys

import pytest

from tests.api.test_experiment_03_health_stream_native_ab import BASE, DRIVER, git, run, sha

pytestmark = pytest.mark.smoke  # Completed diagnostic; explicit reproduction only.
ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "scripts/experiment_03_roster_profile.py"


def test_experiment03_roster_projection_profile(tmp_path, capsys):
    assert git(ROOT, "cat-file", "-t", BASE) == "commit"
    checkout = tmp_path / "baseline"
    git(ROOT, "worktree", "add", "--detach", str(checkout), BASE)
    try:
        env = {**os.environ,
               "PYTHONPATH": f"{checkout / 'src'}{os.pathsep}{checkout}",
               "PYTHONHASHSEED": "0",
               "BETA_ENGINE_NEW_RUN_SAVED_STORAGE": "saved_v2"}
        fixture_dir = tmp_path / "fixture"
        run(checkout, [sys.executable, "-B", DRIVER, "prepare",
                       "--out", str(fixture_dir), "--players", "8",
                       "--width", "8", "--seasons", "2",
                       "--born-per-week", "1", "--edition-size", "4",
                       "--editions", "1", "--stop-season", "0",
                       "--stop-week", "6"], env=env)
        fixture = fixture_dir / "week-00-06.db"
        input_sha = sha(fixture)
        plain, profiled = tmp_path / "plain", tmp_path / "profiled"
        run(checkout, [sys.executable, "-B", DRIVER, "stage",
                       "--input", str(fixture), "--root", str(plain),
                       "--repeat", "1"], env=env)
        output = run(checkout, [sys.executable, "-B", str(PROFILE),
                                "--input", str(fixture), "--root", str(profiled),
                                "--repeat", "1"], env=env)
        records = [line for line in output.splitlines()
                   if line.startswith("EXPERIMENT03_ROSTER_PROFILE ")]
        assert len(records) == 1, output[-8000:]
        profile = json.loads(records[0].split(" ", 1)[1])
        a = json.loads((plain / "stage.json").read_text())
        b = json.loads((profiled / "stage.json").read_text())
        for key in ("preview_fingerprint", "preview_body_sha256",
                    "successor_checkpoint_fingerprint"):
            assert a[key] == b[key]
        for stage in (a, b):
            assert stage["metadata"]["git_sha"] == BASE
            assert stage["metadata"]["input_sha256"] == input_sha
        assert sha(fixture) == input_sha
        assert profile["counts"]["prepare"]["calls"] > 0
        assert profile["counts"]["prepare"]["cpu_ns"] > 0
        assert profile["counts"]["prepare"]["exact_v13_calls"] > 0
        with capsys.disabled():
            print("EXPERIMENT03_ROSTER_STAGE " + json.dumps({
                "plain": a, "profiled": b, "profile": profile,
                "exact_output_equal": True, "input_sha256": input_sha,
            }, sort_keys=True), flush=True)
    finally:
        git(ROOT, "worktree", "remove", "--force", str(checkout))
