"""Native Gen II S0 week-byte composition: real byte verification and ABBA.

Generate private FAX careers on the same host, compare all Saved commands,
cold reopen, checkpoint audit and an isolated S0 Restore. No career artifacts.
"""
from __future__ import annotations

import argparse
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
FLAG = "SQUASH_GEN2_CPP_WEEK_COMPOSITION"
PLAYERS, SEED, TARGET = 1040, 2030001, 61


def configure():
    bench.configure_benchmark_runtime()
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.experiment_gen2.ledger import u_text
    return CalendarNativeSportingWeek, L5Runtime, u_text


def verify():
    os.environ[FLAG] = "1"
    os.environ["SQUASH_GEN2_CPP_CANONICAL"] = "verify"
    week_type, runtime, original_text = configure()
    original = runtime._canonical_text
    calls = 0

    def checked(rt, obj):
        nonlocal calls
        text = original(rt, obj)
        if type(obj) is week_type:
            if rt._native_writer is None:
                raise RuntimeError("Compiled writer required for actual byte proof")
            if text != original_text(obj.model_dump(mode="json")):
                raise RuntimeError("Composed native week differs from original full canonical JSON")
            calls += 1
        return text

    with patch.object(runtime, "_canonical_text", checked):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                     target_ordinal=3, verify_reopen_restore=False, verbose=False)
    if calls < 3 or report["serialization"].get("verified", 0) <= 0:
        raise RuntimeError("Actual native week verification did not execute")
    if report["serialization"].get("fallback", 0):
        raise RuntimeError("Unexpected compiled writer fallback")
    print("S0_REAL_WEEK_BYTE_VERIFICATION " + json.dumps(
        dict(exact_week_encodings=calls, compiled_verified=report["serialization"]["verified"])), flush=True)


def child(output, db):
    week_type, runtime, _ = configure()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.l5store import L5Store
    original = bench._exec_and_save
    encode = runtime._canonical_text
    active = False
    commands = []
    measurements = dict(week_encoding_calls=0, week_encoding_wall_s=0.0,
                        week_encoding_cpu_s=0.0, transition_commands=0,
                        transition_wall_s=0.0)

    def counted(rt, obj):
        if not active or type(obj) is not week_type:
            return encode(rt, obj)
        if rt._native_writer is None:
            raise RuntimeError("Native writer unavailable")
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            return encode(rt, obj)
        finally:
            measurements["week_encoding_calls"] += 1
            measurements["week_encoding_wall_s"] += time.perf_counter() - wall
            measurements["week_encoding_cpu_s"] += time.process_time() - cpu

    def measured(rt, action, command_id, **kwargs):
        nonlocal active
        assert not active
        ordinal = rt.cp.week.ordinal
        active = action in {"transition", "season-transition"}
        t = time.perf_counter()
        if active:
            measurements["transition_commands"] += 1
        try:
            result = original(rt, action, command_id, **kwargs)
        finally:
            if active:
                measurements["transition_wall_s"] += time.perf_counter() - t
            active = False
        commands.append((ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result)))
        return result

    with patch.object(bench, "_exec_and_save", measured), patch.object(runtime, "_canonical_text", counted):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2, target_ordinal=TARGET,
                                     db_path=db, verify_reopen_restore=True, verbose=False)
    transitions = [r for r in commands if r[1] in {"transition", "season-transition"}]
    if [r[0] for r in transitions] != list(range(TARGET)):
        raise RuntimeError("Incomplete S0 Saved boundary coverage")
    if len(commands) != 67 or len({r[3] for r in commands}) != len(commands):
        raise RuntimeError("Unexpected S0 Saved command coverage")
    cfg = report["config"]
    if (cfg["players"], cfg["seed"], cfg["planned_seasons"], cfg["target_ordinal"],
            cfg["cpp_canonical"], cfg["slot_workers_requested"]) != (PLAYERS, SEED, 2, TARGET, "on", "1"):
        raise RuntimeError("Unexpected S0 inputs")
    if report["sporting_counts"]["total_matches_played"] != 0:
        raise RuntimeError("S0 control cannot include sporting-season matches")
    if report["serialization"].get("fallback", 0) or not report["serialization"].get("calls"):
        raise RuntimeError("Native writer evidence missing")
    if measurements["week_encoding_calls"] < TARGET:
        raise RuntimeError("Did not exercise live week encoding")
    if any(report["totals"][k] <= 0 for k in ("cold_reopen_s", "audit_checkpoint_s")):
        raise RuntimeError("Cold read or audit coverage missing")

    # The full-season harness restores before Finals, which never exists in
    # S0. Select a real W30 Saved boundary and restore only a SQLite copy.
    created = bench._resume_metadata(db)
    run_id, branch_id = created["run_id"], created["branch_id"]
    integrity = report["integrity"]
    with closing(L5Store(db, run_id=run_id)) as store:
        restored = bench._restore_on_copy(store, run_id, branch_id,
                                          integrity["final_head_id"], integrity["final_head_root"],
                                          transitions[29][3], "rev-restore-s0-probe")
    if restored["target_revision_id"] != transitions[29][3] or restored["target_root"] != transitions[29][4]:
        raise RuntimeError("Restore did not verify the exact W30 Saved boundary")
    metrics = {k: report["totals"][k] for k in ("season0_preseason_wall_s", "total_wall_s",
               "total_cpu_s", "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")}
    metrics.update(measurements, restore_s=restored["restore_s"], process_peak_rss_mb=peak_rss_kib()/1024,
                   sqlite=report["sqlite"], compiled=report["serialization"],
                   candidate_enabled=os.environ.get(FLAG) == "1", saved_commands=len(commands))
    identity = dict(config=cfg, commands=commands, integrity=integrity,
                    digest=report["saved_state_digest"], counts=report["sporting_counts"],
                    restore={k:v for k,v in restored.items() if not k.endswith("_s")})
    output.write_text(json.dumps(dict(metrics=metrics, identity=identity)), encoding="utf-8")


