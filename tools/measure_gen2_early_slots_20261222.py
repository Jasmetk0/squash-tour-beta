"""Paired generated FAX measurements; keep individual IDs and DBs private."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

PLAYERS = 1040
SEED = 2030001
PLAN = 4
ROOT = Path(__file__).resolve()
COUNTS = ("ordinary_editions_drawn", "ordinary_editions_confirmed", "ordinary_matches_played",
          "finals_editions_drawn", "finals_editions_confirmed", "finals_matches_played",
          "persisted_matches_played")


def child():
    # Select the actual runtime before importing the service.
    from tools import bench_fax_v03_full_season as base
    base.configure_benchmark_runtime()
    from beta_engine.application import calendar_global_slot_service as service
    from tools import bench_fax_endurance as bench
    original = service.slot_inspection
    totals = {"calls": 0, "wall_s": 0.0, "cpu_s": 0.0, "scheduled_rows": 0}

    def measured(*args, **kwargs):
        start, cpu = time.perf_counter(), time.process_time()
        result = original(*args, **kwargs)
        totals["wall_s"] += time.perf_counter() - start
        totals["cpu_s"] += time.process_time() - cpu
        totals["calls"] += 1
        if result is not None:
            totals["scheduled_rows"] += len(result["matches"])
        return result

    out = Path(os.environ["INSPECTION_METRICS"])
    sys.argv = ["bench_fax_endurance", *sys.argv[2:]]
    with patch.object(service, "slot_inspection", measured):
        code = bench.main()
    out.write_text(json.dumps(totals), encoding="utf-8")
    return code


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run_leg(ref, root, target, private, label):
    with tempfile.TemporaryDirectory(prefix=f"generated-{label}-", dir=private) as d:
        folder = Path(d)
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root / "src") + os.pathsep + str(root)
        env["INSPECTION_METRICS"] = str(folder / "inspection.json")
        actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        if actual != ref:
            raise RuntimeError("Unexpected tested revision")
        args = [
            sys.executable, str(ROOT), "child", "run",
            "--label", "Early Slot Inspection exact A/B", "--leg", label,
            "--db", str(folder / "career.sqlite"),
            "--jsonl-out", str(folder / "weeks.jsonl"), "--json-out", str(folder / "report.json"),
            "--players", str(PLAYERS), "--seed", str(SEED), "--planned-seasons", str(PLAN),
            "--target-ordinal", str(target), "--min-mem-mb", "2048", "--min-disk-gb", "6",
            "--verify-reopen" if target == 122 else "--no-verify-reopen",
            "--verify-restore" if target == 122 else "--no-verify-restore",
        ]
        print(f"Starting {label}: {PLAYERS} players, target ordinal {target}", flush=True)
        with (folder / "private.log").open("x", encoding="utf-8") as log:
            proc = subprocess.run(args, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
                                  timeout=100 * 60, check=False)
        if proc.returncode:
            raise RuntimeError(f"Actual generated leg {label} failed, rc={proc.returncode}")
        a = read(folder / "report.json")
        m = read(folder / "inspection.json")
        rows = [json.loads(line) for line in (folder / "weeks.jsonl").read_text().splitlines()]
        c = a["config"]
        if (a["status"] != "completed" or a["weeks_observed"] != target
                or [row["ordinal"] for row in rows] != list(range(target))
                or (c["players"], c["seed"], c["planned_seasons"], c["target_ordinal"], c["cpp_canonical"])
                   != (PLAYERS, SEED, PLAN, target, "on")):
            raise RuntimeError("Incomplete or different sporting input")
        if (not a["native_cpp_writer"]["loaded"] or a["serialization"].get("fallback", 0)
                or a["serialization"].get("calls", 0) <= 0):
            raise RuntimeError("Native canonical evidence absent")
        if m["calls"] <= 0 or m["scheduled_rows"] <= 0 or m["wall_s"] <= 0:
            raise RuntimeError("Inspection instrumentation was not exercised")
        if target == 122:
            counts = a["sporting_counts"]
            if ((counts["ordinary_editions_confirmed"], counts["ordinary_editions_drawn"],
                 counts["finals_editions_confirmed"], counts["finals_editions_drawn"]) != (75,75,1,1)
                    or not a["integrity"]["restore_check"] or a["totals"]["cold_reopen_s"] <= 0
                    or a["totals"]["audit_checkpoint_s"] <= 0):
                raise RuntimeError("Incomplete S1 or lifecycle")
        week_fields = ("ordinal", "head_id", "head_root", "entries", "draws", "slots", "matches",
                       "rallies", "confirmed", "finals_admissions", "finals_draws",
                       "finals_matches", "finals_confirmed")
        identity = {
            "config": c, "weekly": [tuple(r[k] for k in week_fields) for r in rows],
            "counts": a["sporting_counts"], "finals": a["finals_reservations"],
            "digest": a["saved_state_digest"],
            "inspection_counts": (m["calls"], m["scheduled_rows"]),
            "head": tuple(a["integrity"][k] for k in ("final_head_id", "final_head_root",
                                                     "final_week", "final_ranking_fingerprint")),
        }
        restore = a["integrity"]["restore_check"]
        if restore:
            identity["restore"] = {k:v for k,v in restore.items() if not k.endswith("_s")}
        metrics = {
            "label": label, "tested_sha": ref, "observed_weeks": len(rows),
            "inspection": m,
            "s1_week_wall_s": sum(r["wall_s"] for r in rows if r["season"] == 1),
            "s1_slot_s": sum(r["slot_s"] for r in rows if r["season"] == 1),
            "s1_entry_s": sum(r["entry_s"] for r in rows if r["season"] == 1),
            "s1_draw_s": sum(r["draw_s"] for r in rows if r["season"] == 1),
            "total_wall_s": a["totals"]["total_wall_s"],
            "peak_rss_mib": a["totals"]["peak_rss_mb"],
            "cold_reopen_s": a["totals"]["cold_reopen_s"],
            "checkpoint_audit_s": a["totals"]["audit_checkpoint_s"],
            "restore_s": restore["restore_s"] if restore else None,
            "counts": {k:a["sporting_counts"][k] for k in COUNTS},
            "native_calls": a["serialization"]["calls"],
        }
        print("Completed " + label + ": " + json.dumps(metrics, sort_keys=True), flush=True)
        return metrics, identity


def series(args):
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    order = ("A", "B", "B", "A") if args.target == 70 else ("A", "B")
    metrics = []
    baseline = None
    private = Path(os.environ["RUNNER_TEMP"])
    try:
        for i, variant in enumerate(order, 1):
            root, ref = (args.base, args.base_sha) if variant == "A" else (args.candidate, args.candidate_sha)
            m, identity = run_leg(ref, root.resolve(), args.target, private, f"{variant}{i}")
            if baseline is None:
                baseline = identity
            elif identity != baseline:
                different = [k for k in baseline if baseline[k] != identity.get(k)]
                raise RuntimeError("Exact Saved/sporting parity failed in " + ", ".join(different))
            metrics.append(m)
            out.write_text(json.dumps({"status":"partial","target":args.target,"legs":metrics}, indent=2))
        comparison = {}
        for k in ("s1_week_wall_s", "s1_slot_s", "total_wall_s", "peak_rss_mib"):
            a = statistics.mean(m[k] for m in metrics if m["label"].startswith("A"))
            b = statistics.mean(m[k] for m in metrics if m["label"].startswith("B"))
            comparison[k] = {"baseline":a, "candidate":b, "change_pct":(b/a-1)*100}
        for k in ("wall_s","cpu_s"):
            a = statistics.mean(m["inspection"][k] for m in metrics if m["label"].startswith("A"))
            b = statistics.mean(m["inspection"][k] for m in metrics if m["label"].startswith("B"))
            comparison["inspection_"+k] = {"baseline":a,"candidate":b,"change_pct":(b/a-1)*100}
        report={"status":"completed","target":args.target,"exact_weekly_saved_parity":True,
                "legs":metrics,"comparison":comparison}
        out.write_text(json.dumps(report,indent=2))
        print("EARLY_SLOT_AB_RESULT " + json.dumps(report,sort_keys=True),flush=True)
        return 0
    except Exception as exc:
        # Keep the error type and completed numeric legs; never publish raw logs
        # or any Saved IDs. A failure is an actual failure, not a skipped pass.
        out.write_text(json.dumps({"status":"failed","target":args.target,"legs":metrics,
                                   "error_type":type(exc).__name__},indent=2))
        print(f"Paired evaluation failed: {type(exc).__name__}: {exc}",flush=True)
        return 2


if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1]=="child":
        raise SystemExit(child())
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--base-sha",required=True)
    p.add_argument("--candidate-sha",required=True)
    p.add_argument("--target",type=int,choices=(70,122),required=True)
    p.add_argument("--output",type=Path,required=True)
    raise SystemExit(series(p.parse_args()))
