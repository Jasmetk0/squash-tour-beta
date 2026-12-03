"""Experiment 03: production Health DTO scaling, not a Saved history test.

No runtime changes or speed assertions. Fresh process for every measurement
to avoid inherited high-water RSS; both variants use the exact same fixture.
"""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys

import pytest

pytestmark = pytest.mark.smoke  # Completed experiment; explicit reproduction only.
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/experiment_03_health_history.py"


@pytest.mark.parametrize("weeks", [52, 120])
def test_experiment03_health_stream_production_model_scaling(weeks, capsys):
    env = {
        **os.environ,
        "PYTHONPATH": f"{ROOT / 'src'}{os.pathsep}{ROOT}",
        "PYTHONHASHSEED": "0",
    }
    rows = []
    for trial, order in enumerate((("base", "stream"), ("stream", "base"), ("base", "stream"))):
        for variant in order:
            proc = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "--players", "1040",
                 "--weeks", str(weeks), "--mode", "fresh", "--variant", variant],
                cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, timeout=60, check=False,
            )
            assert proc.returncode == 0, proc.stdout[-8000:]
            row = json.loads(proc.stdout.strip().splitlines()[-1])
            assert (row["variant"], row["weeks"], row["players"], row["mode"]) == (
                variant, weeks, 1040, "fresh")
            assert row["wall"] > 0 and row["cpu"] > 0
            assert row["rss"] >= row["rss_before"] > 0
            assert row["vmhwm_after_kib"] >= row["vmhwm_at_reset_kib"] > 0
            assert row["vmrss_at_reset_kib"] > 0
            assert row["vmhwm_at_reset_kib"] >= row["vmrss_at_reset_kib"]
            assert len(row["digest"]) == 64
            rows.append({**row, "trial": trial})
    assert len({row["digest"] for row in rows}) == 1
    medians = {
        variant: {
            field: statistics.median(row[field] for row in rows if row["variant"] == variant)
            for field in ("wall", "cpu", "rss", "rss_before", "vmhwm_at_reset_kib", "vmhwm_after_kib", "vmrss_at_reset_kib")
        }
        for variant in ("base", "stream")
    }
    with capsys.disabled():
        print("EXPERIMENT03_HEALTH_MODEL_SCALING " + json.dumps({
            "weeks": weeks, "players": 1040, "mode": "fresh",
            "timed_hashes": 30, "rows": rows, "medians": medians,
            "digest": rows[0]["digest"],
            "phase_peak_growth_kib": {
                v: statistics.median(r["vmhwm_after_kib"] - r["vmhwm_at_reset_kib"]
                                     for r in rows if r["variant"] == v)
                for v in ("base", "stream")
            },
        }, sort_keys=True), flush=True)