def leg(label, enabled, folder):
    raw, db, log = (folder / f"{label}-{suffix}" for suffix in ("private.json", "career.sqlite", "private.log"))
    before = safe_probe()
    env = os.environ.copy()
    env[FLAG] = "1" if enabled else "0"
    env["SQUASH_GEN2_CPP_CANONICAL"] = "on"
    print(f"Starting S0 {label} candidate={enabled}", flush=True)
    with log.open("x", encoding="utf-8") as stream:
        proc = subprocess.run([sys.executable, "-m", "tools.measure_gen2_s0_cpp_week_composition",
                               "child", str(raw), str(db)], cwd=ROOT, env=env, stdout=stream,
                              stderr=subprocess.STDOUT, timeout=30*60, check=False)
    if proc.returncode:
        # Logs are intentionally private. Report only exception type if safe.
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        kind = (lines[-1].split(":", 1)[0] if lines else "")
        raise RuntimeError(f"S0 {label} failed, exit={proc.returncode}, type={kind if kind.isidentifier() else 'unknown'}")
    data = json.loads(raw.read_text(encoding="utf-8"))
    data["metrics"].update(label=label, runner_before=before, runner_after=safe_probe())
    if data["metrics"]["candidate_enabled"] != enabled:
        raise RuntimeError("Wrong encoding mode")
    print("S0_WEEK_LEG " + json.dumps(data["metrics"], sort_keys=True), flush=True)
    return data


def measure(expected_sha, output):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual != expected_sha:
        raise RuntimeError("Unexpected candidate source revision")
    with tempfile.TemporaryDirectory(prefix="gen2-s0-week-abba-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        legs = [leg(label, enabled, Path(tmp)) for label, enabled in
                (("A1", False), ("B1", True), ("B2", True), ("A2", False))]
        if any(row["identity"] != legs[0]["identity"] for row in legs[1:]):
            raise RuntimeError("Exact Saved/receipt/Restore identity mismatch")
    metrics = [row["metrics"] for row in legs]
    if len({r["week_encoding_calls"] for r in metrics}) != 1:
        raise RuntimeError("Week encoding comparison coverage differs")
    comparison = {}
    for key in ("season0_preseason_wall_s", "total_wall_s", "total_cpu_s", "transition_wall_s",
                "week_encoding_wall_s", "week_encoding_cpu_s", "cold_reopen_s",
                "audit_checkpoint_s", "restore_s", "peak_rss_mb", "process_peak_rss_mb"):
        a = statistics.median(r[key] for r in metrics if not r["candidate_enabled"])
        b = statistics.median(r[key] for r in metrics if r["candidate_enabled"])
        comparison[key] = dict(baseline=a, candidate=b, change_pct=(b/a-1)*100 if a else None)
    report = dict(status="exact_s0_identity", tested_sha=actual, players=PLAYERS, target_ordinal=TARGET,
                  saved_commands=67, matches=0, exact_all_command_saved_and_result_parity=True,
                  runner=assess_runner(metrics), legs=metrics, comparison=comparison,
                  interpretation="S0 only, same-source same-allocation ABBA; no claim about full S1.")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("S0_WEEK_ABBA_RESULT " + json.dumps(report, sort_keys=True), flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "verify":
        verify()
        return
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
