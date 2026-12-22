"""Early native FAX ABBA, isolated opt-in terminal projection reuse.

Exact all-command identity, real Preview/Execute/Save/reopen/audit/Restore.
With a single worker, parent RSS is comparable. Candidate may only be
promoted after measured gains and additional independent review.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench
from tools import measure_gen2_frozen_slot_absence_20261222 as reference
from tools.gen2_benchmark_runner import safe_probe, assess_runner

ROOT = Path(__file__).resolve().parents[1]
FLAG = "SQUASH_GEN2_COMPLETED_RESULT_REUSE"
SEASON_WEEKS = 61


def child(output):
    from beta_engine.domain.tournaments import calendar_tour, calendar_global_slots
    original = bench._exec_and_save
    original_result = calendar_global_slots.completed_canonical_result
    original_publication = calendar_tour._published_edition_results
    by_phase = defaultdict(lambda: dict(commands=0, wall_s=0.0, canonical_builds=0,
                                         canonical_build_s=0.0, publication_builds=0,
                                         publication_build_s=0.0))
    retained_peak = {"canonical_slot_result": 0, "published_edition_results": 0}
    active = None

    def counted(fn, prefix, *args, **kwargs):
        if active is None:
            return fn(*args, **kwargs)
        bucket = by_phase[active]
        bucket[prefix + "_builds"] += 1
        t = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            bucket[prefix + "_build_s"] += time.perf_counter() - t

    def measured(rt, action, command_id, **kwargs):
        nonlocal active
        assert active is None
        active = f"S{rt.cp.week.ordinal // SEASON_WEEKS}/{action}"
        bucket = by_phase[active]
        t = time.perf_counter()
        bucket["commands"] += 1
        try:
            return original(rt, action, command_id, **kwargs)
        finally:
            bucket["wall_s"] += time.perf_counter() - t
            active = None
            if rt._persist is not None:
                counts = {name: 0 for name in retained_peak}
                for key in rt._persist[1].get("composite", {}):
                    if key[0] in counts:
                        counts[key[0]] += 1
                for name, count in counts.items():
                    retained_peak[name] = max(retained_peak[name], count)

    with patch.object(bench, "_exec_and_save", measured), \
         patch.object(calendar_global_slots, "completed_canonical_result",
                      lambda *a, **k: counted(original_result, "canonical", *a, **k)), \
         patch.object(calendar_tour, "_published_edition_results",
                      lambda *a, **k: counted(original_publication, "publication", *a, **k)):
        reference.child(output)
    result = json.loads(output.read_text(encoding="utf-8"))
    metrics = result["metrics"]
    if sum(row["commands"] for row in by_phase.values()) != metrics["all_saved_commands"]:
        raise RuntimeError("Missing phase command measurements")
    if by_phase["S1/transition"]["commands"] != 5:
        raise RuntimeError("Expected five first-season transitions")
    active_flag = os.environ.get(FLAG) == "1"
    if not active_flag and not by_phase["S1/transition"]["publication_builds"]:
        raise RuntimeError("No baseline publication build measurements")
    if active_flag != bool(retained_peak["canonical_slot_result"]):
        raise RuntimeError("Opt-in did not exercise expected retained terminal values")
    if max(retained_peak.values()) > 64:
        raise RuntimeError("Retention limit exceeded")
    metrics["phases"] = dict(by_phase)
    metrics["retained_peak"] = retained_peak
    metrics["candidate_enabled"] = active_flag
    output.write_text(json.dumps(result), encoding="utf-8")


def leg(label, candidate, folder):
    raw, log = (folder / f"{label}-{suffix}" for suffix in ("private.json", "private.log"))
    before = safe_probe()
    env = os.environ.copy()
    env[FLAG] = "1" if candidate else "0"
    print(f"Starting {label} candidate={candidate}", flush=True)
    with log.open("x", encoding="utf-8") as stream:
        proc = subprocess.run([sys.executable, "-m", "tools.measure_gen2_terminal_projection_reuse",
                               "child", str(raw)], cwd=ROOT, env=env, stdout=stream,
                              stderr=subprocess.STDOUT, timeout=30*60, check=False)
    if proc.returncode:
        # Private logs can contain sporting data; only generic final diagnostics.
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        last = lines[-1] if lines else ""
        kind = last.split(":", 1)[0] if ":" in last else "unknown"
        if not kind.isidentifier():
            kind = "unknown"
        raise RuntimeError(f"{label} failed: exit {proc.returncode}, {kind}")
    data = json.loads(raw.read_text(encoding="utf-8"))
    cfg = data["identity"]["config"]
    m = data["metrics"]
    if (cfg["players"], cfg["seed"], cfg["planned_seasons"], cfg["target_ordinal"],
            cfg["slot_workers_requested"], m["sporting_counts"]["total_matches_played"],
            m["all_saved_commands"], m["candidate_enabled"]) != (1040, 2030001, 2, 66, "1", 458, 115, candidate):
        raise RuntimeError("Unexpected ABBA workload or mode")
    m.update(label=label, runner_before=before, runner_after=safe_probe())
    print("TERMINAL_LEG " + json.dumps(m, sort_keys=True), flush=True)
    return data


def comparison(legs):
    a = [r for r in legs if not r["candidate_enabled"]]
    b = [r for r in legs if r["candidate_enabled"]]
    def delta(fn):
        left, right = statistics.median(map(fn, a)), statistics.median(map(fn, b))
        return dict(baseline=left, candidate=right,
                    change_pct=(right/left-1)*100 if left else None)
    out = {k: delta(lambda row:row[k]) for k in ("season1_wall_s", "total_wall_s", "slot_commands_s",
                                                 "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")}
    for phase in ("S0/transition", "S1/transition", "S1/resolve-live-entry", "S1/next-slot", "S1/confirm-result"):
        if all(phase in r["phases"] for r in legs):
            out[phase] = {k:delta(lambda row:row["phases"][phase][k])
                          for k in ("wall_s", "canonical_builds", "canonical_build_s",
                                    "publication_builds", "publication_build_s")}
    return out


def measure(expected_sha, output):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual != expected_sha:
        raise RuntimeError("Unexpected experiment revision")
    with tempfile.TemporaryDirectory(prefix="gen2-terminal-abba-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        legs = [leg(label, enabled, Path(tmp)) for label, enabled in
                (("A1", False), ("B1", True), ("B2", True), ("A2", False))]
        if any(row["identity"] != legs[0]["identity"] for row in legs[1:]):
            raise RuntimeError("All-command identity parity failed")
    metrics = [row["metrics"] for row in legs]
    result = dict(status="completed_exact_identity", tested_sha=actual,
                  exact_all_command_saved_and_result_parity=True,
                  runner=assess_runner(metrics), legs=metrics, comparison=comparison(metrics),
                  interpretation="Same allocated runner ABBA; early S0 and five S1 weeks only, no full-season claim.")
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("TERMINAL_ABBA_RESULT " + json.dumps(result, sort_keys=True), flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected-sha", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    measure(args.expected_sha, args.output)


if __name__ == "__main__":
    main()
