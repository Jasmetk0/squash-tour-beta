"""Controlled L5 benchmark on authenticated native SQLite copies (Linux, CPython 3.11)."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import time


ORIGINAL = "02d8173b95afd7415e0ea51ad31add79e69d1a00"
INTEGRATED = "580e8ffb6d095c5f932e9aa7b209dce547338a6f"
SCHEDULE = "77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db"
SEGMENT = Path(__file__).with_name("segment.py").resolve()
# Original L5 and integrated L5/K-27 have no worker pool enabled by default.
MODES = {
    "A": ("original", 0, "full", 0),
    "B": ("integrated", 0, "full", 0),
    "S": ("candidate", 0, "full", 0),
    "P": ("candidate", 4, "full", 0),
    "K": ("candidate", 4, "compact", 0),
    "C": ("candidate", 4, "compact", 1),
}


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def commit(tree):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tree, text=True).strip()


def process_tree(pid):
    """Sum current resident pages of the live process tree at one sample."""
    pending = {pid}
    seen = set()
    total = 0
    while pending:
        process = pending.pop()
        if process in seen:
            continue
        seen.add(process)
        path = Path("/proc") / str(process)
        try:
            total += int((path / "statm").read_text().split()[1])
            for children in (path / "task").glob("*/children"):
                pending.update(map(int, children.read_text().split()))
        except (FileNotFoundError, ProcessLookupError, IndexError):
            continue
    return total * os.sysconf("SC_PAGE_SIZE") // 1024


def launch(args, arm, database, label, offset, weeks, *, prepare=False):
    engine, workers, transport, ranking = MODES[arm]
    tree = args.trees / engine
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    env.update(PYTHONHASHSEED="0", BETA_ENGINE_MATCH_WORKERS="0", BETA_ENGINE_NEW_RUN_SAVED_STORAGE="saved_v2",
               PYTHONPATH=os.pathsep.join(map(str, (tree / "src", tree, args.trees / "schedule/scripts"))),
               G2_L5="1", G2_SHARE="1", G2_INCR="1", G2_K27=str(int(arm != "A")),
               G2_PARALLEL=str(workers), G2_PARALLEL_INPUT=transport, G2_PARALLEL_TRANSFER="json",
               G2_SLOT_RANKING=str(ranking))
    output = args.out / (label + ".jsonl")
    command = [sys.executable, "-u", str(SEGMENT), "prepare" if prepare else "segment", str(database),
               "--weeks", str(weeks), "--offset", str(offset)]
    for name in ("population", "width", "editions", "size"):
        command.extend(["--" + name, str(getattr(args, name))])
    peak = 0
    started = time.perf_counter()
    with output.open("x") as stream:
        with subprocess.Popen(command, cwd=tree, env=env, stdout=stream) as child:
            while child.poll() is None:
                peak = max(peak, process_tree(child.pid))
                try:
                    child.wait(timeout=0.1)
                except subprocess.TimeoutExpired:
                    pass
            if child.returncode:
                raise RuntimeError(f"{label} exited with {child.returncode}")
    elapsed = time.perf_counter() - started
    rows = [json.loads(line) for line in output.read_text().splitlines() if line.startswith('{"op":')]
    print("PROCESS", label, round(elapsed, 3), "s", peak, "KiB", flush=True)
    return rows, elapsed, peak


def run_trial(args, source, arm, trial, input_hash):
    database = args.work / f"{trial}.sqlite"
    shutil.copyfile(source, database)
    if sha(database) != input_hash:
        raise RuntimeError("Input byte mismatch")
    trace = []
    processes = []
    starts = list(range(0, args.weeks, args.block)) + [args.weeks]
    for offset in starts:
        weeks = min(args.block, args.weeks - offset)
        rows, elapsed, peak = launch(args, arm, database, f"{trial}-{offset}", offset, weeks)
        if not rows or rows[0]["op"] != "open" or rows[-1]["op"] != "closed":
            raise RuntimeError("Missing open or close evidence")
        if sum(row["op"] == "week" for row in rows) != weeks:
            raise RuntimeError("Incomplete segment")
        if trace:
            last = next(row for row in reversed(trace) if row["op"] == "week")
            if any(last[key] != rows[0][key] for key in ("logical", "root")):
                raise RuntimeError(f"Restart mismatch at {offset}")
        trace.extend(rows)
        processes.append(dict(offset=offset, wall=elapsed, tree_peak_kib=peak))
    weeks = [row for row in trace if row["op"] == "week"]
    closes = [row for row in trace if row["op"] == "closed"]
    replay, = [row for row in trace if row["op"] == "replay"]
    commands = sum(len(row["commands"]) for row in weeks)
    saves = sum(len(row["saved"]) for row in weeks)
    matches = sum(len(row["matches"]) for row in weeks)
    if (replay["report"]["head"], replay["report"]["steps"], replay["report"]["revisions"]) != (
            weeks[-1]["logical"]["head"], commands, saves):
        raise RuntimeError("Full replay did not cover the committed command stream")
    if args.weeks >= args.width and not any("season-transition" in row["times"] for row in weeks):
        raise RuntimeError("Season transition missing")
    pool = Counter()
    timings, phases = Counter(), Counter()
    for index, row in enumerate(weeks):
        timings.update(row["times"])
        phases.update(row["runtime_phases"])
        if (index + 1) % args.block == 0 or index + 1 == len(weeks):
            stats = dict(row["pool"])
            peak = stats.pop("worker_hwm_mb", 0)
            pool["worker_hwm_mb"] = max(pool["worker_hwm_mb"], peak)
            pool.update(stats)
    if pool["restarts"] or pool["parent_fallback"]:
        raise RuntimeError("Unexpected worker recovery")
    if MODES[arm][1] and (not pool["matches"] or not pool["input_transfer_bytes"]):
        raise RuntimeError("No parallel worker evidence")
    if any(replay["pool"].get(key, 0) for key in ("restarts", "parent_fallback")):
        raise RuntimeError("Worker recovery during replay")
    result = dict(trial=trial, arm=arm, sha256=input_hash, processes=processes,
                  total_wall=sum(p["wall"] for p in processes), play_wall=sum(row["wall"] for row in weeks),
                  parent_cpu=sum(row["parent_cpu"] for row in closes),
                  child_cpu=sum(row["child_cpu"] for row in closes),
                  parent_hwm_kib=max(row["parent_hwm_kib"] for row in closes),
                  tree_peak_kib=max(p["tree_peak_kib"] for p in processes),
                  db_bytes=closes[-1]["db_bytes"], peak_db_wal_bytes=max(row["db_wal_bytes"] for row in weeks),
                  commands=commands, saves=saves, matches=matches, times=timings, runtime_phases=phases,
                  initial_open=trace[0]["wall"], cold_reopen=[r["wall"] for r in trace[1:] if r["op"] == "open"],
                  replay=replay["wall"], pool=pool, replay_pool=replay["pool"],
                  early=[row["wall"] for row in weeks[:5]], late=[row["wall"] for row in weeks[-5:]],
                  first=trace[0]["logical"]["week"], end=weeks[-1]["logical"]["week"])
    (args.out / f"{trial}.json").write_text(json.dumps(result, indent=2) + "\n")
    print("TRIAL", json.dumps(result), flush=True)
    database.unlink()
    return weeks


def compare(reference, candidate, *, roots):
    for index, (left, right) in enumerate(zip(reference, candidate, strict=True)):
        for field in ("logical", "inspected", "commands", "matches"):
            if left[field] != right[field]:
                raise RuntimeError(f"Sporting mismatch in week {index}: {field}")
        if [item[0] for item in left["saved"]] != [item[0] for item in right["saved"]]:
            raise RuntimeError(f"Saved identity mismatch in week {index}")
        if roots and left["saved"] != right["saved"]:
            raise RuntimeError(f"Saved root mismatch in week {index}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trees", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidate")
    parser.add_argument("--order", default="BA")
    for option in ("population", "width", "editions", "size", "weeks", "block"):
        parser.add_argument("--" + option, type=int, required=True)
    args = parser.parse_args()
    args.work, args.out, args.trees = args.work.resolve(), args.out.resolve(), args.trees.resolve()
    if args.order[0] != "B" or any(arm not in MODES for arm in args.order):
        raise ValueError("Start with the integrated baseline and known modes")
    args.work.mkdir(exist_ok=False, parents=True)
    args.out.mkdir(exist_ok=False, parents=True)
    pins = {"original": ORIGINAL, "integrated": INTEGRATED, "schedule": SCHEDULE}
    if args.candidate:
        pins["candidate"] = args.candidate
    for name, pin in pins.items():
        if commit(args.trees / name) != pin:
            raise RuntimeError(f"Expected immutable commit {pin} in {name}")
    source = args.work / "source.sqlite"
    launch(args, "B", source, "prepare", 0, 0, prepare=True)
    if Path(str(source) + "-wal").exists():
        raise RuntimeError("Uncheckpointed input")
    input_hash = sha(source)
    metadata = dict(args=vars(args), pins=pins, modes=MODES, sha256=input_hash, bytes=source.stat().st_size,
                    harness=sha(Path(__file__)), segment=sha(SEGMENT),
                    python=platform.python_version(), platform=platform.platform(), sqlite=sqlite3.sqlite_version,
                    cpus=sorted(os.sched_getaffinity(0)), cpu_model=next(line for line in
                    Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")),
                    deps={k: version(k) for k in ("sqlalchemy", "pydantic", "pydantic-core", "fastapi", "pytest")})
    (args.out / "settings.json").write_text(json.dumps(metadata, indent=2, default=str) + "\n")
    print("INPUT", json.dumps(metadata, default=str), flush=True)
    reference = None
    for index, arm in enumerate(args.order):
        trial = f"{index + 1}{arm}"
        rows = run_trial(args, source, arm, trial, input_hash)
        if reference is None:
            reference = rows
        else:
            compare(reference, rows, roots=arm != "A")
            print("PROOF", trial, "logical agreement with B, roots compared:", arm != "A", flush=True)
    if sha(source) != input_hash:
        raise RuntimeError("Source changed during measurement")
    print("VERIFIED", args.order, input_hash)


if __name__ == "__main__":
    main()
