"""Gated three-arm full FAX proof, reusing the accepted #2360 workload.

A: frozen #2356. B: composed source, two flags OFF. C: SAME composed
source, both ON. All on one allocated runner. No additive speed claims,
no career artifacts, and no new engine changes.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

if __package__:
    from .measure_gen2_four_full_20261222 import child as reference_child
    from .gen2_benchmark_runner import safe_probe, assess_runner
    from .gen2_benchmark_memory import peak_rss_kib
else:
    from measure_gen2_four_full_20261222 import child as reference_child
    from gen2_benchmark_runner import safe_probe, assess_runner
    from gen2_benchmark_memory import peak_rss_kib

FLAGS = ("SQUASH_GEN2_COMPLETED_RESULT_REUSE", "SQUASH_GEN2_CPP_WEEK_COMPOSITION")
BASE_SHA = "8019e5b7f88ba9d450ca6650b261cb39b0bcb56b"
COMPOSED_SHA = "a4cae999511f01577e8744ba124cbdb0f4e65ce2"
MAX_RSS_MB = 8192
EXPECTED_COMMANDS = 634
EXPECTED_MATCHES = 5258
WEEK_COUNT_FIELDS = ("entries", "draws", "slots", "matches", "confirmed", "finals_admissions",
                     "finals_draws", "finals_matches", "finals_confirmed")
WEEK_TIME_FIELDS = ("wall_s", "entry_s", "draw_s", "slot_s", "confirm_s", "transition_s")


def child(output):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.domain.tournaments import calendar_tour, calendar_global_slots
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    execute, run = bench._exec_and_save, bench.run_benchmark
    encode = L5Runtime._canonical_text
    build_result = calendar_global_slots.completed_canonical_result
    build_publication = calendar_tour._published_edition_results
    by_phase = defaultdict(lambda:dict(commands=0, canonical_builds=0, publication_builds=0,
                                      week_encodes=0, week_encode_cpu_s=0.0, week_encode_wall_s=0.0,
                                      canonical_s=0.0, publication_s=0.0))
    active = None
    peak_retained = 0
    supplemental = {}

    def counted(fn, prefix, *args, **kwargs):
        if active is None:
            return fn(*args, **kwargs)
        row = by_phase[active]
        start = time.perf_counter()
        row[prefix+"_builds"] += 1
        try:
            return fn(*args, **kwargs)
        finally:
            row[prefix+"_s"] += time.perf_counter() - start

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
        if action in {"transition", "season-transition"}:
            active = f"S{rt.cp.week.ordinal // 61}"
            by_phase[active]["commands"] += 1
        try:
            return execute(rt, action, command_id, **kwargs)
        finally:
            active = None
            if rt._persist is not None:
                composite = rt._persist[1].get("composite", {})
                peak_retained = max(peak_retained, sum(k[0] == "canonical_slot_result" for k in composite))
            if peak_retained > 64:
                raise RuntimeError("Terminal retention cap breached")
            if peak_rss_kib()/1024 > MAX_RSS_MB:
                raise RuntimeError("Full-season command-boundary memory guard breached")

    def measured_run(*args, **kwargs):
        report = run(*args, **kwargs)
        supplemental.update(season0_preseason_wall_s=report["totals"]["season0_preseason_wall_s"],
                            s0_transition_s=sum(w["transition_s"] for w in report["weeks"] if w["season"] == 0),
                            process_peak_rss_mb=peak_rss_kib()/1024)
        # Only the allowlisted aggregate fields leave the generated career.
        supplemental["weeks"] = [
            {k: row[k] for k in ("ordinal", "season", "week", *WEEK_COUNT_FIELDS, *WEEK_TIME_FIELDS)}
            for row in report["weeks"]
        ]
        return report

    with patch.object(bench, "_exec_and_save", measured), \
         patch.object(bench, "run_benchmark", measured_run), \
         patch.object(L5Runtime, "_canonical_text", measured_encode), \
         patch.object(calendar_global_slots, "completed_canonical_result",
                      lambda *a, **k: counted(build_result, "canonical", *a, **k)), \
         patch.object(calendar_tour, "_published_edition_results",
                      lambda *a, **k: counted(build_publication, "publication", *a, **k)):
        reference_child(output)
    result = json.loads(output.read_text(encoding="utf-8"))
    metrics = result["metrics"]
    enabled = tuple(os.environ.get(flag) == "1" for flag in FLAGS)
    if enabled[0] != enabled[1] or bool(peak_retained) != enabled[0]:
        raise RuntimeError("Expected actual retained terminal mode was not exercised")
    if any(by_phase[season]["commands"] != 61 or not by_phase[season]["week_encodes"]
           for season in ("S0", "S1")):
        raise RuntimeError("Incomplete measured weekly coverage")
    if metrics["all_saved_commands"] != EXPECTED_COMMANDS:
        raise RuntimeError("Unexpected full-season Saved coverage")
    if supplemental["process_peak_rss_mb"] > MAX_RSS_MB:
        raise RuntimeError("Full-season process peak memory guard breached")
    result["weeks"] = supplemental.pop("weeks")
    metrics.update(supplemental, transition_diagnostics=dict(by_phase),
                   candidate_enabled=enabled[0], peak_retained=peak_retained)
    output.write_text(json.dumps(result), encoding="utf-8")


def leg(path, sha, label, enabled):
    path = path.resolve()
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()
    if actual != sha:
        raise RuntimeError("Unexpected pinned source revision")
    before = safe_probe()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(path/"src") + os.pathsep + str(path)
    env["SQUASH_GEN2_CPP_CANONICAL"] = "on"
    env["SQUASH_GEN2_SLOT_WORKERS"] = "1"
    for flag in FLAGS:
        env[flag] = "1" if enabled else "0"
    print(f"Starting full-season leg {label} {sha[:12]}", flush=True)
    with tempfile.TemporaryDirectory(prefix="gen2-full-composed-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        folder = Path(tmp)
        raw, log = folder/"private.json", folder/"private.log"
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "child", str(raw)],
                                  cwd=path, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=100*60, check=False)
        if proc.returncode:
            # Raw output may contain generated career details. No publication.
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            kind = lines[-1].split(":", 1)[0] if lines else ""
            raise RuntimeError(f"Full leg {label} failed, exit={proc.returncode}, type={kind if kind.isidentifier() else 'unknown'}")
        data = json.loads(raw.read_text(encoding="utf-8"))
    data["metrics"].update(label=label, tested_sha=actual, runner_before=before, runner_after=safe_probe())
    print("FULL_COMPOSED_LEG " + json.dumps(data["metrics"], sort_keys=True), flush=True)
    return data


def metric_delta(a, b):
    return dict(baseline=a, candidate=b, change_pct=(b/a-1)*100 if a > 0 else None)


def verify_and_compare(legs):
    if len(legs) != 3:
        raise ValueError("Require three distinct arms")
    metrics = [row["metrics"] for row in legs]
    if [(r["label"], r["tested_sha"], r["candidate_enabled"]) for r in metrics] != [
        ("A", BASE_SHA, False), ("B", COMPOSED_SHA, False), ("C", COMPOSED_SHA, True)
    ]:
        raise RuntimeError("Wrong pinned source or flag configuration")
    if any(row["identity"] != legs[0]["identity"] for row in legs[1:]):
        raise RuntimeError("Exact all-command Saved/receipt/Restore identity mismatch")
    if any((r["all_saved_commands"], r["sporting_counts"]["total_matches_played"]) !=
           (EXPECTED_COMMANDS, EXPECTED_MATCHES) for r in metrics):
        raise RuntimeError("Unexpected full-season reference workload")
    if [bool(r["peak_retained"]) for r in metrics] != [False, False, True]:
        raise RuntimeError("Candidate terminal reuse not proved")
    if any(r["peak_retained"] > 64 or r["process_peak_rss_mb"] > MAX_RSS_MB for r in metrics):
        raise RuntimeError("Memory guard evidence failed")

    keys = ("season0_preseason_wall_s", "season1_wall_s", "total_wall_s", "total_cpu_s", "s0_transition_s",
            "s1_entry_s", "s1_draw_s", "s1_slot_s", "s1_confirm_s", "s1_transition_s",
            "cold_reopen_s", "audit_checkpoint_s", "restore_s", "peak_rss_mb", "process_peak_rss_mb")
    paths = (("A_to_B_previous_code_changes", 0, 1),
             ("B_to_C_new_flags_incremental", 1, 2),
             ("A_to_C_cumulative_measured", 0, 2))
    result = {}
    for label, left, right in paths:
        a, b = metrics[left], metrics[right]
        row = {k:metric_delta(a[k], b[k]) for k in keys}
        row["sqlite_bytes_after_checkpoint"] = metric_delta(a["sqlite"]["db_bytes_after_checkpoint"],
                                                             b["sqlite"]["db_bytes_after_checkpoint"])
        row["transition_diagnostics"] = {
            season:{k:metric_delta(a["transition_diagnostics"][season][k], b["transition_diagnostics"][season][k])
                    for k in ("canonical_builds", "publication_builds", "week_encodes",
                              "week_encode_cpu_s", "week_encode_wall_s", "canonical_s", "publication_s")}
            for season in ("S0", "S1")}
        result[label] = row
    return result


def compare_weeks(legs):
    """Report each of 122 verified weekly boundaries and direct window deltas.

    No player, edition or Saved identities appear in the report. Weekly counts
    and inclusive phase times come from the already executed workload, not
    another simulation or estimated allocation of shared slot time.
    """
    if len(legs) != 3:
        raise RuntimeError("Require three arms for weekly attribution")
    series = []
    for leg_data in legs:
        weeks = leg_data["weeks"]
        metrics = leg_data["metrics"]
        if len(weeks) != 122:
            raise RuntimeError("Incomplete weekly timing rows")
        for ordinal, row in enumerate(weeks):
            if (row["ordinal"], row["season"], row["week"]) != (ordinal, ordinal // 61, ordinal % 61 + 1):
                raise RuntimeError("Misaligned week identity")
            if any(type(row[k]) is not int or row[k] < 0 for k in WEEK_COUNT_FIELDS):
                raise RuntimeError("Invalid weekly workload count")
            if any(type(row[k]) not in (int, float) or not math.isfinite(row[k]) or row[k] < 0
                   for k in WEEK_TIME_FIELDS):
                raise RuntimeError("Invalid weekly duration")
            if sum(row[k] for k in WEEK_TIME_FIELDS[1:]) > row["wall_s"] + 0.001:
                raise RuntimeError("Weekly phases exceed elapsed wall time")
        if sum(row["matches"] + row["finals_matches"] for row in weeks) != EXPECTED_MATCHES:
            raise RuntimeError("Weekly match totals differ from reference")
        if sum(row["confirmed"] for row in weeks) != 75 or sum(row["finals_confirmed"] for row in weeks) != 1:
            raise RuntimeError("Weekly confirmation coverage differs from reference")
        s0, s1 = weeks[:61], weeks[61:]
        totals = [(s0, "wall_s", "season0_preseason_wall_s"), (s0, "transition_s", "s0_transition_s"),
                  (s1, "wall_s", "season1_wall_s"),
                  *((s1, k, "s1_" + k) for k in WEEK_TIME_FIELDS[1:])]
        for part, field, key in totals:
            if not math.isclose(sum(row[field] for row in part), metrics[key], abs_tol=0.001, rel_tol=0):
                raise RuntimeError("Weekly and aggregate timings disagree")
        series.append(weeks)
    rows = []
    for a, b, c in zip(*series):
        counts = {k: a[k] for k in WEEK_COUNT_FIELDS}
        if any({k: row[k] for k in WEEK_COUNT_FIELDS} != counts for row in (b, c)):
            raise RuntimeError("Different weekly sporting workload")
        rows.append(dict(ordinal=a["ordinal"], season=a["season"], week=a["week"], counts=counts,
                         times={label: {k: row[k] for k in WEEK_TIME_FIELDS}
                                for label, row in zip(("A", "B", "C"), (a, b, c))}))
    windows = {}
    for name, start, stop in (("S0", 0, 61), ("S1_W01_W14", 61, 75),
                              ("S1_W15_W39", 75, 100), ("S1_W40_W61", 100, 122),
                              ("S1", 61, 122)):
        block = rows[start:stop]
        totals = {label: {k: sum(row["times"][label][k] for row in block) for k in WEEK_TIME_FIELDS}
                  for label in ("A", "B", "C")}
        windows[name] = {pair: {k: metric_delta(totals[left][k], totals[right][k]) for k in WEEK_TIME_FIELDS}
                         for pair, left, right in (("A_to_B", "A", "B"), ("B_to_C", "B", "C"),
                                                   ("A_to_C", "A", "C"))}
    return dict(windows=windows, weeks=rows)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", required=True, type=Path)
    p.add_argument("--composed", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    legs = []
    try:
        for path, sha, label, enabled in ((args.base, BASE_SHA, "A", False),
                                         (args.composed, COMPOSED_SHA, "B", False),
                                         (args.composed, COMPOSED_SHA, "C", True)):
            legs.append(leg(path, sha, label, enabled))
        comparison = verify_and_compare(legs)
        weekly = compare_weeks(legs)
        metrics = [row["metrics"] for row in legs]
        report = dict(status="exact_three_arm_full_season", exact_all_command_saved_and_result_parity=True,
                      runner=assess_runner(metrics), legs=metrics, comparison=comparison,
                      weekly=weekly,
                      interpretation="One sample per arm on a single allocation; order or probe drift can confound small differences. "
                                     "Do not add percentages. A→C is measured directly; B→C isolates the two new opt-in flags.")
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        # Keep the console manageable; detailed 122-week rows are in the safe artifact.
        summary = {k: v for k, v in report.items() if k != "weekly"}
        summary["weekly_windows"] = weekly["windows"]
        print("FULL_COMPOSED_RESULT " + json.dumps(summary, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps(dict(status="failed", error_type=type(exc).__name__,
                                               legs=[row["metrics"] for row in legs]), indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
