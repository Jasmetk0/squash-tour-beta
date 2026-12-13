"""Controlled L5 benchmark on authenticated native SQLite copies (Linux, CPython 3.11)."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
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
    "C": ("sequential", 0, "full", 0),
    "D": ("candidate", 0, "full", 0),
}


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def commit(tree):
    return subprocess.check_output(["/usr/bin/git", "rev-parse", "HEAD"], cwd=tree, text=True).strip()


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


@dataclass(frozen=True)
class Segment:
    arm: str
    label: str
    offset: int = 0
    weeks: int = 0
    mode: str = "segment"


def environment(args, arm):
    engine, workers, transport, ranking = MODES[arm]
    tree = args.trees / engine
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    env.update(PYTHONHASHSEED="0", BETA_ENGINE_MATCH_WORKERS="0", BETA_ENGINE_NEW_RUN_SAVED_STORAGE="saved_v2",
               PYTHONPATH=os.pathsep.join(map(str, (tree / "src", tree, args.trees / "schedule/scripts"))),
               G2_L5="1", G2_SHARE="1", G2_INCR="1", G2_K27=str(int(arm != "A")),
               G2_PARALLEL=str(workers), G2_PARALLEL_INPUT=transport, G2_PARALLEL_TRANSFER="json",
               G2_SLOT_RANKING=str(ranking), G2_SERIAL_RESULT_BYTES=str(int(arm in {"C", "D"})),
               G2_CPP_CANONICAL="on" if arm == "D" else "off")
    return tree, env


def sample_peak(child):
    peak = 0
    while child.poll() is None:
        peak = max(peak, process_tree(child.pid))
        try:
            child.wait(timeout=0.1)
        except subprocess.TimeoutExpired:
            pass
    return peak


def child_arguments(args, database, segment):
    values = ["-u", str(SEGMENT), segment.mode, str(database),
              "--weeks", str(segment.weeks), "--offset", str(segment.offset)]
    for name in ("population", "width", "editions", "size"):
        values.extend(["--" + name, str(getattr(args, name))])
    return values


def launch(args, database, segment):
    tree, env = environment(args, segment.arm)
    output = args.out / (segment.label + ".jsonl")
    arguments = child_arguments(args, database, segment)
    started = time.perf_counter()
    with output.open("x") as stream:
        with subprocess.Popen([sys.executable, *arguments], cwd=tree, env=env, stdout=stream, shell=False) as child:
            peak = sample_peak(child)
            if child.returncode:
                raise RuntimeError(f"{segment.label} exited with {child.returncode}")
    elapsed = time.perf_counter() - started
    rows = [json.loads(line) for line in output.read_text().splitlines() if line.startswith('{"op":')]
    print("PROCESS", segment.label, round(elapsed, 3), "s", peak, "KiB", flush=True)
    return rows, dict(offset=segment.offset, wall=elapsed, tree_peak_kib=peak)


def records(trace, operation):
    return [row for row in trace if row["op"] == operation]


def validate_segment(rows, previous, count):
    expected = ["week"] * count if count else ["restart_inspect", "replay"]
    if [row["op"] for row in rows] != ["open", *expected, "closed"]:
        raise RuntimeError("Incomplete or reordered segment")
    if previous:
        last = records(previous, "week")[-1]
        if (last["logical"], last["root"]) != (rows[0]["logical"], rows[0]["root"]):
            raise RuntimeError("Restart mismatch at " + last["logical"]["head"])


def check_pool(pool, parallel):
    if pool.get("restarts", 0) + pool.get("parent_fallback", 0):
        raise RuntimeError("Unexpected worker recovery")
    if parallel and min(pool["matches"], pool["input_transfer_bytes"]) <= 0:
        raise RuntimeError("Missing parallel worker or transport evidence")


def totals(weeks, block):
    pool, timings, phases = Counter(), Counter(), Counter()
    for index, row in enumerate(weeks, start=1):
        timings.update(row["times"])
        phases.update(row["runtime_phases"])
        if index % block == 0 or index == len(weeks):
            stats = dict(row["pool"])
            peak = stats.pop("worker_hwm_mb", 0)
            pool["worker_hwm_mb"] = max(pool["worker_hwm_mb"], peak)
            pool.update(stats)
    return pool, timings, phases


def validate_history(weeks, replay):
    commands = sum(len(row["commands"]) for row in weeks)
    saves = sum(len(row["saved"]) for row in weeks)
    matches = sum(len(row["matches"]) for row in weeks)
    if (replay["head"], replay["steps"], replay["revisions"]) != (weeks[-1]["logical"]["head"], commands, saves):
        raise RuntimeError("Full replay did not cover the committed command stream")
    return dict(commands=commands, saves=saves, matches=matches)


def resource_totals(processes, trace):
    closes = records(trace, "closed")
    return dict(processes=processes, total_wall=sum(p["wall"] for p in processes),
                parent_cpu=sum(row["parent_cpu"] for row in closes),
                child_cpu=sum(row["child_cpu"] for row in closes),
                parent_hwm_kib=max(row["parent_hwm_kib"] for row in closes),
                tree_peak_kib=max(p["tree_peak_kib"] for p in processes),
                db_bytes=closes[-1]["db_bytes"], initial_open=trace[0]["wall"],
                cold_reopen=[row["wall"] for row in records(trace[1:], "open")])


def week_totals(weeks):
    return dict(play_wall=sum(row["wall"] for row in weeks),
                peak_db_wal_bytes=max(row["db_wal_bytes"] for row in weeks),
                early=[row["wall"] for row in weeks[:5]], late=[row["wall"] for row in weeks[-5:]],
                end=weeks[-1]["logical"]["week"])


def check_ownership(slot, sharing):
    expected = 1 if sharing else slot["authorities"]
    if (slot["row_groups"], slot["calendars"]) != (expected, slot["authorities"]):
        raise RuntimeError(f"Unexpected ranking ownership: {slot}")


def ranking_evidence(weeks, arm):
    """A populated ranking must exercise the requested decoder on every dense slot."""
    samples = [slot for week in weeks for slot in week["rankings"] if slot["rows"]]
    if arm == "R" and not samples:
        raise RuntimeError("No nonempty ranking to verify in the sequential ranking arm")
    for slot in samples:
        check_ownership(slot, MODES[arm][3])
    return samples


def fingerprint(value):
    canonical = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def matched_history_windows(weeks, width):
    """Compare two complete middle-of-season workloads at the same calendar positions."""
    if len(weeks) < 2 * width or width < 12:
        return []
    windows = []
    for season in range(2):
        sample = [row for row in weeks if row["logical"]["week"][0] == season
                  and 7 <= row["logical"]["week"][1] <= width - 1]
        if len(sample) != width - 7:
            raise RuntimeError("Missing a regular history week")
        counts = {op: sum(len(row[op]) for row in sample) for op in ("matches", "commands", "saved")}
        windows.append(dict(season=season, first_week=6, last_week=width - 2,
                            wall=sum(row["wall"] for row in sample),
                            cpu=sum(row["cpu"] for row in sample),
                            slot=sum(row["times"]["next-slot"] for row in sample),
                            save=sum(row["times"]["save"] for row in sample),
                            transition=sum(row["times"]["transition"] for row in sample),
                            inspect=sum(row["times"]["inspect"] for row in sample),
                            db_wal_bytes_at_end=sample[-1]["db_wal_bytes"],
                            max_parent_hwm_kib=max(row["parent_hwm_kib"] for row in sample),
                            counts=counts))
    if windows[0]["counts"] != windows[1]["counts"]:
        raise RuntimeError("History windows have different workloads")
    return windows


def summarize(args, trial, trace, processes):
    arm = trial[-1]
    weeks = records(trace, "week")
    replay, = records(trace, "replay")
    counts = validate_history(weeks, replay["report"])
    pool, timings, phases = totals(weeks, args.block)
    if args.weeks >= args.width and not timings["season-transition"]:
        raise RuntimeError("Season transition missing")
    check_pool(pool, MODES[arm][1])
    check_pool(replay["pool"], MODES[arm][1])
    for stats in (pool, replay["pool"]):
        if stats.get("reused_results", 0) != (2 * counts["matches"] if arm in {"C", "D"} else 0):
            raise RuntimeError("Unexpected count of reused results")
        if bool(stats.get("calls")) != (arm == "D"):
            raise RuntimeError("Candidate writer was not used as requested")
    if args.weeks >= args.width and not sum(row["developed"] for row in weeks):
        raise RuntimeError("No player attributes changed during the season")
    restart, = records(trace, "restart_inspect")
    boundaries = [row["n"] + 1 for row in weeks if row["times"].get("season-transition")]
    if len(boundaries) != (trace[0]["logical"]["week"][1] - 1 + args.weeks) // args.width:
        raise RuntimeError("Unexpected season transition count")
    result = dict(trial=trial, arm=arm, sha256=args.input_hash, times=timings,
                  rankings=ranking_evidence(weeks, arm),
                  restart_inspect=restart["wall"], boundaries=boundaries,
                  matched_windows=matched_history_windows(weeks, args.width),
                  initial_career=trace[0]["logical"]["career"],
                  final_career=weeks[-1]["logical"]["career"],
                  changed_player_weeks=sum(row["developed"] for row in weeks),
                  career_proof=fingerprint([row["logical"]["career"] for row in weeks]),
                  inspect_proof=fingerprint([row["inspection_sha256"] for row in weeks] + [restart["inspection_sha256"]]),
                  logical_proof=fingerprint([proof(row, False) for row in weeks]),
                  saved_proof=fingerprint([row["saved"] for row in weeks]),
                  history=weeks[-1]["logical"]["history"],
                  runtime_phases=phases, replay=replay["wall"], pool=pool, replay_pool=replay["pool"],
                  first=trace[0]["logical"]["week"], **counts, **resource_totals(processes, trace),
                  **week_totals(weeks))
    (args.out / f"{trial}.json").write_text(json.dumps(result, indent=2) + "\n")
    print("TRIAL", json.dumps({k: v for k, v in result.items() if k != "rankings"}), flush=True)
    return weeks


def verified_copy(source, destination, input_hash):
    shutil.copyfile(source, destination)
    if sha(destination) != input_hash:
        raise RuntimeError("Input byte mismatch")


def run_trial(args, source, arm, trial):
    database = args.work / f"{trial}.sqlite"
    verified_copy(source, database, args.input_hash)
    trace, processes = [], []
    for offset in [*range(0, args.weeks, args.block), args.weeks]:
        count = min(args.block, args.weeks - offset)
        rows, process = launch(args, database, Segment(arm, f"{trial}-{offset}", offset, count))
        validate_segment(rows, trace, count)
        trace.extend(rows)
        processes.append(process)
    weeks = summarize(args, trial, trace, processes)
    if args.profile_next and arm == "C":
        shutil.copyfile(database, args.work / "next.sqlite")
    database.unlink()
    return weeks


def saved_ids(row):
    return [item[0] for item in row["saved"]]


def proof(row, roots):
    return dict(logical=row["logical"], inspected=row["inspected"], developed=row["developed"],
                commands=row["commands"],
                matches=row["matches"], saved=row["saved"] if roots else saved_ids(row))


def compare(reference, candidate, *, roots):
    for left, right in zip(reference, candidate, strict=True):
        expected, observed = proof(left, roots), proof(right, roots)
        for field in expected:
            if expected[field] != observed[field]:
                raise RuntimeError(f"Mismatch in week {left['n']}: {field}")


def profile_next(args):
    """Verify one additional week from the candidate's actual, fully replayed head."""
    source = args.work / "next.sqlite"
    if not source.exists() or Path(str(source) + "-wal").exists():
        raise RuntimeError("Profiling requires a checkpointed C arm")
    input_hash = sha(source)
    measured = {}
    for arm, mode in (("B", "segment"), ("C", "profile")):
        database = args.work / f"profile-{arm}.sqlite"
        verified_copy(source, database, input_hash)
        rows, _ = launch(args, database, Segment(arm, f"profile-{arm}", args.weeks, 1, mode))
        measured[arm], = records(rows, "week")
        check_pool(measured[arm]["pool"], MODES[arm][1])
    compare([measured["B"]], [measured["C"]], roots=True)
    profile, = records(rows, "profile")
    print("PROFILE", input_hash, len(measured["C"]["matches"]), json.dumps(profile), flush=True)


