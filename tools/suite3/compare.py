"""Measure exact preflight contracts over private real SQLite sources."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from xml.etree import ElementTree

output = Path(os.environ["RUNNER_TEMP"]) / "results"
output.mkdir(exist_ok=True)
target = "tests/api/test_gen2_internal.py"
env = dict(os.environ, GITHUB_EVENT_NAME="test_suite_preflight", PYTHONPATH="src:.", BETA_ENGINE_MATCH_WORKERS="0")
assert not any(k.startswith("GLOBAL_SLOT_") for k in env)
trees = {arm: subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=arm, text=True).strip()
         for arm in ("baseline", "candidate")}
print("PIN", trees, sys.version, flush=True)
cases = None
runs = []
for number, arm in enumerate(("baseline", "candidate", "candidate", "baseline")):
    tag = f"{number}-{arm}"
    junit = output / f"{tag}.xml"
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    subprocess.run([sys.executable, "-m", "pytest", "-o", "addopts=", "-v", "--maxfail=1",
                    "--durations=12", "--junitxml", str(junit), target], cwd=arm, check=True, env=env)
    wall = time.monotonic() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    costs = {}
    for case in ElementTree.parse(junit).iter("testcase"):
        key = case.get("classname") + "::" + case.get("name")
        assert key not in costs and not any(child.tag in ("error", "failure", "skipped") for child in case)
        costs[key] = float(case.get("time"))
    assert len(costs) == 4
    if cases is None:
        cases = sorted(costs)
    assert cases == sorted(costs)
    trial = {"arm": arm, "wall": wall, "cpu": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
             "passed": costs}
    runs.append(trial)
    print("TRIAL", json.dumps(trial), flush=True)
totals = {arm: sum(r["wall"] for r in runs if r["arm"] == arm) / 2 for arm in trees}
summary = {"sources": trees, "runs": runs, "seconds": totals,
           "delta_pct": (totals["candidate"] / totals["baseline"] - 1) * 100}
(output / "summary.json").write_text(json.dumps(summary, indent=2))
print("RESULT", json.dumps(summary), flush=True)
