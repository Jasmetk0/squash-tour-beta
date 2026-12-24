"""Smoke tests for the whole-pipeline Gen II L5 scalability harness."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from tools.bench_gen2_scale_pipeline import ScaleConfig, main, run_pipeline

pytestmark = pytest.mark.pr_critical

EXPECTED_PHASES = (
    "sporting",
    "ranking",
    "matches",
    "canonical_records",
    "l5store_write",
    "l5store_cold_reopen",
)


def _smoke_config() -> ScaleConfig:
    return ScaleConfig(players=32, weeks=3, matches_per_week=2)


def test_scale_pipeline_is_deterministic_and_roundtrips_cleanly() -> None:
    config = _smoke_config()
    first = run_pipeline(config)
    second = run_pipeline(config)

    assert first["sha256"] == second["sha256"]
    assert len(first["sha256"]) == 64
    assert first["roundtrip_exact_match"] is True
    assert second["roundtrip_exact_match"] is True


def test_scale_pipeline_reports_complete_positive_metrics() -> None:
    config = _smoke_config()
    report = run_pipeline(config)

    assert report["config"] == {
        "players": 32,
        "weeks": 3,
        "matches_per_week": 2,
        "total_matches": 6,
    }
    assert report["revision_count"] == 3
    assert report["blob_count"] == 12
    assert report["total_wall_ms"] > 0.0
    assert report["peak_tracemalloc_bytes"] > 0

    phases = report["phases"]
    assert tuple(phases.keys()) == EXPECTED_PHASES
    for name in EXPECTED_PHASES:
        assert phases[name]["wall_ms"] > 0.0
        assert phases[name]["peak_bytes"] > 0

    sizes = report["store_sizes"]
    assert sizes["db_bytes_post_ckpt"] > 0
    assert sizes["wal_bytes_post_ckpt"] == 0
    counters = report["writer_counters"]
    assert counters["blobs_written"] == 12
    assert counters["headers_read"] == 3
    assert report["stream_share"]["visited"] > 0


def test_scale_pipeline_cli_json_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--players", "32", "--weeks", "2", "--matches-per-week", "1", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["roundtrip_exact_match"] is True
    assert payload["revision_count"] == 2
    assert payload["config"]["total_matches"] == 2
