"""Historical #1958 buuk Saved v2 benchmark, shortened diagnostic only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

import psutil

ENGINE_SHA = "c1d3b8964c51805f86569b0d953caab271f3f8a7"
HARNESS_SHA = "51dbde8990e0118af9827485ac12d3f27286c3e4"
MAX_RSS = 8192 * 1024**2
RESERVE = 1536 * 1024**2


def head(path):
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()


def selected(row, keys):
    return {k: row[k] for k in keys if k in row}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--harness-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--platform", required=True)
    a = parser.parse_args()
    engine, harness = a.engine.resolve(), a.harness_root.resolve()
    observer = Path(__file__).with_name("observe_giant_portable.py").resolve()
    old = harness / "scripts" / "giant_native_five_season_load.py"
    if head(engine) != ENGINE_SHA or head(harness) != HARNESS_SHA:
        raise RuntimeError("Historical benchmark pin mismatch")
    a.output.mkdir()
    started = time.monotonic()
    stop = None
    peak = 0
    with tempfile.TemporaryDirectory(prefix="legacy-giant-private-", dir=os.environ["RUNNER_TEMP"]) as folder:
        scratch = Path(folder)
        private = scratch / "evidence"
        cmd = [sys.executable, str(observer), str(engine), str(old), str(private),
               "--profile", "compatible", "--seasons", "5", "--editions-per-season", "60",
               "--born-per-season", "80", "--saved-v2", "--players", "1000",
               "--budget-minutes", "48", "--allow-five-season-run"]
        with (scratch / "private.log").open("w", encoding="utf-8") as log:
            proc = subprocess.Popen(cmd, cwd=engine, stdout=log, stderr=subprocess.STDOUT)
            while proc.poll() is None:
                try:
                    p = psutil.Process(proc.pid)
                    tree = [p, *p.children(recursive=True)]
                    total = 0
                    for process in tree:
                        try:
                            total += process.memory_info().rss
                        except psutil.NoSuchProcess:
                            pass
                    peak = max(peak, total)
                except psutil.NoSuchProcess:
                    if proc.poll() is not None:
                        break
                if peak >= MAX_RSS:
                    stop = "8GiB_tree_guard"
                elif psutil.virtual_memory().available < RESERVE:
                    stop = "host_ram_reserve"
                elif shutil.disk_usage(scratch).free < 5 * 1024**3:
                    stop = "disk_reserve"
                elif time.monotonic() - started >= 3120:
                    stop = "hard_stage_deadline"
                if stop:
                    try:
                        tree = psutil.Process(proc.pid).children(recursive=True)
                        for process in reversed(tree):
                            try:
                                process.kill()
                            except psutil.NoSuchProcess:
                                pass
                    except psutil.NoSuchProcess:
                        pass
                    if proc.poll() is None:
                        proc.kill()
                    break
                time.sleep(0.5)
            proc.wait(timeout=10)
        report = {"engine_sha": ENGINE_SHA, "harness_sha": HARNESS_SHA,
                  "harness_sha256": hashlib.sha256(old.read_bytes()).hexdigest(),
                  "platform_label": a.platform, "platform": platform.platform(),
                  "cpu": platform.processor(), "logical_cpus": os.cpu_count(),
                  "ram_bytes": psutil.virtual_memory().total,
                  "python": platform.python_version(),
                  "profile": "historical compatible Saved v2, 1000 initial players, 5 W52 seasons, 60 Main-only Editions/year, 80 births/year",
                  "soft_budget_minutes": 48, "forced_stop": stop, "exit_code": proc.returncode,
                  "elapsed_s": time.monotonic() - started, "sampled_tree_peak_mib": peak / 1024**2}
        if Path("/proc/cpuinfo").exists():
            report["cpu_models"] = sorted({line.split(":",1)[1].strip()
                                           for line in Path("/proc/cpuinfo").read_text().splitlines()
                                           if line.startswith("model name")})
        if (private / "summary.json").exists():
            raw = json.loads((private / "summary.json").read_text(encoding="utf-8"))
            report["historical_summary"] = selected(raw, ("status","elapsed_seconds","budget_minutes",
                "sqlite_bytes","sqlite_wal_bytes","sqlite_total_bytes","peak_rss_kib","seasons_completed",
                "editions_completed","matches_completed","initial_players","final_players",
                "new_player_ids_seen","saved_revision_count","save_count","last_completed_week","last_completed_season"))
        weeks = []
        operations = {}
        if (private / "timeline.jsonl").exists():
            for line in (private / "timeline.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("kind") == "week_completed":
                    weeks.append(selected(row, ("season","week","elapsed_seconds","duration_seconds","players",
                        "new_arrivals_active","editions_completed","sqlite_bytes","sqlite_wal_bytes","sqlite_total_bytes","max_rss_kib")))
                elif row.get("kind") == "operation":
                    key = row["operation"]
                    item = operations.setdefault(key, {"count":0,"wall_s":0.0})
                    item["count"] += 1
                    item["wall_s"] += row["duration_seconds"]
        report["completed_weeks"] = weeks
        report["operation_totals"] = operations
        (a.output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, sort_keys=True))
    # Historical harness code 3 is the expected budget exhaustion, not full acceptance.
    return 0 if (proc.returncode in (0, 3) or stop) and report.get("historical_summary") else 1


if __name__ == "__main__":
    raise SystemExit(main())
