#!/usr/bin/env python3
"""EXPERIMENT Gen II-L3: Full Simulation crash/restart determinism.

    experiment_gen2_fullsim_crash.py BASE.l2 WORKDIR [--weeks 2] [point:skip ...]

Runs the same task on disposable copies of BASE: once uninterrupted, then once
per crash point (``point:skip`` = hard ``os._exit`` at the (skip+1)-th time the
point is reached), resuming each crashed run with the identical command until
it ends. Every run must end with the identical checkpoint/Tour fingerprints,
HEAD revision, ledger root and original production Saved content hash.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POINTS = ["fullsim_after_pending:3", "fullsim_after_child_execute:1", "save_after_entries:4",
                  "fullsim_after_child_execute:4"]


def run_once(base, work, name, weeks, crash=None):
    store = Path(work) / f"{name}.l2"
    log = Path(work) / f"{name}.jsonl"
    shutil.copyfile(base, store)
    log.unlink(missing_ok=True)
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    attempts = []
    for attempt in range(6):
        run_env = dict(env)
        if crash and attempt == 0:
            point, skip = crash.split(":")
            run_env.update(G2_CRASH=point, G2_CRASH_SKIP=skip)
        proc = subprocess.run([sys.executable, str(ROOT / "scripts/experiment_gen2_fullsim.py"), "run", str(store),
                               "--log", str(log), "--task", "fs-crash", "--weeks", str(weeks), "--content-hash"],
                              env=run_env, capture_output=True, text=True)
        attempts.append(proc.returncode)
        if proc.returncode == 0:
            break
        if proc.returncode != 91:
            raise SystemExit(f"{name}: unexpected failure\n{proc.stderr[-3000:]}")
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    final = next(r for r in reversed(rows) if r.get("op") == "final")
    opens = [r.get("recovery") for r in rows if r.get("op") == "open"]
    return {"attempts": attempts, "recoveries": opens, "children": next(
        r["children"] for r in reversed(rows) if r.get("op") == "end"),
        **{k: final[k] for k in ("checkpoint_fingerprint", "tour_fingerprint", "head", "head_root", "content_hash")}}


def main():
    base, work = sys.argv[1], sys.argv[2]
    weeks = int(sys.argv[sys.argv.index("--weeks") + 1]) if "--weeks" in sys.argv else 2
    points = [a for a in sys.argv[3:] if ":" in a] or DEFAULT_POINTS
    Path(work).mkdir(parents=True, exist_ok=True)
    reference = run_once(base, work, "reference", weeks)
    report = {"reference": reference, "crashes": []}
    keys = ("checkpoint_fingerprint", "tour_fingerprint", "head", "head_root", "content_hash", "children")
    for index, crash in enumerate(points):
        result = run_once(base, work, f"crash{index}", weeks, crash)
        result["crash"] = crash
        result["crashed"] = 91 in result["attempts"]
        result["equal"] = all(result[k] == reference[k] for k in keys)
        report["crashes"].append(result)
    report["ok"] = all(c["equal"] and c["crashed"] for c in report["crashes"])
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
