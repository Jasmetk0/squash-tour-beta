"""Paired composed early-FAX optimization benchmark on independent generated careers.

Run A and B on one runner, with matching build/runtime settings. No existing
career is read. Weekly Saved heads and final ranking/ledger identity must match;
published output contains only measured numeric aggregates.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

PLAYERS, SEED = 1040, 2030001
ACTIONS = {"transition", "season-transition"}


def child(out, target):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.tournaments import inspection_inputs as inputs

    original = bench._exec_and_save
    original_digest = inputs.match_digest
    weekly = []
    active = False
    metrics = {"calls": 0, "hits": 0}

    def digest(row):
        result = original_digest(row)
        if active:
            metrics["calls"] += 1
            metrics["hits"] += result is not None
        return result

    def measured(rt, action, command_id, **kwargs):
        nonlocal active
        if action not in ACTIONS:
            return original(rt, action, command_id, **kwargs)
        if active:
            raise RuntimeError("Nested transition")
        week = rt.cp.week
        start = time.perf_counter()
        active = True
        try:
            result = original(rt, action, command_id, **kwargs)
        finally:
            active = False
        weekly.append({
            "ordinal": week.ordinal, "season": week.season_index, "action": action,
            "head_id": rt.head_id, "head_root": rt.head_root,
            "wall_s": time.perf_counter() - start,
        })
        return result

    with patch.object(bench, "_exec_and_save", measured), patch.object(inputs, "match_digest", digest):
        report = bench.run_benchmark(
            players=PLAYERS, seed=SEED, planned_seasons=2,
            target_ordinal=target, verify_reopen_restore=True, verbose=False)
    if [row["ordinal"] for row in weekly] != list(range(target)):
        raise RuntimeError("One Saved transition per ordinal was not observed")
    if len({r["head_id"] for r in weekly}) != len(weekly):
        raise RuntimeError("Missing new Saved revision for a transition")
    if not metrics["calls"]:
        raise RuntimeError("No award digest calls observed in a transition")
    if report["serialization"].get("fallback", 0) or not report["serialization"].get("calls"):
        raise RuntimeError("Compiled writer evidence unavailable")
    if report["totals"]["cold_reopen_s"] <= 0 or report["totals"]["audit_checkpoint_s"] <= 0:
        raise RuntimeError("Reopen/audit was not exercised")
    c = report["config"]
    if (c["players"], c["seed"], c["planned_seasons"], c["target_ordinal"], c["cpp_canonical"]) != (
            PLAYERS, SEED, 2, target, "on"):
        raise RuntimeError("Unexpected benchmark inputs")
    if target == 122:
        counts = report["sporting_counts"]
        actual = tuple(counts[k] for k in (
            "ordinary_editions_confirmed", "ordinary_editions_drawn",
            "finals_editions_confirmed", "finals_editions_drawn"))
        if actual != (75, 75, 1, 1):
            raise RuntimeError(f"First sporting season incomplete: {actual}")
        restore = report["integrity"]["restore_check"]
        if not restore or restore["restore_s"] <= 0:
            raise RuntimeError("Full season lacks exercised Restore")
    with out.open("x", encoding="utf-8") as file:
        json.dump({"report": report, "weekly": weekly, "guards": metrics}, file)


def leg(root, sha, variant, parent, target):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if actual != sha:
        raise RuntimeError("Unexpected tested revision")
    with tempfile.TemporaryDirectory(prefix=f"transition-{variant}-", dir=parent) as folder:
        result = Path(folder) / "private.json"
        log = Path(folder) / "private.log"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root / "src") + os.pathsep + str(root)
        print(f"Starting {variant} with {PLAYERS} players and target {target}", flush=True)
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "child", str(result), str(target)],
                cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
                timeout=120*60, check=False)
        if proc.returncode:
            # Print the error type/trace, not raw benchmark identities or data.
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            raise RuntimeError(f"Leg {variant} failed: {proc.returncode}; "
                               + (lines[-1][:350] if lines else "no diagnostic"))
        data = json.loads(result.read_text(encoding="utf-8"))
    report, weekly, guards = (data[key] for key in ("report", "weekly", "guards"))
    integrity = dict(report["integrity"])
    restore = integrity.get("restore_check")
    if restore:
        integrity["restore_check"] = {k:v for k,v in restore.items() if not k.endswith("_s")}
    identity = {
        "config": report["config"],
        "weekly": [{k:v for k,v in row.items() if k != "wall_s"} for row in weekly],
        "counts": report["sporting_counts"], "head": integrity,
        "finals": report["finals_reservations"], "digest": report["saved_state_digest"],
    }
    metrics = {
        "variant": variant, "tested_sha": sha,
        "s0_transitions_s": sum(r["wall_s"] for r in weekly if r["season"] == 0),
        "s1_transitions_s": sum(r["wall_s"] for r in weekly if r["season"] == 1),
        "s1_week_wall_s": sum(r["wall_s"] for r in report["weeks"] if r["season"] == 1),
        **{f"s1_{name}": sum(r[name] for r in report["weeks"] if r["season"] == 1)
           for name in ("entry_s", "draw_s", "slot_s", "confirm_s")},
        "restore_s": restore["restore_s"] if restore else None,
        "total_wall_s": report["totals"]["total_wall_s"],
        "peak_rss_mib": report["totals"]["peak_rss_mb"],
        "reopen_s": report["totals"]["cold_reopen_s"],
        "checkpoint_audit_s": report["totals"]["audit_checkpoint_s"],
        "guard_calls": guards["calls"], "guard_hits": guards["hits"],
        "transition_count": len(weekly), "sporting_counts": report["sporting_counts"],
    }
    print("Completed " + variant + ": " + json.dumps(metrics, sort_keys=True), flush=True)
    return identity, metrics


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]), int(sys.argv[3]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--base-sha", required=True)
    p.add_argument("--candidate-sha", required=True)
    p.add_argument("--target", type=int, choices=(70, 122), required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    parent = Path(os.environ["RUNNER_TEMP"])
    legs = []
    try:
        a, ma = leg(args.base.resolve(), args.base_sha, "A", parent, args.target)
        legs.append(ma)
        b, mb = leg(args.candidate.resolve(), args.candidate_sha, "B", parent, args.target)
        legs.append(mb)
        if a != b:
            raise RuntimeError("Exact Saved parity failed: " + ", ".join(k for k in a if a[k] != b[k]))
        if ma["guard_hits"] != 0 or mb["guard_hits"] <= 0:
            raise RuntimeError("Publication guard not distinctly exercised by candidate")
        comparison = {}
        for k in ("s0_transitions_s", "s1_transitions_s", "s1_week_wall_s",
                  "s1_entry_s", "s1_draw_s", "s1_slot_s", "s1_confirm_s",
                  "total_wall_s", "peak_rss_mib", "reopen_s", "checkpoint_audit_s",
                  "restore_s"):
            if ma[k] is None or mb[k] is None:
                continue
            if ma[k] <= 0:
                raise RuntimeError(f"No measured baseline for {k}")
            comparison[k] = {"baseline": ma[k], "candidate": mb[k],
                             "change_pct": (mb[k] / ma[k] - 1) * 100}
        report = {"status": "completed", "target_ordinal": args.target, "exact_weekly_saved_parity": True,
                  "legs": legs, "comparison": comparison,
                  "timing_scope": "one same-runner A/B pair, no cProfile; minimal guard counter instrumentation"}
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("COMPOSED_EARLY_AB_RESULT " + json.dumps(report, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps({"status": "failed", "error_type": type(exc).__name__,
                                           "legs": legs}, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