def parse_settings():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trees", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidate")
    parser.add_argument("--profile-next", action="store_true")
    parser.add_argument("--order", default="BA")
    for option in ("population", "width", "editions", "size", "weeks", "block"):
        parser.add_argument("--" + option, type=int, required=True)
    args = parser.parse_args()
    args.work, args.out, args.trees = args.work.resolve(), args.out.resolve(), args.trees.resolve()
    if not args.order.startswith("B") or set(args.order).difference(MODES):
        raise ValueError("Start with the integrated baseline and known modes")
    args.work.mkdir(exist_ok=False, parents=True)
    args.out.mkdir(exist_ok=False, parents=True)
    return args


def verified_pins(args):
    pins = {"original": ORIGINAL, "integrated": INTEGRATED, "schedule": SCHEDULE}
    pins["sequential"] = "e8fb488147ea606d6083334c53c3f381c972e970"
    if args.candidate:
        pins["candidate"] = args.candidate
    for name, pin in pins.items():
        if commit(args.trees / name) != pin:
            raise RuntimeError(f"Expected immutable commit {pin} in {name}")
    return pins


def metadata_for(args, pins, source):
    return dict(args=vars(args), pins=pins, modes=MODES, sha256=args.input_hash, bytes=source.stat().st_size,
                    harness=sha(Path(__file__)), segment=sha(SEGMENT),
                    python=platform.python_version(), platform=platform.platform(), sqlite=sqlite3.sqlite_version,
                    cpus=sorted(os.sched_getaffinity(0)), cpu_model=next(line for line in
                    Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")),
                    deps={k: version(k) for k in ("sqlalchemy", "pydantic", "pydantic-core", "fastapi", "pytest")})


def prepare(args):
    pins = verified_pins(args)
    source = args.work / "source.sqlite"
    launch(args, source, Segment("B", "prepare", mode="prepare"))
    if Path(str(source) + "-wal").exists():
        raise RuntimeError("Uncheckpointed input")
    args.input_hash = sha(source)
    metadata = metadata_for(args, pins, source)
    (args.out / "settings.json").write_text(json.dumps(metadata, indent=2, default=str) + "\n")
    print("INPUT", json.dumps(metadata, default=str), flush=True)
    return source


def main():
    args = parse_settings()
    source = prepare(args)
    reference = run_trial(args, source, "B", "1B")
    for index, arm in enumerate(args.order[1:], start=2):
        trial = f"{index}{arm}"
        rows = run_trial(args, source, arm, trial)
        compare(reference, rows, roots=arm != "A")
        baseline = json.loads((args.out / "1B.json").read_text())
        observed = json.loads((args.out / (trial + ".json")).read_text())
        for field in ("initial_career", "final_career", "career_proof", "logical_proof", "boundaries", "matches"):
            if baseline[field] != observed[field]:
                raise RuntimeError(f"Different {field} in {trial}")
        if arm != "A" and baseline["inspect_proof"] != observed["inspect_proof"]:
            raise RuntimeError(f"Admin view digest changed in {trial}")
        print("PROOF", trial, "logical agreement with B, roots compared:", arm != "A", flush=True)
    if args.profile_next:
        profile_next(args)
    if sha(source) != args.input_hash:
        raise RuntimeError("Source changed during measurement")
    print("VERIFIED", args.order, args.input_hash)


if __name__ == "__main__":
    main()
