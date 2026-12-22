"""Composed early Gen II FAX: same-source same-allocation ABBA through S1 W14.

The candidate enables both independently screened flags. Compare exact
Preview/Execute/Save outcome and every Saved root, cold open/audit, plus a
real Restore of the post-W7 ancestor on an isolated database copy.
Only aggregate evidence leaves per-leg temporary directories.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import closing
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
from tools.gen2_benchmark_runner import safe_probe, assess_runner
from tools.gen2_benchmark_memory import peak_rss_kib

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ("SQUASH_GEN2_COMPLETED_RESULT_REUSE", "SQUASH_GEN2_CPP_WEEK_COMPOSITION")
PLAYERS, SEED, TARGET = 1040, 2030001, 75
RESTORE_ORDINAL = 67  # after S1 W7, start of W8
MAX_RSS_MB = 8192


def child(output, db):
    bench.configure_benchmark_runtime()
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments import calendar_tour, calendar_global_slots
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.experiment_gen2.runtime_l2 import MAX_RETAINED_TERMINAL_PROJECTIONS
    from beta_engine.experiment_gen2.l5store import L5Store
    execute = bench._exec_and_save
    encode = L5Runtime._canonical_text
    build_result = calendar_global_slots.completed_canonical_result
    build_publication = calendar_tour._published_edition_results
    by_phase = defaultdict(lambda:dict(commands=0, wall_s=0.0, canonical_builds=0,
                                      canonical_s=0.0, publication_builds=0, publication_s=0.0,
                                      week_encodes=0, week_encode_wall_s=0.0, week_encode_cpu_s=0.0))
    active = None
    commands = []
    peak_retained = 0

    def counted(fn, prefix, *args, **kwargs):
        if active is None:
            return fn(*args, **kwargs)
        row = by_phase[active]
        started = time.perf_counter()
        row[prefix+"_builds"] += 1
        try:
            return fn(*args, **kwargs)
        finally:
            row[prefix+"_s"] += time.perf_counter() - started

    def measured_encode(rt, obj):
        if active is None or type(obj) is not CalendarNativeSportingWeek:
            return encode(rt, obj)
        row = by_phase[active]
        wall, cpu = time.perf_counter(), time.process_time()
        row["week_encodes"] += 1
        try:
            return encode(rt, obj)
        finally:
            row["week_encode_wall_s"] += time.perf_counter() - wall
            row["week_encode_cpu_s"] += time.process_time() - cpu

    def measured(rt, action, command_id, **kwargs):
        nonlocal active, peak_retained
        assert active is None
        ordinal = rt.cp.week.ordinal
        active = f"S{ordinal // 61}/{action}"
        bucket = by_phase[active]
        started = time.perf_counter()
        bucket["commands"] += 1
        try:
            result = execute(rt, action, command_id, **kwargs)
        finally:
            bucket["wall_s"] += time.perf_counter() - started
            active = None
        commands.append((ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result)))
        if rt._persist is not None:
            keys = rt._persist[1].get("composite", {})
            if any(k[0] != "canonical_slot_result" for k in keys):
                raise RuntimeError("Unexpected cross-step composite retention")
            peak_retained = max(peak_retained, len(keys))
        if peak_retained > MAX_RETAINED_TERMINAL_PROJECTIONS:
            raise RuntimeError("Terminal retention cap breached")
        if peak_rss_kib()/1024 > MAX_RSS_MB:
            raise RuntimeError("Private generated career exceeded benchmark memory guard")
        return result

    with patch.object(bench, "_exec_and_save", measured), \
         patch.object(L5Runtime, "_canonical_text", measured_encode), \
         patch.object(calendar_global_slots, "completed_canonical_result",
                      lambda *a, **k: counted(build_result, "canonical", *a, **k)), \
         patch.object(calendar_tour, "_published_edition_results",
                      lambda *a, **k: counted(build_publication, "publication", *a, **k)):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                     target_ordinal=TARGET, db_path=db, verbose=False,
                                     verify_reopen_restore=True)
    transitions = [row for row in commands if row[1] in {"transition", "season-transition"}]
    if [row[0] for row in transitions] != list(range(TARGET)):
        raise RuntimeError("Not every S0/S1 week was Saved")
    if len(commands) <= 115 or len({r[3] for r in commands}) != len(commands):
        raise RuntimeError("Unexpected Saved coverage")
    if by_phase["S1/transition"]["commands"] != 14:
        raise RuntimeError("Missing S1 W14 transition coverage")
    cfg = report["config"]
    counts = report["sporting_counts"]
    if (cfg["players"], cfg["seed"], cfg["planned_seasons"], cfg["target_ordinal"],
            cfg["cpp_canonical"], cfg["slot_workers_requested"]) != (PLAYERS, SEED, 2, TARGET, "on", "1"):
        raise RuntimeError("Unexpected benchmark inputs")
    if counts["total_matches_played"] < 866:
        raise RuntimeError("Unexpectedly sparse W14 FAX career")
    if not report["serialization"].get("calls") or report["serialization"].get("fallback", 0):
        raise RuntimeError("Native writer proof unavailable")
    for action in ("S0/transition", "S1/transition"):
        if not by_phase[action]["week_encodes"]:
            raise RuntimeError("No exact week-encoding instrumentation")
    enabled = tuple(os.environ.get(flag) == "1" for flag in FLAGS)
    if enabled[0] != enabled[1] or bool(peak_retained) != enabled[0]:
        raise RuntimeError("Unexpected active optimization modes")
    if any(report["totals"][k] <= 0 for k in ("cold_reopen_s", "audit_checkpoint_s")):
        raise RuntimeError("Cold read or audit coverage missing")

    created = bench._resume_metadata(db)
    run_id, branch_id = created["run_id"], created["branch_id"]
    integrity = report["integrity"]
    ancestor = transitions[RESTORE_ORDINAL]
    with closing(L5Store(db, run_id=run_id)) as store:
        restore = bench._restore_on_copy(store, run_id, branch_id, integrity["final_head_id"],
                                         integrity["final_head_root"], ancestor[3],
                                         f"rev-restore-{len(commands)+1:06d}")
    if restore["target_revision_id"] != ancestor[3] or restore["target_root"] != ancestor[4]:
        raise RuntimeError("Restore did not verify the exact post-W7 Saved boundary")
    metrics = {k: report["totals"][k] for k in ("season0_preseason_wall_s", "season1_wall_s",
               "total_wall_s", "total_cpu_s", "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")}
    metrics.update(phases=dict(by_phase), peak_retained=peak_retained, candidate_enabled=enabled[0],
                   process_peak_rss_mb=peak_rss_kib()/1024, restore_s=restore["restore_s"],
                   sqlite=report["sqlite"], saved_commands=len(commands),
                   sporting_counts=counts)
    identity = dict(config=cfg, commands=commands, integrity=integrity,
                    digest=report["saved_state_digest"], counts=counts, finals=report["finals_reservations"],
                    restore={k:v for k,v in restore.items() if not k.endswith("_s")})
    output.write_text(json.dumps(dict(metrics=metrics, identity=identity)), encoding="utf-8")


def leg(label, enabled):
    before = safe_probe()
    env = os.environ.copy()
    for flag in FLAGS:
        env[flag] = "1" if enabled else "0"
    env["SQUASH_GEN2_CPP_CANONICAL"] = "on"
    print(f"Starting W14 {label} candidate={enabled}", flush=True)
    with tempfile.TemporaryDirectory(prefix="gen2-w14-leg-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        folder = Path(tmp)
        raw, db, log = folder/"private.json", folder/"career.sqlite", folder/"private.log"
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run([sys.executable, "-m", "tools.measure_gen2_early_w14_composed",
                                   "child", str(raw), str(db)], cwd=ROOT, env=env, stdout=stream,
                                  stderr=subprocess.STDOUT, timeout=55*60, check=False)
        if proc.returncode:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            kind = lines[-1].split(":", 1)[0] if lines else ""
            raise RuntimeError(f"W14 {label} failed, exit={proc.returncode}, type={kind if kind.isidentifier() else 'unknown'}")
        data = json.loads(raw.read_text(encoding="utf-8"))
    data["metrics"].update(label=label, runner_before=before, runner_after=safe_probe())
    if data["metrics"]["candidate_enabled"] != enabled:
        raise RuntimeError("Wrong optimization mode")
    print("W14_COMPOSED_LEG " + json.dumps(data["metrics"], sort_keys=True), flush=True)
    return data


def measure(expected_sha, output):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual != expected_sha:
        raise RuntimeError("Unexpected candidate source revision")
    legs = [leg(label, enabled) for label, enabled in
            (("A1", False), ("B1", True), ("B2", True), ("A2", False))]
    if any(row["identity"] != legs[0]["identity"] for row in legs[1:]):
        raise RuntimeError("Exact Saved/receipt/Restore identity mismatch")
    metrics = [row["metrics"] for row in legs]
    def delta(fn):
        a = statistics.median(fn(r) for r in metrics if not r["candidate_enabled"])
        b = statistics.median(fn(r) for r in metrics if r["candidate_enabled"])
        return dict(baseline=a, candidate=b, change_pct=(b/a-1)*100 if a else None)
    comparison = {k:delta(lambda row:row[k]) for k in ("season0_preseason_wall_s", "season1_wall_s",
                  "total_wall_s", "total_cpu_s", "cold_reopen_s", "audit_checkpoint_s", "restore_s",
                  "peak_rss_mb", "process_peak_rss_mb")}
    for phase in ("S0/transition", "S1/transition", "S1/resolve-live-entry", "S1/next-slot", "S1/confirm-result"):
        if all(phase in r["phases"] for r in metrics):
            comparison[phase] = {k:delta(lambda row:row["phases"][phase][k])
                                 for k in ("wall_s", "canonical_builds", "canonical_s",
                                           "publication_builds", "publication_s", "week_encodes",
                                           "week_encode_wall_s", "week_encode_cpu_s")}
    report = dict(status="exact_w14_identity", tested_sha=actual, players=PLAYERS, target_ordinal=TARGET,
                  exact_all_command_saved_and_result_parity=True, explicit_restore_ordinal=RESTORE_ORDINAL,
                  runner=assess_runner(metrics), legs=metrics, comparison=comparison,
                  interpretation="Combined same-source same-allocation ABBA through S1 W14, no full-season claim.")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("W14_COMPOSED_RESULT " + json.dumps(report, sort_keys=True), flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]), Path(sys.argv[3]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected-sha", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    measure(args.expected_sha, args.output)


if __name__ == "__main__":
    main()
