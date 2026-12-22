"""Time-capped native FAX diagnostic. Only safe aggregate evidence is public."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import psutil

LIMIT = 8192 * 1024**2
RESERVE = 1536 * 1024**2
DISK_RESERVE = 5 * 1024**3
FLAGS = {
    "PYTHONHASHSEED": "0", "SQUASH_GEN2_CPP_CANONICAL": "on",
    "SQUASH_GEN2_SLOT_WORKERS": "1", "SQUASH_GEN2_MAX_READERS": "1",
    "SQUASH_GEN2_SERIAL_RESULT_BYTES": "1", "BETA_ENGINE_MATCH_WORKERS": "0",
    "SQUASH_GEN2_COMPLETED_RESULT_REUSE": "1", "SQUASH_GEN2_CPP_WEEK_COMPOSITION": "1",
}


class StopBoundary(Exception):
    pass


def digest(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def rows_at(folder):
    path = folder / "commands.jsonl"
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = []
    for i, line in enumerate(lines):
        try:
            row = json.loads(line)
        except ValueError:
            if i == len(lines) - 1:
                break  # interrupted telemetry write; not a certified Save
            raise
        if row["seq"] != len(rows) + 1:
            raise ValueError("Noncontiguous saved command evidence")
        rows.append(row)
    return rows


def memory_reason(folder, rss):
    if rss >= LIMIT:
        return "8GiB_peak_or_tree_guard"
    if psutil.virtual_memory().available < RESERVE:
        return "host_ram_reserve"
    if shutil.disk_usage(folder).free < DISK_RESERVE:
        return "disk_reserve"
    return None


def child(scratch, aggregate, seconds, target):
    from tools import bench_fax_v03_full_season as bench

    start = time.monotonic()
    db = scratch / "career.sqlite"
    original = bench._exec_and_save
    count = 0

    def guard():
        reason = memory_reason(scratch, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
        if reason:
            raise StopBoundary(reason)
        if time.monotonic() - start >= seconds:
            raise StopBoundary("soft_time_budget")

    with (aggregate / "commands.jsonl").open("x", encoding="utf-8") as stream:
        def measured(rt, action, command_id, **kwargs):
            nonlocal count
            guard()
            before = rt.state.week.ordinal
            timers = kwargs["timers"]
            previous = timers.copy()
            wall = time.monotonic()
            cpu = time.process_time()
            result = original(rt, action, command_id, **kwargs)
            if rt.head_id != kwargs["save_id"]:
                raise RuntimeError("Missing awaited Saved revision")
            stats = rt.store.serial_encoding_stats
            if stats.get("fallback") or not stats.get("calls"):
                raise RuntimeError("Native writer proof unavailable")
            matches = 0
            if action == "next-slot":
                matches = len(set(result["match_ids"]) - set(result["impact"].get("walkover_match_ids", ())))
            count += 1
            head = digest(rt.head_id, rt.head_root)
            after = rt.state.week.ordinal
            row = {
                "seq": count, "action": action, "before_ordinal": before, "after_ordinal": after,
                "head_digest": head, "identity": digest(action, before, after, head, bench.canonical_hash(result)),
                "matches": matches, "wall_s": time.monotonic() - wall,
                "elapsed_s": time.monotonic() - start, "cpu_s": time.process_time() - cpu,
                "rss_mib": psutil.Process().memory_info().rss / 1024**2,
                "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                "db_bytes": db.stat().st_size,
                "wal_bytes": bench._file_size(db.with_name(db.name + "-wal")),
                "native_calls": stats["calls"], "native_bytes": stats.get("bytes", 0),
                **{k: timers.get(k, 0) - previous.get(k, 0) for k in ("preview_s", "execute_s", "save_s")},
            }
            stream.write(json.dumps(row) + "\n")
            stream.flush()
            if after != before:
                print(f"Saved ordinal {after}; {count} commands", flush=True)
            guard()
            return result

        status = "target_reached"
        try:
            guard()
            with patch.object(bench, "_exec_and_save", measured):
                bench.run_benchmark(players=1040, seed=2030001, planned_seasons=4,
                                    target_ordinal=target, db_path=db, verify_reopen_restore=False, verbose=False)
        except StopBoundary as exc:
            status = str(exc)
    write_json(aggregate / "child.json", {"status": status, "commands": count,
                                        "process_peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024})


def audit(scratch, aggregate):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    db = scratch / "career.sqlite"
    meta = bench._resume_metadata(db)
    last = rows_at(aggregate)[-1]
    started = time.monotonic()
    with (closing(bench.L5Store(db, run_id=meta["run_id"])) as store,
          closing(bench.L5Runtime.open(store, meta["run_id"], meta["branch_id"])) as rt):
        reopen = time.monotonic() - started
        if digest(rt.head_id, rt.head_root) != last["head_digest"] or rt.state.week.ordinal != last["after_ordinal"] or rt.recovery:
            raise RuntimeError("Cold reopen differs from final logged Save")
        started = time.monotonic()
        audit_checkpoint(store, rt.run_id, rt.head_id, rt.head_root)
        result = {"status": "verified", "head_digest": last["head_digest"], "cold_reopen_s": reopen,
                  "audit_s": time.monotonic() - started,
                  "process_peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}
    if result["process_peak_mib"] >= LIMIT / 1024**2:
        raise RuntimeError("Audit process peak memory exceeded limit")
    write_json(aggregate / "audit.json", result)


def monitor(argv, deadline, scratch, name):
    peak = 0
    start = time.monotonic()
    reason = None
    with (scratch / f"{name}.private.log").open("x", encoding="utf-8") as log:
        proc = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while proc.poll() is None:
                try:
                    p = psutil.Process(proc.pid)
                    current = p.memory_info().rss
                    for descendant in p.children(recursive=True):
                        try:
                            current += descendant.memory_info().rss
                        except psutil.NoSuchProcess:
                            pass
                    peak = max(peak, current)
                except psutil.NoSuchProcess:
                    if proc.poll() is not None:
                        break
                reason = memory_reason(scratch, peak)
                if reason is None and time.monotonic() >= deadline:
                    reason = "hard_stage_deadline"
                if reason:
                    break
                time.sleep(0.5)
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            proc.wait(timeout=10)
    return {"exit_code": proc.returncode, "forced_stop": reason, "sampled_tree_peak_mib": peak / 1024**2,
            "stage_wall_s": time.monotonic() - start}


def run(args):
    from tools.gen2_benchmark_runner import safe_probe

    if any(os.getenv(k) != v for k, v in FLAGS.items()):
        raise RuntimeError("Unexpected benchmark flags")
    if not 0 < args.soft < args.hard < args.total <= 3330 or not 1 <= args.target <= 305:
        raise ValueError("Invalid budget or target")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if head != os.environ["GITHUB_SHA"]:
        raise RuntimeError("Unexpected checkout")
    args.output.mkdir()
    status = {"sha": head, "runner": args.label, "players": 1040, "seed": 2030001,
              "planned_seasons": 4, "target_ordinal": args.target, "soft_budget_s": args.soft,
              "flags": FLAGS, "runner_before": safe_probe()}
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="hourly-private-", dir=os.environ["RUNNER_TEMP"]) as folder:
        scratch = Path(folder)
        argv = [sys.executable, "-m", "tools.measure_gen2_hourly_endurance"]
        sim = monitor(argv + ["child", str(scratch), str(args.output), str(args.soft), str(args.target)],
                      start + args.hard, scratch, "simulation")
        status["simulation"] = sim
        child_path = args.output / "child.json"
        status["boundary_stop"] = json.loads(child_path.read_text()) if child_path.exists() else None
        rows = rows_at(args.output)
        status["commands"] = len(rows)
        status["last_saved_ordinal"] = rows[-1]["after_ordinal"] if rows else None
        status["matches"] = sum(row["matches"] for row in rows)
        status["last_saved_elapsed_s"] = rows[-1]["elapsed_s"] if rows else None
        status["phase_s"] = {name: sum(row["wall_s"] for row in rows if row["action"] == name)
                             for name in sorted({row["action"] for row in rows})}
        status["phase_preview_execute_save_s"] = {k: sum(row[k] for row in rows) for k in ("preview_s", "execute_s", "save_s")}
        status["audit"] = {"status": "not_attempted"}
        if rows and sim["exit_code"] == 0 and not sim["forced_stop"] and time.monotonic() < start + args.total - 10:
            verification = monitor(argv + ["audit", str(scratch), str(args.output)],
                                   start + args.total, scratch, "cold-audit")
            status["audit"] = verification
            proof = args.output / "audit.json"
            if proof.exists():
                status["audit"].update(json.loads(proof.read_text()))
            else:
                status["audit"]["status"] = "incomplete"
        status["runner_after"] = safe_probe()
    write_json(args.output / "summary.json", status)
    print(json.dumps({k:v for k,v in status.items() if k not in ("runner_before", "runner_after")}), flush=True)
    if not rows or (sim["exit_code"] != 0 and not sim["forced_stop"]):
        return 1
    if status["audit"].get("exit_code", 0) != 0 and not status["audit"].get("forced_stop"):
        return 1
    if args.target == 2 and (status["last_saved_ordinal"] != 2 or status["audit"].get("status") != "verified"):
        return 1
    return 0


def compare(folder, output):
    reports = []
    for path in sorted(folder.glob("*/summary.json")):
        report = json.loads(path.read_text())
        rows = rows_at(path.parent)
        if len(rows) != report["commands"]:
            raise ValueError("Command evidence length mismatch")
        reports.append((report, rows))
    if not reports:
        raise ValueError("No runner evidence")
    summaries = [r for r,_ in reports]
    for key in ("sha", "players", "seed", "planned_seasons", "target_ordinal", "flags", "soft_budget_s"):
        if any(r[key] != summaries[0][key] for r in summaries):
            raise ValueError("Incompatible run configuration")
    common = min(len(rows) for _,rows in reports)
    first = next((i+1 for i in range(common)
                  if len({rows[i]["identity"] for _,rows in reports}) != 1), None)
    comparison = {"runner_count":len(reports), "expected_runner_count":4,
                  "common_commands":common, "common_identity_match":common > 0 and first is None,
                  "first_divergent_command":first,
                  "runner_results":[{**r, "wall_at_common_saved_command_s":rows[common-1]["elapsed_s"] if common else None,
                                     "ordinal_at_common":rows[common-1]["after_ordinal"] if common else None}
                                    for r,rows in reports],
                  "limitations":"Independent allocations, not paired code speedups; interrupted or incomplete audit is not acceptance."}
    write_json(output, comparison)
    print(json.dumps(comparison, sort_keys=True))
    return 0 if len(reports) == 4 and common > 0 and first is None else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run")
    p.add_argument("--label", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--soft", type=int, default=3120)
    p.add_argument("--hard", type=int, default=3210)
    p.add_argument("--total", type=int, default=3330)
    p.add_argument("--target", type=int, default=305)
    for name in ("child", "audit"):
        p = sub.add_parser(name)
        p.add_argument("scratch", type=Path)
        p.add_argument("aggregate", type=Path)
        if name == "child":
            p.add_argument("seconds", type=int)
            p.add_argument("target", type=int)
    p = sub.add_parser("compare")
    p.add_argument("folder", type=Path)
    p.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "child":
        child(args.scratch, args.aggregate, args.seconds, args.target)
    elif args.command == "audit":
        audit(args.scratch, args.aggregate)
    elif args.command == "compare":
        return compare(args.folder, args.output)
    else:
        return run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
