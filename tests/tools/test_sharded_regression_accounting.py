"""The sharded regression must account for every test by identity, not by a total."""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools.diagnostics.check_test_partition import main, problems

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = """
import pytest

@pytest.mark.parametrize("n", range(3))
def test_plain(n):
    pass

def test_subtests(subtests):
    for n in range(4):
        with subtests.test(n=n):
            assert n != BAD

def test_skipped():
    pytest.skip("not here")

@pytest.mark.long_season
def test_long():
    raise AssertionError("never selected")
"""


def run_shards(directory, *, bad=-1, shards=2):
    for name in "abcd":
        (directory / f"test_{name}.py").write_text(SAMPLE.replace("BAD", str(bad if name == "a" else -1)))
    for shard in range(shards):
        target = directory / f"partition-{shard}"
        target.mkdir()
        env = {**os.environ, "PYTHONPATH": str(ROOT / "tools/diagnostics"), "NIGHT_SHARDS": str(shards),
               "NIGHT_SHARD": str(shard), "NIGHT_MANIFEST": str(target / "partition.json")}
        subprocess.run([sys.executable, "-m", "pytest", "-p", "overnight_test_partition_20261222", "-q",
                        "-p", "no:cacheprovider", "--rootdir", str(directory), str(directory)],
                       env=env, cwd=directory, capture_output=True, timeout=120, check=False)
    return [json.loads((directory / f"partition-{shard}/partition.json").read_text()) for shard in range(shards)]


def test_complete_run_counts_subtests_once(tmp_path, capsys):
    manifests = run_shards(tmp_path)
    assert problems(manifests) == [] and main(tmp_path) == 0
    assert "COLLECTED 20 EXECUTED 20 {'passed': 16, 'skipped': 4} PROBLEMS 0" in capsys.readouterr().out


def test_failed_subtest_is_reported_under_its_test(tmp_path):
    found = problems(run_shards(tmp_path, bad=2))
    assert found == ["Failed: test_a.py::test_subtests"] and main(tmp_path) == 1


@pytest.fixture(scope="module")
def complete(tmp_path_factory):
    return run_shards(tmp_path_factory.mktemp("shards"))


@pytest.mark.parametrize("damage, message", [
    (lambda m: m.pop(), "Shards present"),
    (lambda m: m[0]["results"].popitem(), "Not executed"),
    (lambda m: m[0].pop("results"), "Not executed"),
    (lambda m: m[1]["selected_ids"].append(m[0]["selected_ids"][0]), "Selected 2 times"),
    (lambda m: m[0]["selected_ids"].pop(), "were collected"),
    (lambda m: m[0]["results"].update(other="passed"), "Executed outside its shard"),
    (lambda m: m[0].update(all_digest="0"), "collected different tests"),
])
def test_incomplete_evidence_is_rejected(complete, damage, message):
    manifests = copy.deepcopy(complete)
    damage(manifests)
    assert any(message in line for line in problems(manifests))


def test_no_evidence_is_rejected(tmp_path):
    assert main(tmp_path) == 1
