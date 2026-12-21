"""Nightly, isolated FAX endurance evidence, on one exact candidate.

Only generated data. The runner-local database, reports, Saved roots/IDs, and
raw logs are never uploaded. Public weekly rows are numeric aggregates plus
a one-way cumulative digest of the *sequence* of Saved identities.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

SHA = "8019e5b7f88ba9d450ca6650b261cb39b0bcb56b"
TARGET = 244  # S0 plus three complete 61-week sporting seasons, opens S4
BOUNDARIES = (122, 183, 244)
PLAYERS = 1040
SEED = 2030001
PLAN = 4
WEEK_FIELDS = (
    "season", "week", "ordinal", "wall_s", "cpu_total_s", "preview_s",
    "execute_s", "save_s", "entry_s", "draw_s", "slot_s", "confirm_s",
    "transition_s", "entries", "draws", "slots", "matches", "rallies",
    "confirmed", "finals_admissions", "finals_draws", "finals_matches",
    "finals_confirmed", "rss_kb", "peak_rss_kb", "db_bytes", "wal_bytes",
    "mem_available_mb", "disk_free_gb",
)
SPORT_FIELDS = ("entries", "draws", "slots", "matches", "confirmed",
                "finals_admissions", "finals_draws", "finals_matches",
                "finals_confirmed")
COUNTS = ("ordinary_editions_drawn", "ordinary_editions_confirmed",
          "ordinary_matches_played", "finals_editions_drawn",
          "finals_editions_confirmed", "finals_matches_played",
          "persisted_matches_played")
NATIVE = ("calls", "bytes", "fallback", "composed_slots", "reused_results")


def dump(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(path):
    if not path.exists():
        return []
    raw = path.read_text(encoding="utf-8")
    # Ignore at most one interrupted last write, never skip an earlier row.
    if raw and not raw.endswith("\n"):
        raw = raw.rpartition("\n")[0]
    return [json.loads(line) for line in raw.splitlines() if line]


def aggregate_rows(paths):
    rows = []
    digest = bytes(32)
    for path in paths:
        for row in read_rows(path):
            if row["ordinal"] != len(rows):
                raise ValueError("Non-contiguous or duplicate weekly evidence")
            identity = [row["ordinal"], row["head_id"], row["head_root"]]
            if not all(isinstance(value, str) and value for value in identity[1:]):
                raise ValueError("Missing Saved identity")
            digest = hashlib.sha256(digest + json.dumps(
                identity, separators=(",", ":"), ensure_ascii=True
            ).encode()).digest()
            item = {key: row[key] for key in WEEK_FIELDS}
            item["prefix_digest"] = digest.hex()
            item["native"] = {key: row["serial_delta"].get(key, 0) for key in NATIVE}
            rows.append(item)
    return rows


def process(cmd, cwd, log, timeout, progress=None):
    """Bound even a single stuck week; raw subprocess output stays local."""
    if timeout <= 0:
        return 124
    end = time.monotonic() + timeout
    with log.open("x", encoding="utf-8") as file:
        child = subprocess.Popen(cmd, cwd=cwd, stdout=file, stderr=subprocess.STDOUT)
        try:
            last = 0.0
            while child.poll() is None:
                now = time.monotonic()
                if now >= end:
                    child.terminate()
                    try:
                        child.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
                    return 124
                if progress and now - last >= 300:
                    progress()
                    last = now
                time.sleep(min(10, max(0.1, end - now)))
            return child.returncode
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def audit_child(mode, db, report_path, output):
    # This is a new process after the original writer has exited.
    from tools import bench_fax_v03_full_season as base
    base.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit

    report = read(report_path)
    run = report["run_id"]
    branch = report["branch_id"]
    expected = (report["integrity"]["final_head_id"], report["integrity"]["final_head_root"])
    start = time.perf_counter()
    if mode == "lifecycle":
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as cn:
            if cn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("SQLite integrity check failed")
        integrity_s = time.perf_counter() - start
        t = time.perf_counter()
        with closing(L5Store(db, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
            reopen_s = time.perf_counter() - t
            if (rt.head_id, rt.head_root) != expected or rt.pending:
                raise ValueError("Cold process did not reopen exact clean Saved head")
            t = time.perf_counter()
            audit_checkpoint(store, run, rt.head_id, rt.head_root)
            checkpoint_s = time.perf_counter() - t
            dump(output, {"status": "checkpoint_verified", "sqlite_integrity_s": integrity_s,
                          "cold_reopen_s": reopen_s, "checkpoint_audit_s": checkpoint_s})
            target = next((row["source_saved_head"] for row in reversed(report["finals_reservations"])
                           if row["source_saved_head"]), None)
            if not target or target == expected[0]:
                raise ValueError("No historical Finals Restore target")
            # Leave room both for SQLite backup and for work on that copy.
            if shutil.disk_usage(db.parent).free < 2 * db.stat().st_size + 3 * 2**30:
                dump(output, {**read(output), "status": "restore_disk_guard"})
                return 3
            seq = int(expected[0].split("-")[-1])
            restore = base._restore_on_copy(store, run, branch, *expected, target,
                                            f"rev-restore-{seq + 1:06d}")
            rt._check_head()
            if (rt.head_id, rt.head_root) != expected:
                raise ValueError("Reference head moved during isolated Restore")
        dump(output, {**read(output), "status": "passed",
                      "restore_s": restore["restore_s"], "backup_copy_s": restore["copy_s"]})
    else:
        with closing(L5Store(db, run_id=run)) as store:
            def progress(count, _rid):
                if count % 100 == 0:
                    dump(output, {"status": "running", "revisions_reexecuted": count,
                                  "wall_s": round(time.perf_counter() - start, 3)})
            result = replay_audit(store, run, branch, from_anchor=False, anchor=False, progress=progress)
            if result["anchor"] != "not-used" or result["head"] != expected[0] or result["steps"] <= 0:
                raise ValueError("Replay did not reach exact expected head without anchor")
        dump(output, {"status": "passed", "revisions_reexecuted": result["revisions"],
                      "steps": result["steps"], "wall_s": round(time.perf_counter() - start, 3)})
    return 0


def run(candidate, private, output, lane):
    private.mkdir(parents=True, exist_ok=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    db = private / "career.sqlite"
    paths = []
    reports = []
    legs = []
    last_report = None
    status = "incomplete"
    lifecycle = {"status": "not_run"}
    replay = {"status": "not_run"}
    start = time.monotonic()
    stop_at = datetime.now(timezone.utc) + timedelta(minutes=245)
    simulation_hard = start + 260 * 60
    total_hard = start + 325 * 60
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=candidate, text=True).strip() != SHA:
        raise ValueError("Candidate SHA mismatch")
    targets = (TARGET,) if lane == "continuous" else BOUNDARIES

    def snapshot():
        rows = aggregate_rows(paths)
        native = {k: sum(row["native"][k] for row in rows) for k in NATIVE}
        dump(output, {
            "schema": "gen2_generated_fax_night.v1", "tested_sha": SHA,
            "lane": lane, "players": PLAYERS, "seed": SEED, "planned_seasons": PLAN,
            "target_ordinal": TARGET, "status": status, "observed_weeks": len(rows),
            "native": native, "legs": legs, "lifecycle": lifecycle, "anchor_free_replay": replay,
            "elapsed_s": round(time.monotonic() - start, 3),
            "weekly": rows,
        })
        return rows

    def show_progress():
        rows = snapshot()
        print(f"{lane}: {len(rows)}/{TARGET} saved weeks; "
              f"elapsed {(time.monotonic()-start)/60:.1f} min", flush=True)

    try:
        for i, target in enumerate(targets):
            if datetime.now(timezone.utc) >= stop_at:
                status = "deadline_stop"
                break
            prefix = private / f"leg-{i+1}"
            weeks = prefix.with_suffix(".jsonl")
            report_path = prefix.with_suffix(".json")
            paths.append(weeks)
            command = [
                sys.executable, "-m", "tools.bench_fax_endurance", "run",
                "--label", "Frozen integration overnight", "--leg", str(i+1),
                "--db", str(db), "--jsonl-out", str(weeks), "--json-out", str(report_path),
                "--players", str(PLAYERS), "--seed", str(SEED), "--planned-seasons", str(PLAN),
                "--target-ordinal", str(target), "--stop-after-utc", stop_at.isoformat(),
                "--min-mem-mb", "2048", "--min-disk-gb", "6",
                "--no-verify-reopen", "--no-verify-restore",
            ]
            if i:
                command.append("--resume")
            rc = process(command, candidate, prefix.with_suffix(".log"),
                         simulation_hard - time.monotonic(), show_progress)
            rows = aggregate_rows(paths)
            info = {"target_ordinal": target, "returncode": rc, "observed_weeks": len(rows)}
            if report_path.exists():
                report = read(report_path)
                expected_config = (PLAYERS, SEED, PLAN, target, "on")
                config = report["config"]
                if tuple(config[k] for k in ("players", "seed", "planned_seasons",
                                             "target_ordinal", "cpp_canonical")) != expected_config:
                    raise ValueError("Endurance report config mismatch")
                if report["weeks_observed"] != len(read_rows(weeks)):
                    raise ValueError("Leg report does not match weekly evidence")
                if not report["native_cpp_writer"]["loaded"]:
                    raise ValueError("Native module not loaded")
                stats = report["serialization"]
                if stats.get("fallback", 0):
                    raise ValueError("Native writer fallback")
                if rows and read_rows(weeks):
                    last = read_rows(weeks)[-1]
                    if (last["head_id"], last["head_root"]) != (
                        report["integrity"]["final_head_id"], report["integrity"]["final_head_root"]
                    ):
                        raise ValueError("Report head differs from last weekly Save")
                info.update({"status": report["status"],
                             "totals": {k: v for k, v in report["totals"].items()
                                        if isinstance(v, (int, float))},
                             "counts": {k: report["sporting_counts"][k] for k in COUNTS},
                             "native": {k: stats.get(k, 0) for k in NATIVE}})
                reports.append(report)
                # Retain exact report for a *new* cold-process verification.
                if rc == 0:
                    last_report = report_path
            else:
                info["status"] = "missing_report"
            legs.append(info)
            print(f"{lane}: leg {i+1}, {info['status']}, {len(rows)} saved weeks, rc={rc}", flush=True)
            if rc or not report_path.exists():
                status = "simulation_failed" if rc != 124 else "hard_timeout"
                break
            if info["status"] != "completed" or len(rows) != target:
                status = info["status"] if info["status"] != "completed" else "unexpected_coverage"
                break
            status = "simulation_complete" if target == TARGET else "incomplete"
            snapshot()

        rows = snapshot()
        # Do not use any older saved report if a subsequent process failed mid-week.
        if last_report and legs[-1]["returncode"] == 0 and rows and len(rows) >= 122:
            report = read(last_report)
            counts = report["sporting_counts"]
            child = [sys.executable, str(Path(__file__).resolve()), "audit",
                     "--db", str(db), "--report", str(last_report)]
            result_path = private / "lifecycle.json"
            rc = process(child + ["--mode", "lifecycle", "--output", str(result_path)],
                         candidate, private / "lifecycle.log",
                         min(40 * 60, total_hard - time.monotonic()))
            lifecycle = read(result_path) if result_path.exists() else {"status": "missing_result"}
            lifecycle["returncode"] = rc
            if rc:
                lifecycle["status"] = "timeout" if rc == 124 else lifecycle["status"] + "_incomplete"
            print(f"{lane}: lifecycle {lifecycle['status']}, rc={rc}", flush=True)
            snapshot()
            if lane == "restarted" and lifecycle["status"] == "passed":
                remaining = total_hard - time.monotonic()
                if remaining > 10 * 60:
                    result_path = private / "replay.json"
                    rc = process(child + ["--mode", "replay", "--output", str(result_path)],
                                 candidate, private / "replay.log", min(110 * 60, remaining),
                                 lambda: print("Anchor-free actual replay still running", flush=True))
                    replay = read(result_path) if result_path.exists() else {"status": "missing_result"}
                    replay["returncode"] = rc
                    if rc:
                        replay["status"] = "timeout" if rc == 124 else "failed"
                    print(f"{lane}: independent replay {replay['status']}, rc={rc}", flush=True)
                    snapshot()
            if status == "simulation_complete":
                if (counts["ordinary_editions_drawn"], counts["ordinary_editions_confirmed"],
                        counts["finals_editions_drawn"], counts["finals_editions_confirmed"]) != (225, 225, 3, 3):
                    status = "sporting_coverage_failed"
                elif lifecycle["status"] != "passed":
                    status = "lifecycle_incomplete"
                elif not sum(r["native"]["calls"] for r in rows) or any(r["native"]["fallback"] for r in rows):
                    status = "native_evidence_failed"
                elif lane == "restarted" and replay.get("status") == "failed":
                    status = "replay_failed"
                else:
                    status = "endurance_passed"
        snapshot()
        return 0 if status == "endurance_passed" else 2
    except Exception as exc:
        # Keep raw exception/trace details in runner-local storage.
        import traceback
        (private / "orchestrator-error.log").write_text(traceback.format_exc(), encoding="utf-8")
        status = "orchestrator_failed"
        print(f"{lane}: orchestration failed: {type(exc).__name__}", flush=True)
        try:
            snapshot()
        except Exception:
            dump(output, {"tested_sha": SHA, "lane": lane, "status": status,
                          "observed_weeks": 0, "weekly": []})
        return 2


def compare(continuous, restarted, output):
    a, b = read(continuous), read(restarted)
    for data, lane in ((a, "continuous"), (b, "restarted")):
        if data.get("schema") != "gen2_generated_fax_night.v1" or data["lane"] != lane:
            raise ValueError("Wrong result schema/lane")
        if (data["tested_sha"], data["players"], data["seed"], data["target_ordinal"],
                data["planned_seasons"]) != (SHA, PLAYERS, SEED, TARGET, PLAN):
            raise ValueError("Wrong candidate or simulation input")
        if len(data["weekly"]) != data["observed_weeks"]:
            raise ValueError("Incorrect evidence count")
        for i, row in enumerate(data["weekly"]):
            if row["ordinal"] != i or len(row["prefix_digest"]) != 64:
                raise ValueError("Invalid weekly evidence sequence")
    common = min(len(a["weekly"]), len(b["weekly"]))
    mismatch = []
    for x, y in zip(a["weekly"][:common], b["weekly"][:common]):
        if x["prefix_digest"] != y["prefix_digest"] or any(x[k] != y[k] for k in SPORT_FIELDS):
            mismatch.append(x["ordinal"])
            break
    full = common == TARGET and not mismatch and all(
        r["status"] == "endurance_passed" for r in (a, b)
    )
    result = {"tested_sha": SHA, "target_ordinal": TARGET, "common_weeks": common,
              "first_mismatch_ordinal": mismatch[0] if mismatch else None,
              "full_endurance_pair_passed": full, "lanes": {}, "replay": b["anchor_free_replay"]}
    for data in (a, b):
        summaries = []
        for season in sorted({r["season"] for r in data["weekly"]}):
            weeks = [r for r in data["weekly"] if r["season"] == season]
            summaries.append({"season": season, "weeks": len(weeks),
                              "wall_s": round(sum(r["wall_s"] for r in weeks), 3),
                              "peak_rss_mib": round(max(r["peak_rss_kb"] for r in weeks)/1024, 3),
                              "end_rss_mib": round(weeks[-1]["rss_kb"]/1024, 3),
                              "last_db_mib": round(weeks[-1]["db_bytes"]/2**20, 3),
                              **{k: sum(r[k] for r in weeks) for k in SPORT_FIELDS}})
        result["lanes"][data["lane"]] = {"status": data["status"], "weeks": data["observed_weeks"],
                                        "lifecycle": data["lifecycle"], "seasons": summaries}
    dump(output, result)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if full else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("run")
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--private", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--lane", choices=("continuous", "restarted"), required=True)
    p = subs.add_parser("audit")
    p.add_argument("--mode", choices=("lifecycle", "replay"), required=True)
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p = subs.add_parser("compare")
    p.add_argument("--continuous", type=Path, required=True)
    p.add_argument("--restarted", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    if a.command == "run":
        return run(a.candidate.resolve(), a.private.resolve(), a.output.resolve(), a.lane)
    if a.command == "audit":
        return audit_child(a.mode, a.db.resolve(), a.report.resolve(), a.output.resolve())
    return compare(a.continuous, a.restarted, a.output)


if __name__ == "__main__":
    raise SystemExit(main())
