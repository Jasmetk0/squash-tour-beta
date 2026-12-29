"""One private copy, actual branch reads and no reliance on a compiled module."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools.gen2_perf_lab import admin_cycles


def test_cycles_refuse_unusable_count_and_links(tmp_path):
    source = tmp_path / "source.sqlite"
    with pytest.raises(ValueError, match="two"):
        admin_cycles.run(source, 1)
    reference = tmp_path / "alias"
    try:
        reference.symlink_to(source)
    except OSError:
        pytest.skip("Symlink creation unavailable")
    with pytest.raises(ValueError, match="regular"):
        admin_cycles.run(reference, 2)


def test_drift_in_a_later_projection_is_reported(monkeypatch):
    visits = []

    async def activate(path, run, branch, expected, refs):
        visits.append(branch)
        return {"inspection": len(visits)}, {}

    monkeypatch.setattr(admin_cycles, "_activate", activate)
    with pytest.raises(ValueError, match="changed"):
        asyncio.run(admin_cycles._series(None, "run", {"b": None, "a": None}, 3, {}))
    assert visits == ["a", "b", "a"]


def test_legacy_activation_keeps_input_and_checks_the_same_view(tmp_path):
    from tests.experiment_gen2.test_gen2_legacy_saved_rng import _fixture

    expected, raw = _fixture("checkpoint.v1")
    path = tmp_path / "source.sqlite"
    path.write_bytes(raw)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(
        SQUASH_GEN2_PROFILE="off",
        SQUASH_GEN2_CPP_CANONICAL="off",
        PYTHONHASHSEED="0",
        BETA_ENGINE_MATCH_WORKERS="0",
    )
    out = subprocess.check_output(
        [sys.executable, "-m", "tools.gen2_perf_lab.admin_cycles", str(path), "--count", "2"],
        env=env, cwd=Path(__file__).resolve().parents[2], timeout=120,
    )
    report = json.loads(out)
    assert path.read_bytes() == raw
    assert report["source_sha256"] == expected["sqlite_sha256"]
    assert report["run_id"] == expected["owner"]["run"]
    assert report["environment"]["binary"] is None
    branch = expected["owner"]["source"]
    assert report["identities"][branch]["head"][0] == "draw"
    assert report["identities"][branch]["writer"] is None
    assert [r["branch"] for r in report["cycles"]] == [branch, branch]
    for metric in ("wall_ns", "cpu_ns"):
        for record in report["cycles"]:
            total = sum(record[name][metric] for name in ("open", "inspect", "close"))
            assert 0 < total <= record["with_checks"][metric] <= report["series"][metric]
    live = report["after_gc"]["live"]
    assert all(value == 0 for key, value in live.items() if key != "app")
