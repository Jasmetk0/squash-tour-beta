"""Paired full-season FAX proof for all four early runtime optimizations.

Independent generated careers, exact per-command Saved heads and results.
Only numeric aggregates leave the temporary folders.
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

PLAYERS, SEED, TARGET = 1040, 2030001, 122


def child(output):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.application import calendar_global_slot_service as service
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.run_packages import canonical_hash

    original = bench._exec_and_save
    request = service.freeze_slot
    build = slots._freeze_slot
    active = False
    commands = []
    metrics = dict(slot_commands=0, absent_source_commands=0, freeze_requests=0,
                   freeze_builds=0, freeze_build_s=0.0, slot_commands_s=0.0)

    timing_by_action = {}

    def counted_request(*args, **kwargs):
        if active:
            metrics["freeze_requests"] += 1
        return request(*args, **kwargs)

    def counted_build(*args, **kwargs):
        if not active:
            return build(*args, **kwargs)
        metrics["freeze_builds"] += 1
        start = time.perf_counter()
        try:
            return build(*args, **kwargs)
        finally:
            metrics["freeze_build_s"] += time.perf_counter() - start

    def measured(rt, action, command_id, **kwargs):
        nonlocal active
        assert not active
        ordinal = rt.cp.week.ordinal
        before = dict(rt.timers)
        active = action == "next-slot"
        start = time.perf_counter()
        if active:
            metrics["slot_commands"] += 1
            metrics["absent_source_commands"] += rt.source is None
        try:
            result = original(rt, action, command_id, **kwargs)
        finally:
            if active:
                metrics["slot_commands_s"] += time.perf_counter() - start
            active = False
        bucket = timing_by_action.setdefault(action, {})
        for key, value in rt.timers.items():
            delta = value - before.get(key, 0.0)
            if delta < 0:
                raise RuntimeError("Runtime timer decreased within a command")
            bucket[key] = bucket.get(key, 0.0) + delta
        commands.append((ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result)))
        return result

    with patch.object(bench, "_exec_and_save", measured), patch.object(service, "freeze_slot", counted_request), \
         patch.object(slots, "_freeze_slot", counted_build):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                     target_ordinal=TARGET, verify_reopen_restore=True, verbose=False)
    if [row[0] for row in commands if row[1] in {"transition", "season-transition"}] != list(range(TARGET)):
        raise RuntimeError("Missing weekly Saved boundaries")
    if len({r[3] for r in commands}) != len(commands):
        raise RuntimeError("A command lacks its own Saved revision")
    if not metrics["slot_commands"] or not metrics["absent_source_commands"]:
        raise RuntimeError("No absent-source slot workload observed")
    if not metrics["freeze_builds"] or not metrics["freeze_requests"]:
        raise RuntimeError("Slot preparation instrumentation did not exercise the build")
    cfg = report["config"]
    if (cfg["players"], cfg["seed"], cfg["planned_seasons"], cfg["target_ordinal"], cfg["cpp_canonical"]) != (
            PLAYERS, SEED, 2, TARGET, "on"):
        raise RuntimeError("Unexpected benchmark inputs")
    if report["serialization"].get("fallback", 0) or not report["serialization"].get("calls"):
        raise RuntimeError("Native writer proof unavailable")
    counts = report["sporting_counts"]
    for key, expected in {
        "ordinary_editions_drawn":75, "ordinary_editions_confirmed":75,
        "finals_editions_drawn":1, "finals_editions_confirmed":1,
        "finals_matches_played":15, "total_matches_played":5258,
    }.items():
        if counts[key] != expected:
            raise RuntimeError(f"Unexpected full-season sporting counts: {key}")
    weeks = report["weeks"]
    if [row["ordinal"] for row in weeks] != list(range(TARGET)):
        raise RuntimeError("Incomplete full-season weekly coverage")
    s1 = [row for row in weeks if row["season"] == 1]
    if len(s1) != 61:
        raise RuntimeError("Incomplete first sporting season")
    for field in ("entry_s", "draw_s", "slot_s", "confirm_s", "transition_s"):
        metrics["s1_" + field] = sum(row[field] for row in s1)
    for key in ("preview", "apply", "save"):
        if timing_by_action.get("next-slot", {}).get(key, 0.0) <= 0:
            raise RuntimeError(f"Missing next-slot runtime timer: {key}")
    # The candidate also publishes this field directly. The independent deltas
    # above are comparable across both historical and corrected report versions.
    metrics["reported_runtime_timers_nonempty"] = bool(report["l5_runtime_timings"])
    integrity = dict(report["integrity"])
    restore = integrity.get("restore_check")
    if not restore or restore.get("restore_s", 0) <= 0:
        raise RuntimeError("Restore round trip missing")
    if any(report["totals"][k] <= 0 for k in ("cold_reopen_s", "audit_checkpoint_s")):
        raise RuntimeError("Cold reopen or checkpoint audit missing")
    metrics["restore_s"] = restore["restore_s"]
    metrics["sqlite"] = report["sqlite"]
    metrics["total_cpu_s"] = report["totals"]["total_cpu_s"]
    if integrity.get("restore_check"):
        integrity["restore_check"] = {k:v for k,v in integrity["restore_check"].items() if not k.endswith("_s")}
    keys = ("season1_wall_s", "total_wall_s", "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")
    metrics.update({k:report["totals"][k] for k in keys})
    metrics["sporting_counts"] = report["sporting_counts"]
    metrics["all_saved_commands"] = len(commands)
    metrics["runtime_timing_by_action"] = timing_by_action
    identity = {"config":cfg, "commands":commands, "head":integrity,
                "digest":report["saved_state_digest"], "finals":report["finals_reservations"],
                "counts":report["sporting_counts"]}
    output.write_text(json.dumps({"identity":identity, "metrics":metrics}), encoding="utf-8")


def leg(root, sha, label):
    if __package__:
        from .gen2_benchmark_runner import safe_probe
    else:
        from gen2_benchmark_runner import safe_probe

    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if actual != sha:
        raise RuntimeError("Unexpected source revision")
    before = safe_probe()
    print(f"Starting {label}: {PLAYERS} players, target {TARGET}", flush=True)
    with tempfile.TemporaryDirectory(prefix="frozen-slot-", dir=os.environ["RUNNER_TEMP"]) as folder:
        result, log = Path(folder) / "private.json", Path(folder) / "private.log"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root / "src") + os.pathsep + str(root)
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "child", str(result)],
                                  cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=120*60, check=False)
        if proc.returncode:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            raise RuntimeError(f"Leg {label} failed: {proc.returncode}; " + (lines[-1][:300] if lines else "no diagnostic"))
        data = json.loads(result.read_text(encoding="utf-8"))
    data["metrics"].update(label=label, tested_sha=sha, runner_before=before, runner_after=safe_probe())
    print("Completed " + label + ": " + json.dumps(data["metrics"], sort_keys=True), flush=True)
    return data


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]))
        return
    if __package__:
        from .gen2_benchmark_runner import assess_runner
    else:
        from gen2_benchmark_runner import assess_runner

    p = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("base-sha", "candidate-sha"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    legs = []
    try:
        for path, sha, label in ((args.base, args.base_sha, "A"), (args.candidate, args.candidate_sha, "B")):
            legs.append(leg(path.resolve(), sha, label))
        a, b = legs
        if a["identity"] != b["identity"]:
            raise RuntimeError("All-command Saved/receipt parity failed: " +
                               ", ".join(k for k in a["identity"] if a["identity"][k] != b["identity"][k]))
        ma, mb = (entry["metrics"] for entry in legs)
        if not mb["reported_runtime_timers_nonempty"]:
            raise RuntimeError("Candidate benchmark report still lacks runtime timers")
        if ma["absent_source_commands"] != mb["absent_source_commands"]:
            raise RuntimeError("Source workload differs")
        if mb["freeze_builds"] >= ma["freeze_builds"]:
            raise RuntimeError("No verified reduction of repeated frozen slot builds")
        keys = ("freeze_builds", "freeze_build_s", "slot_commands_s", "season1_wall_s",
                "total_wall_s", "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb",
                "restore_s", "total_cpu_s", "s1_entry_s", "s1_draw_s", "s1_slot_s",
                "s1_confirm_s", "s1_transition_s")
        comparisons = {k: {"baseline":ma[k], "candidate":mb[k], "change_pct":(mb[k]/ma[k]-1)*100}
                       for k in keys if ma[k] > 0}
        report = {"status":"completed", "exact_all_command_saved_and_result_parity":True,
                  "legs":[ma,mb], "comparison":comparisons, "runner_assessment":assess_runner([ma,mb]),
                  "scope":"single same-runner full S0+S1 A/B; inclusive runtime timers and command receipt instrumentation"}
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("FULL_FOUR_AB_RESULT " + json.dumps(report, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps({"status":"failed", "error_type":type(exc).__name__,
                                           "legs":[entry["metrics"] for entry in legs]}, indent=2),
                               encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
