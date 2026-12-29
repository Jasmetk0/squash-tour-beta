"""Several critical partitions share a runner without sharing their evidence."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from tools import run_pr_critical_lanes as lanes
from tools.run_pr_critical_shard import RUNNER_LANES, write_matrix

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("count", range(1, 40))
def test_every_active_partition_belongs_to_exactly_one_runner(count):
    active = [index for index in range(count + 3) if index != 1][:count]
    groups = lanes.runner_groups(active, RUNNER_LANES)
    assert sorted(index for group in groups for index in group) == active
    assert all(1 <= len(group) <= RUNNER_LANES for group in groups)
    assert len(groups) == -(-count // RUNNER_LANES)


def test_the_audited_matrix_names_the_same_partitions_twice(tmp_path):
    output = tmp_path / "output"
    write_matrix(output, [5, 0, 3, 1, 9])
    values = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert json.loads(values["partitions"]) == [0, 2, 3, 4]
    assert sorted(index for group in json.loads(values["runners"]) for index in group) == [0, 2, 3, 4]


@pytest.mark.parametrize("text", ["[]", "{}", "1", "[0, 0]", "[-1]", "[true]", '["0"]', "null"])
def test_a_malformed_runner_plan_is_refused(text):
    with pytest.raises(ValueError):
        lanes.checked_partitions(text)


@pytest.mark.parametrize("failing", [None, 4, 7])
def test_one_failed_partition_fails_the_runner_and_keeps_every_log(tmp_path, failing):
    shard = tmp_path / "shard.py"
    shard.write_text(f"""
import os, pathlib, sys
arguments = dict(zip(sys.argv[1::2], sys.argv[2::2]))
partition = arguments["--partition"]
assert os.environ["CRITICAL_PARTITION"] == partition
folder = pathlib.Path(arguments["--telemetry-dir"])
folder.mkdir()
(folder / "summary.json").write_text(arguments["--collection-reference"])
print("ran partition", partition)
raise SystemExit(3 if partition == "{failing}" else 0)
""")
    result = subprocess.run(
        [sys.executable, "-c", f"""
import pathlib, sys
sys.path.insert(0, {str(ROOT / "tools")!r})
import run_pr_critical_lanes as lanes
lanes.SHARD = pathlib.Path({str(shard)!r})
raise SystemExit(lanes.main())
""", "--partitions", "[1, 4, 7]", "--telemetry-root", str(tmp_path / "out"), "--collection-reference", "audit"],
        capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == (0 if failing is None else 1), result.stderr
    for partition in (1, 4, 7):
        assert f"ran partition {partition}" in result.stdout
        assert (tmp_path / f"out/pytest-shard-{partition}/summary.json").read_text() == "audit"
    assert ("Failed critical partitions" in result.stdout) == (failing is not None)


def test_the_workflow_uploads_one_artifact_for_every_lane():
    jobs = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
    job = jobs["backend-critical-shards"]
    launch = next(step for step in job["steps"] if step.get("id") == "critical-tests")
    assert launch["run"].lstrip().startswith("exec python tools/run_pr_critical_lanes.py ")
    assert job["strategy"]["matrix"] == {
        "partitions": "${{ fromJSON(needs.backend-preflight.outputs.runners || '[[0]]') }}"}
    assert jobs["backend-preflight"]["outputs"]["runners"] == "${{ steps.critical-plan.outputs.runners }}"
    # The aggregate still checks every partition of the audited plan by itself.
    aggregate = next(step for step in jobs["backend-tests"]["steps"] if step.get("id") == "verify-matrix")
    assert aggregate["env"]["PARTITIONS"] == "${{ needs.backend-preflight.outputs.partitions }}"
    uploads = [step for step in job["steps"] if step.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == RUNNER_LANES
    for lane, step in enumerate(uploads):
        partition = f"${{{{ matrix.partitions[{lane}] }}}}"
        assert step["with"]["name"] == f"pytest-shard-{partition}-attempt-${{{{ github.run_attempt }}}}"
        assert step["with"]["path"] == f"${{{{ runner.temp }}}}/critical-telemetry/pytest-shard-{partition}/"
        assert step["with"]["if-no-files-found"] == "error"
        # Partition 0 is always the first of its runner, so an absent lane is null and not 0.
        assert (f"matrix.partitions[{lane}] != null" in step["if"]) == (lane > 0)


@pytest.mark.parametrize("interrupt_wait", [False, True])
def test_partial_launch_and_interrupted_wait_reap_children_before_logs(tmp_path, monkeypatch, interrupt_wait):
    finished = Mock()
    finished.poll.return_value = 0
    finished.wait.return_value = 0
    stalled = Mock()
    stalled.poll.return_value = None
    stalled.wait.side_effect = [subprocess.TimeoutExpired("shard", 3), -9]
    active = Mock()
    active.poll.return_value = None
    active.wait.return_value = -15
    processes = {1: finished, 4: stalled, 7: active}
    if interrupt_wait:
        finished.wait.side_effect = KeyboardInterrupt

    def launch(partition, telemetry, reference, log):
        if partition == 7 and not interrupt_wait:
            raise OSError("launch failed")
        log.write(str(partition).encode())
        return processes[partition]

    shown = []

    def observe(partition, path, code):
        stalled.kill.assert_called_once_with()
        assert stalled.wait.call_count == 2
        if interrupt_wait:
            active.wait.assert_called_once_with(timeout=3)
        assert path.read_text() == str(partition)
        shown.append((partition, code))
        return True

    monkeypatch.setattr(lanes, "start", launch)
    monkeypatch.setattr(lanes, "show_log", observe)
    with pytest.raises(KeyboardInterrupt if interrupt_wait else OSError):
        lanes.run_partitions([1, 4, 7], tmp_path, tmp_path / "audit")
    assert shown == [(index, "none") for index in ([1, 4, 7] if interrupt_wait else [1, 4])]
    finished.terminate.assert_not_called()
    stalled.terminate.assert_called_once_with()
    active.kill.assert_not_called()


def test_unreadable_partition_log_does_not_hide_later_output(tmp_path, capsys):
    assert not lanes.show_log(4, tmp_path / "missing", 1)
    log = tmp_path / "last"
    log.write_bytes(b"complete\xff")
    assert lanes.show_log(7, log, 0)
    captured = capsys.readouterr()
    assert "Cannot read partition 4 log" in captured.err
    assert "complete\ufffd" in captured.out
    assert captured.out.count("::endgroup::") == 2


@pytest.mark.skipif(os.name != "posix", reason="Requires POSIX SIGTERM delivery")
@pytest.mark.parametrize("when", ["launch", "wait"])
def test_sigterm_stops_started_partitions_and_prints_final_logs(tmp_path, when):
    shard = tmp_path / "shard.py"
    shard.write_text("""
