"""Compare exact native result-confirmation digest reuse on generated early FAX.

One A/B pair on the same runner. Capture every weekly and confirmation Saved
root and the confirmation result hash. No existing career is read.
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

PLAYERS, SEED, TARGET = 1040, 2030001, 70
BOUNDARIES = {"transition", "season-transition"}


def child(out):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.tournaments import inspection_inputs as inputs
    from beta_engine.domain.run_packages import canonical_hash

    original = bench._exec_and_save
    original_digest = inputs.match_digest
    weekly = []
    confirmed = []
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
        if action in BOUNDARIES:
            ordinal = rt.cp.week.ordinal
            result = original(rt, action, command_id, **kwargs)
            weekly.append((ordinal, rt.head_id, rt.head_root))
            return result
        if action != "confirm-result":
            return original(rt, action, command_id, **kwargs)
        if active:
            raise RuntimeError("Nested result confirmation")
        week = rt.cp.week
        start = time.perf_counter()
        active = True
        try:
            result = original(rt, action, command_id, **kwargs)
        finally:
            active = False
        elapsed = time.perf_counter() - start
        confirmed.append({
            "ordinal": week.ordinal, "season": week.season_index,
            "edition_id": kwargs["edition_id"], "head_id": rt.head_id,
            "head_root": rt.head_root, "result_hash": canonical_hash(result),
            "wall_s": elapsed,
        })
        return result

    with patch.object(bench, "_exec_and_save", measured), patch.object(inputs, "match_digest", digest):
        report = bench.run_benchmark(
            players=PLAYERS, seed=SEED, planned_seasons=2,
            target_ordinal=TARGET, verify_reopen_restore=True, verbose=False)
    if [row[0] for row in weekly] != list(range(TARGET)):
        raise RuntimeError("Incomplete Saved transition coverage")
    counts = report["sporting_counts"]
    expected = counts["ordinary_editions_confirmed"] + counts["finals_editions_confirmed"]
    if len(confirmed) != expected or not confirmed or not metrics["calls"]:
        raise RuntimeError("Missing exercised result confirmations or digest calls")
    if len({r["head_id"] for r in confirmed}) != len(confirmed):
        raise RuntimeError("Missing new Saved confirmation revision")
    if report["serialization"].get("fallback", 0) or not report["serialization"].get("calls"):
        raise RuntimeError("Missing native canonical encoding evidence")
    if report["totals"]["cold_reopen_s"] <= 0 or report["totals"]["audit_checkpoint_s"] <= 0:
        raise RuntimeError("Reopen/audit was not exercised")
    c = report["config"]
    if (c["players"], c["seed"], c["planned_seasons"], c["target_ordinal"], c["cpp_canonical"]) != (
            PLAYERS, SEED, 2, TARGET, "on"):
        raise RuntimeError("Unexpected benchmark inputs")
    with out.open("x", encoding="utf-8") as file:
        json.dump({"report": report, "weekly": weekly, "confirmed": confirmed, "guards": metrics}, file)


def leg(root, sha, variant, parent):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if actual != sha:
        raise RuntimeError("Unexpected measured revision")
    with tempfile.TemporaryDirectory(prefix=f"confirmation-{variant}-", dir=parent) as folder:
        result = Path(folder) / "private.json"
        log = Path(folder) / "private.log"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root / "src") + os.pathsep + str(root)
        print(f"Starting {variant} with {PLAYERS} players, target {TARGET}", flush=True)
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "child", str(result)],
                cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
                timeout=80*60, check=False)
        if proc.returncode:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            raise RuntimeError(f"Leg {variant} failed: {proc.returncode}; "
                               + (lines[-1][:350] if lines else "no diagnostic"))
        data = json.loads(result.read_text(encoding="utf-8"))
    report, weekly, confirmed, guards = (data[key] for key in ("report", "weekly", "confirmed", "guards"))
    identity = {
        "config": report["config"], "weekly": weekly,
        "confirmed": [{k:v for k,v in row.items() if k != "wall_s"} for row in confirmed],
        "counts": report["sporting_counts"], "head": report["integrity"],
        "finals": report["finals_reservations"], "digest": report["saved_state_digest"],
    }
    metrics = {
        "variant": variant, "tested_sha": sha,
        "confirmation_count": len(confirmed),
        "confirmation_s": sum(r["wall_s"] for r in confirmed),
        "s1_week_wall_s": sum(r["wall_s"] for r in report["weeks"] if r["season"] == 1),
        "total_wall_s": report["totals"]["total_wall_s"],
        "peak_rss_mib": report["totals"]["peak_rss_mb"],
        "reopen_s": report["totals"]["cold_reopen_s"],
        "checkpoint_audit_s": report["totals"]["audit_checkpoint_s"],
        "guard_calls": guards["calls"], "guard_hits": guards["hits"],
        "sporting_counts": report["sporting_counts"],
    }
    print("Completed " + variant + ": " + json.dumps(metrics, sort_keys=True), flush=True)
    return identity, metrics


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--base-sha", required=True)
    p.add_argument("--candidate-sha", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    parent = Path(os.environ["RUNNER_TEMP"])
    legs = []
    try:
        a, ma = leg(args.base.resolve(), args.base_sha, "A", parent)
        legs.append(ma)
        b, mb = leg(args.candidate.resolve(), args.candidate_sha, "B", parent)
        legs.append(mb)
        if a != b:
            raise RuntimeError("Exact Saved/confirmation parity failed: " + ", ".join(k for k in a if a[k] != b[k]))
        if ma["guard_hits"] != 0 or mb["guard_hits"] <= 0:
            raise RuntimeError("Confirmation guard not distinctly exercised by candidate")
        comparison = {}
        for k in ("confirmation_s", "s1_week_wall_s", "total_wall_s",
                  "peak_rss_mib", "reopen_s", "checkpoint_audit_s"):
            comparison[k] = {"baseline": ma[k], "candidate": mb[k],
                             "change_pct": (mb[k] / ma[k] - 1) * 100}
        report = {"status": "completed", "exact_weekly_saved_parity": True,
                  "exact_confirmation_result_parity": True, "legs": legs, "comparison": comparison,
                  "timing_scope": "single same-runner A/B with minimal digest counter instrumentation"}
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("CONFIRM_AB_RESULT " + json.dumps(report, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps({"status": "failed", "error_type": type(exc).__name__,
                                           "legs": legs}, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
