"""Run one clean checkout in its own PID and preserve phase reports and resource counters."""
import hashlib
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import time
from importlib.metadata import distributions
from pathlib import Path

MODULES = [
    "tests/api/test_calendar_followup_eight_knockout_flow.py",
    "tests/api/test_calendar_followup_scored_knockout_flow.py",
]
PYTEST = """
from pathlib import Path
import sys
from tools.pytest_telemetry import PytestTelemetry
t = PytestTelemetry(Path(sys.argv[1]), partition=0, partitions=1, audit=False)
raise SystemExit(t.run(["-q", "-s", *sys.argv[2:]], plugins=[]))
"""


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


if __name__ == "__main__":
    output = Path(sys.argv[1]).absolute()
    tests = sys.argv[2:] or MODULES
    before = git("rev-parse", "HEAD")
    assert not git("status", "--porcelain")
    assert shutil.disk_usage(".").free > 3 * 1024**3
    output.mkdir()
    temp = output / "tmp"
    temp.mkdir()
    env = dict(os.environ, TMPDIR=str(temp), PYTHONPATH="src:.", PYTHONHASHSEED="0")
    assert not any(key.startswith(("BETA_ENGINE_", "PYTEST_")) for key in env)
    details = {
        "commit": before, "tree": git("rev-parse", "HEAD^{tree}"), "targets": tests,
        "affinity": sorted(os.sched_getaffinity(0)), "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version, "platform": platform.platform(),
        "installed": sorted(f'{d.name}=={d.version}' for d in distributions()),
        "lock_sha256": hashlib.sha256(Path(".github/requirements/fast-ci-linux.lock.txt").read_bytes()).hexdigest(),
    }
    (output / "machine.json").write_text(json.dumps(details, indent=2) + "\n")
    with (output / "pytest.log").open("w") as stream:
        start = time.perf_counter()
        proc = subprocess.Popen(
            [sys.executable, "-c", PYTEST, str(output), *tests],
            env=env, stdout=stream, stderr=subprocess.STDOUT,
        )
        _, status, usage = os.wait4(proc.pid, 0)
        elapsed = time.perf_counter() - start
        proc.returncode = os.waitstatus_to_exitcode(status)
    resources = {
        "wall_s": elapsed, "user_s": usage.ru_utime, "sys_s": usage.ru_stime,
        "maxrss_kib": usage.ru_maxrss,
        "inblock": usage.ru_inblock, "oublock": usage.ru_oublock,
        "exit_code": proc.returncode,
        "clean_checkout": before == git("rev-parse", "HEAD") and not git("status", "--porcelain"),
    }
    (output / "metrics.json").write_text(json.dumps(resources, indent=2) + "\n")
    print(output.name, resources, flush=True)
    assert resources["clean_checkout"]
    raise SystemExit(proc.returncode)
