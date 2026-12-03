"""Observe the unmodified production summary on actual validated DTOs."""
import json
import os
from pathlib import Path
import sys

import pytest

from tests.api.test_experiment_03_health_stream_native_ab import BASE, git, run

pytestmark = pytest.mark.smoke  # Completed diagnostic; explicit reproduction only.
ROOT = Path(__file__).resolve().parents[2]


def test_experiment03_native_summary_profile(tmp_path, capsys):
    assert git(ROOT, "cat-file", "-t", BASE) == "commit"
    checkout = tmp_path / "baseline"
    git(ROOT, "worktree", "add", "--detach", str(checkout), BASE)
    try:
        env = {**os.environ,
               "PYTHONPATH": f"{checkout / 'src'}{os.pathsep}{checkout}",
               "PYTHONHASHSEED": "0"}
        try:
            output = run(checkout, [sys.executable, "-B",
                         str(ROOT / "scripts/experiment_03_summary_profile.py")], env=env)
        except AssertionError as exc:
            pytest.fail(str(exc.args[0][-1]), pytrace=False)
        lines = [line for line in output.splitlines()
                 if line.startswith("EXPERIMENT03_SUMMARY_PROFILE ")]
        assert len(lines) == 1, output[-8000:]
        records = json.loads(lines[0].split(" ", 1)[1])
        assert len(records) == 6
        assert {(r["width"], r["scenario"]) for r in records} == {
            (w, s) for w in (52, 61, 80) for s in ("default", "recovery_only")}
        for row in records:
            assert row["players"] == 1040
            assert row["kernel_cpu_median_ns"] > 0
            assert row["summary_cpu_median_ns"] > 0
            assert row["timed_summaries"] == 100
            assert row["attribute_pair_comparisons"] == 57 * row["changed_rows"]
            if row["scenario"] == "recovery_only":
                assert row["changed_attributes"] == 0
        assert git(checkout, "rev-parse", "HEAD") == BASE
        assert not git(checkout, "status", "--porcelain", "--untracked-files=no")
        with capsys.disabled():
            print(lines[0], flush=True)
    finally:
        git(ROOT, "worktree", "remove", "--force", str(checkout))
