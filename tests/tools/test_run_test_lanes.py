"""The lane runner may only decide where a test runs, never whether it runs."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools.diagnostics.check_test_partition import problems
from tools.run_test_lanes import (
    MemoryWatch,
    assign,
    by_file,
    checked_paths,
    estimate,
    lanes_of_runners,
    largest_first,
    measured_files,
    measured_peaks,
    tree_mib,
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


def test_runners_share_all_lanes_and_large_files_do_not_meet():
    plan = [[f"tests/test_{lane}.py"] for lane in range(12)]
    # Without measured memory the longest lanes start on different runners.
    assert lanes_of_runners(plan, {}, 4) == [[0, 4, 8], [1, 5, 9], [2, 6, 10], [3, 7, 11]]
    peaks = {"tests/test_1.py": 7000, "tests/test_5.py": 5000, "tests/test_9.py": 4000, "tests/test_2.py": 3000}
    owned = lanes_of_runners(plan, peaks, 4)
    assert sorted(lane for lanes in owned for lane in lanes) == list(range(12))
    assert all(len(lanes) == 3 and len({1, 5, 9, 2} & set(lanes)) == 1 for lanes in owned)


def test_a_large_file_is_the_first_one_of_its_lane():
    assert largest_first(["a.py", "b.py", "c.py", "d.py"], {"c.py": 9000, "d.py": 10000}) == [
        "d.py", "c.py", "a.py", "b.py"]


def test_memory_of_a_lane_includes_its_descendants():
    child = "import subprocess, sys; print(flush=True); sys.stdin.read()"
    code = f"import subprocess, sys; block = bytearray(64 << 20); subprocess.run([sys.executable, '-c', {child!r}])"
    with subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        process.stdout.readline()
        whole = tree_mib([process.pid])[process.pid]
        process.stdin.close()
    assert whole >= 64 + 5
    assert tree_mib([process.pid]) == {process.pid: 0}


def test_the_job_log_names_what_runs_before_a_runner_can_be_lost(tmp_path, capsys):
    folder = tmp_path / "lane-4"
    folder.mkdir()
    (folder / "current").write_text("tests/test_large.py")
    watch = MemoryWatch(seconds=0.01, report_seconds=0.0)
    watch.lanes[os.getpid()] = folder
    watch.start()
    while not watch.total:
        watch.ended.wait(0.01)
    watch.ended.wait(0.2)
    watch.ended.set()
    watch.join()
    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith("TEST_LANE_MEMORY ")
    name, size = json.loads(line.split(" ", 1)[1])["mib"]["lane-4"]
    assert name == "tests/test_large.py" and size > 0


def test_only_paths_of_this_checkout_are_accepted(tmp_path):
    assert checked_paths(["tests", "tests/../tests/test_smoke.py"]) == ["tests", "tests/test_smoke.py"]
    for name in ("--deselect=tests/", "-x", str(tmp_path), "../", "tests/no_such_file.py"):
        with pytest.raises(SystemExit, match="Not a path of this checkout"):
            checked_paths([name])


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
    assert len(list(tmp_path.rglob("peak_mib.json"))) == 2


def test_only_large_files_are_kept_as_memory_estimates(tmp_path):
    for lane, peaks in enumerate([{"a.py": 9000, "b.py": 4400}, {"a.py": 9100, "c.py": 6000}]):
        (tmp_path / f"{lane}.json").write_text(json.dumps(peaks))
    assert measured_peaks(sorted(tmp_path.iterdir())) == {"a.py": 9100, "c.py": 6000}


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


@pytest.mark.parametrize("ignored", [False, True])
@pytest.mark.parametrize("writes", [False, True])
def test_a_test_that_writes_into_the_checkout_is_named(tmp_path, writes, ignored):
    repository = tmp_path / "repository"
    repository.mkdir()
    (repository / "test_a.py").write_text(
        f"def test_a():\n    if {writes}:\n        open('shared.json', 'w').close()\n")
    (repository / "test_b.py").write_text("def test_b():\n    pass\n")
    subprocess.run(["git", "init", "-q"], cwd=repository, check=True)
    (repository / ".gitignore").write_text("*.json\n" if ignored else "")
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
    entry = "!! shared.json" if ignored else "?? shared.json"
    assert changes == ([f"CHECKOUT CHANGED while this lane ran test_a.py: ['{entry}']"] if writes else [])
    assert json.loads((tmp_path / "partition.json").read_text())["results"].keys() == set(selected)
