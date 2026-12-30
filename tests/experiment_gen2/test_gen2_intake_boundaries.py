"""L5 W1 regression harness. Direct execution runs the full strict matrix."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _run(directory, width, operation):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(PYTHONPATH=str(ROOT / "src"), BETA_ENGINE_MATCH_WORKERS="0", SQUASH_GEN2_NATIVE="0",
               PYTHONHASHSEED="0" if operation == "create" else "13")
    return subprocess.check_output(
        [sys.executable, "-m", "tests.support.gen2_intake_check", operation, str(directory), str(width)],
        cwd=ROOT, env=env, text=True, timeout=180,
    ).strip()


def _round_trip(directory, width):
    root = _run(directory, width, "create")
    report = json.loads(_run(directory, width, "exercise"))
    assert report["opening"] == root
    assert report["omitted"] == []
    return report


@pytest.mark.parametrize("width, births", [
    (1, [11, 10]), (2, [5, 5, 5]), (4, [2, 3, 1, 3, 3]),
    (52, [3, 6]), (61, [3, 4]),
])
def test_opening_and_successor_birthdays(tmp_path, width, births):
    result = _round_trip(tmp_path, width)
    assert result["verified_births"] == births


@pytest.mark.parametrize("width, players", [(52, 56), (61, 58)])
def test_every_save_through_second_season_opening(tmp_path, width, players):
    assert int(_run(tmp_path, width, "rollover")) == players


def test_empty_opening_preserves_sparse_horizon(tmp_path):
    result = _round_trip(tmp_path, 80)
    assert result["signed"] == 2 and result["verified_births"] == [0, 0]


if __name__ == "__main__":
    failed = []
    for case in (1, 2, 4, 52, 61, 80):
        with TemporaryDirectory() as temp:
            try:
                print(case, _round_trip(Path(temp), case), flush=True)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, AssertionError) as error:
                print(case, error, file=sys.stderr)
                failed.append(case)
    if failed:
        raise SystemExit(f"Failed opening calendar widths: {failed}")
