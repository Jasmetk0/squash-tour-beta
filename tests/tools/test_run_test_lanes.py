"""The lane runner may only decide where a test runs, never whether it runs."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools.diagnostics.check_test_partition import problems
from tools.run_test_lanes import (
    assign,
    by_file,
    estimate,
    lanes_of_runner,
    measured_files,
)

ROOT = Path(__file__).resolve().parents[2]
SMALL = ("tests/test_smoke.py", "tests/domain/test_match_result_outcome_integrity.py")


def test_every_file_has_exactly_one_lane_whatever_the_measurements_say():
    nodes = [f"tests/test_{n}.py::test_{k}" for n in range(40) for k in range(n % 5 + 1)]
    files = by_file(nodes)
    for weights in ({}, {"tests/test_3.py": 900, "tests/test_gone.py": 5, "tests/test_4.py": 0}):
        plan, load = assign(estimate(files, weights), 6)
        assert sorted(name for lane in plan for name in lane) == sorted(files)
        assert all(plan) and all(value > 0 for value in load)
    # The longest file does not get company while other lanes are shorter.
    plan, _ = assign(estimate(files, {"tests/test_3.py": 900}), 6)
    assert ["tests/test_3.py"] in plan


def test_runners_share_all_lanes_without_overlap():
    owned = [lane for runner in range(4) for lane in lanes_of_runner(runner, 4, 3)]
    assert sorted(owned) == list(range(12))


def run(folder, runner, *extra):
    environment = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    environment.pop("GITHUB_EVENT_NAME", None)
    environment["PYTHONPATH"] = os.pathsep.join((str(ROOT / "src"), str(ROOT)))
    return subprocess.run(
        [sys.executable, "tools/run_test_lanes.py", "--runner", str(runner), "--runners", "2", "--lanes", "1",
         "--output", str(folder / str(runner)), *extra, *SMALL],
        cwd=ROOT, env=environment, capture_output=True, text=True, timeout=300, check=False)


def test_real_lanes_together_execute_the_complete_collection_once(tmp_path):
    for runner in (0, 1):
        result = run(tmp_path, runner)
        assert result.returncode == 0, result.stdout + result.stderr
    manifests = [json.loads(path.read_text()) for path in sorted(tmp_path.rglob("partition.json"))]
    assert len(manifests) == 2
    assert problems(manifests) == []
    # One missing lane, or one test without an outcome, is not a complete run.
    assert problems(manifests[:1])
    manifests[0]["results"].popitem()
    assert problems(manifests)
    seconds = measured_files(sorted(tmp_path.rglob("regression.xml")))
    assert set(seconds) == set(SMALL)


def test_a_lane_that_loses_a_test_fails(tmp_path):
    result = run(tmp_path, 0, "--pytest-arg=--deselect=tests/")
    assert result.returncode == 1
    assert "differs from the complete collection" in result.stdout
    assert not list(tmp_path.rglob("partition.json"))


@pytest.mark.parametrize("arguments", [["--runner", "2", "--runners", "2"], ["--lanes", "0"]])
def test_an_impossible_lane_is_refused(arguments, tmp_path):
    result = subprocess.run([sys.executable, "tools/run_test_lanes.py", "--output", str(tmp_path / "x"), *arguments],
                            cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 2
    assert not (tmp_path / "x").exists()


@pytest.mark.parametrize("writes", [False, True])
def test_a_test_that_writes_into_the_checkout_is_named(tmp_path, writes):
    repository = tmp_path / "repository"
    repository.mkdir()
    (repository / "test_a.py").write_text(
        f"def test_a():\n    if {writes}:\n        open('shared.json', 'w').close()\n")
    (repository / "test_b.py").write_text("def test_b():\n    pass\n")
    subprocess.run(["git", "init", "-q"], cwd=repository, check=True)
    selected = ["test_a.py::test_a", "test_b.py::test_b"]
    expected = tmp_path / "expected.json"
    expected.write_text(json.dumps(
        {"all": 2, "all_digest": "", "shard": 0, "shards": 1, "expected": selected}))
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "tools.test_lanes_plugin", "-p", "no:cacheprovider"],
        cwd=repository, capture_output=True, text=True, timeout=60, check=False,
        env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1",
             "TEST_LANES_EXPECTED": str(expected), "TEST_LANES_MANIFEST": str(tmp_path / "partition.json")})
    assert result.returncode == int(writes), result.stdout + result.stderr
    changes = [line for line in result.stdout.splitlines() if "CHECKOUT CHANGED" in line]
    assert changes == (["CHECKOUT CHANGED while this lane ran test_a.py: ['?? shared.json']"] if writes else [])
    assert json.loads((tmp_path / "partition.json").read_text())["results"].keys() == set(selected)