import os
import pathlib
import signal
import sys
import time

arguments = dict(zip(sys.argv[1::2], sys.argv[2::2]))
partition = arguments["--partition"]
ready = pathlib.Path(arguments["--telemetry-dir"]).parent / ("ready-" + partition)
owner = os.getppid()

def terminate(signum, _frame):
    print("terminated " + partition, flush=True)
    raise SystemExit(128 + signum)

signal.signal(signal.SIGTERM, terminate)
print("started " + partition, flush=True)
ready.touch()
deadline = time.monotonic() + 15
while os.getppid() == owner and time.monotonic() < deadline:
    time.sleep(0.02)
raise SystemExit("test shard was not terminated by the launcher")
""", encoding="utf-8")
    out = tmp_path / "out"
    during_launch = when == "launch"
    launcher = [sys.executable, "-c", f"""
import os
import pathlib
import signal
import sys
import time
sys.path.insert(0, {str(ROOT / "tools")!r})
import run_pr_critical_lanes as lanes
lanes.SHARD = pathlib.Path({str(shard)!r})
original_start = lanes.start
original_wait = lanes.wait_partition

def start(partition, telemetry, reference, log):
    process = original_start(partition, telemetry, reference, log)
    ready = telemetry / f"ready-{{partition}}"
    deadline = time.monotonic() + 5
    while not ready.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    # Deliver the signal between Popen and the parent's cleanup registration.
    os.kill(os.getpid(), signal.SIGTERM)
    return process

def wait_partition(process, check_cancelled):
    (pathlib.Path({str(out)!r}) / "waiting").touch()
    return original_wait(process, check_cancelled)

if {during_launch}:
    lanes.start = start
else:
    lanes.wait_partition = wait_partition
raise SystemExit(lanes.main())
""", "--partitions", "[1, 4]", "--telemetry-root", str(out), "--collection-reference", "audit"]
    started = (1,) if during_launch else (1, 4)
    with subprocess.Popen(launcher, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        try:
            if when == "wait":
                deadline = time.monotonic() + 8
                markers = [out / "waiting", *(out / f"ready-{index}" for index in started)]
                while not all(marker.exists() for marker in markers):
                    assert process.poll() is None and time.monotonic() < deadline, "test shards did not start"
                    time.sleep(0.02)
                process.terminate()
            stdout, stderr = process.communicate(timeout=8)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=5)
    assert process.returncode == 128 + signal.SIGTERM, (stdout, stderr)
    for index in started:
        assert f"started {index}" in stdout and f"terminated {index}" in stdout
        assert (out / f"partition-{index}.log").read_text(encoding="utf-8").endswith(f"terminated {index}\n")
    if when == "launch":
        assert not (out / "partition-4.log").exists()
