"""Same-machine FAX comparison of exact Gen II trees, one leg after another.

    python tools/measure_gen2_integration.py --legs A,B,C --baseline ../baseline --output out
    python tools/measure_gen2_integration.py --legs E1,E2 --output out

The workload is the existing ``bench_fax_v03_full_season`` of each measured
tree; host calibration comes from ``gen2_benchmark_runner``. A is the baseline
tree, B this tree with every switch off, C this tree with ``COMBINATION``. All
three use the same seed, setup and ``checkpoint.v1`` weekly development, so
their Run identity, every command result, every Saved root and the final state
must be equal, otherwise the comparison fails. N is this tree with ``PROFILE``,
the complete simulation profile with helper processes, under the same rule. A
leg can run again in the same job as ``A-2`` (``--legs A,N,N-2,A-2``). E1/E2 compare the v1 and v2 Entry
results of this tree with one pinned Run identity (measurement only: an
ordinary process rejects such a career). ``L1``/``L2`` are longer careers with the
default weekly development and the v1/v2 Entry result. ``L3`` is ``L2`` with
Finals validated ahead by one child process; both must be equal.

Every leg plays in its own process. Reopen with audit, and Restore on a copy,
follow in separate new processes, so no phase inherits memory of another. The
process tree is sampled twice a second and stopped at the limit; this is a
sample, not an OS limit. ``--replay`` adds a full Replay without an audit
anchor in a new process with every switch off and the Python writer and random
number reference. Only aggregates are written, never career contents. Linux only.
"""

import argparse
import gc
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED, PLAYERS = 2030001, 1040
LIMIT_MIB = 8192
V2 = "entry_portfolio_result.v2"
ALL_SWITCHES = tuple("SQUASH_GEN2_" + name for name in (
    "COMPLETED_RESULT_REUSE", "CPP_WEEK_COMPOSITION", "ENTRY_EVIDENCE_REUSE",
    "PREPARED_APPLICATION_REUSE", "SHARED_FIELD_SETS", "TERMINAL_DIGEST_REUSE",
    "WEEK_TEXT_REUSE", "COMPACT_HISTORY", "NATIVE_MATCH_RNG", "STEP_GC_PAUSE",
    "ARCHIVE_FACTS", "FINALS_DIRECT_EVENTS", "ARCHIVE_READERS",
    "INSPECTION_FINE_PARTS", "REPLAY_READ_REUSE", "FINALS_AHEAD", "HISTORY_ON_DEMAND",
    "DENSE_ARCHIVE", "MATCH_WORKERS", "THREADED_DEFLATE", "CONTENT_GUARD",
    "DRAW_PLAN_REUSE", "SAVED_READER", "SEALED_MATCHES", "VERIFIED_HEADS",
))
# Left out: switches that postpone a validation (FINALS_DIRECT_EVENTS), add
# reader processes (ARCHIVE_READERS, INSPECTION_FINE_PARTS) or make a Replay
# less independent (REPLAY_READ_REUSE).
COMBINATION = ALL_SWITCHES[:11]
# The proposed common profile. Also left out: DENSE_ARCHIVE and SEALED_MATCHES.
PROFILE = (*COMBINATION, *("SQUASH_GEN2_" + name for name in (
    "FINALS_AHEAD", "MATCH_WORKERS", "THREADED_DEFLATE", "CONTENT_GUARD", "DRAW_PLAN_REUSE",
    "SAVED_READER", "HISTORY_ON_DEMAND", "VERIFIED_HEADS", "ARCHIVE_READERS")))
VALUES = {"SQUASH_GEN2_ARCHIVE_READERS": "load", "SQUASH_GEN2_VERIFIED_HEADS": "process"}  # never "stored", that would change the trust model
# leg: (tree, switches, weekly development, Entry result, pinned identity)
LEGS = {
    "A": ("baseline", (), "v1", None, False),
    "B": ("candidate", (), "v1", None, False),
    "C": ("candidate", COMBINATION, "v1", None, False),
    "N": ("candidate", PROFILE, "v1", None, False),
    # The same switches on the older engine. A name or value it does not know has no effect there.
    "O": ("baseline", PROFILE, "v1", None, False),
    "E1": ("candidate", COMBINATION, "v2", None, True),
    "E2": ("candidate", COMBINATION, "v2", V2, True),
    "L1": ("candidate", COMBINATION, "v2", None, False),
    "L2": ("candidate", COMBINATION, "v2", V2, False),
    "L3": ("candidate", (*COMBINATION, "SQUASH_GEN2_FINALS_AHEAD"), "v2", V2, False),
    # A dictionary is the complete environment, as an operator would start the
    # application: U without any setting, P with the profile, V with the same
    # profile verified, W with the profile but without the compiled writer. The writer is named because the benchmark
    # would otherwise turn it on.
    "U": ("candidate", {"SQUASH_GEN2_CPP_CANONICAL": "off"}, "v1", None, False),
    "P": ("candidate", {"SQUASH_GEN2_PROFILE": "fast"}, "v1", None, False),
    "W": ("candidate", {"SQUASH_GEN2_PROFILE": "fast", "SQUASH_GEN2_CPP_CANONICAL": "off"}, "v1", None, False),
    "V": ("candidate", {"SQUASH_GEN2_PROFILE": "fast-verify"}, "v1", None, False),
}


def _write(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=1), encoding="utf-8")


def _own_peak_mib():
    status = Path("/proc/self/status")
    if not status.exists():  # only the parent needs Linux; a child can play anywhere
        from tools.gen2_benchmark_memory import peak_rss_kib
        return peak_rss_kib() >> 10
    return next(int(line.split()[1]) >> 10 for line in status.read_text().splitlines() if line.startswith("VmHWM:"))


def _sport(value):
    """A command result without repeated Entry rows; hashes of complete decisions are masked."""
    copy = json.loads(json.dumps(value))
    if isinstance(copy.get("entry"), dict):
        copy["entry"].pop("portfolio_result", None)
    return re.sub("[0-9a-f]{64}", "#", json.dumps(copy, sort_keys=True))


def _pin_identity():
    """Give a v2 Entry career the Run identity of its v1 twin, because some sporting seeds include it."""
    from beta_engine.experiment_gen2 import native_creation

    identities = native_creation._identities
    native_creation._identities = lambda name, clock, setup, *rest: identities(
        name, clock, setup.model_copy(update={"entry_result_format": None}), *rest)


# ---------------------------------------------------------------- children, run inside one measured tree
def play(out, db, target, seasons, weekly_rng, entry_format, pinned, seed):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2 import native_creation

    create, step = native_creation.create, bench._exec_and_save
    commands, sport, phases = [], [], {}

    def pinned_create(*args, **kwargs):
        if weekly_rng == "v1":
            kwargs["weekly_rng"] = None
        return create(*args, **kwargs)

    def measured(rt, action, command_id, **kwargs):
        ordinal = rt.cp.week.ordinal
        timers = kwargs["timers"]
        before = {key: timers.get(key, 0.0) for key in ("preview_s", "execute_s", "save_s")}
        wall, cpu = time.perf_counter(), time.process_time()
        result = step(rt, action, command_id, **kwargs)
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        stage = (result.get("entry") or {}).get("stage") if action == "resolve-live-entry" else None
        row = phases.setdefault(f"S{ordinal // 61}/{action}" + (f"/{stage}" if stage else ""), {"n": 0})
        row["n"] += 1
        for key, spent in (("wall_s", wall), ("cpu_s", cpu),
                           *((key, timers.get(key, 0.0) - start) for key, start in before.items())):
            row[key] = row.get(key, 0.0) + spent
        commands.append((ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result)))
        sport.append((ordinal, action, command_id, canonical_hash({"result": _sport(result)})))
        if len(commands) % 50 == 0:
            print("PROGRESS ordinal", ordinal, "commands", len(commands), flush=True)
        return result

    native_creation.create, bench._exec_and_save = pinned_create, measured
    if pinned:
        _pin_identity()
    options = {"entry_result_format": entry_format} if entry_format else {}
    report = bench.run_benchmark(players=PLAYERS, seed=seed, planned_seasons=seasons, target_ordinal=target,
                                 db_path=Path(db), verbose=False, verify_reopen_restore=False, **options)
    if (os.environ["SQUASH_GEN2_CPP_CANONICAL"] != "off"
            and (not report["serialization"].get("calls") or report["serialization"].get("fallback", 0))):
        raise RuntimeError("The compiled writer was not used for every value")
    admissions = report.get("finals_reservations") or [report.get("finals") or {}]
    sources = [row["source_saved_head"] for row in admissions if row.get("source_saved_head")]
    _write(out, {
        "run_id": json.loads(Path(db).with_suffix(".meta.json").read_text())["run_id"],
        "identity": canonical_hash({"commands": commands, "head": report["integrity"]["final_head_root"],
                                    "state": report["saved_state_digest"], "counts": report["sporting_counts"]}),
        "sport": canonical_hash({"commands": sport, "counts": report["sporting_counts"]}),
        "commands": len(commands), "sporting_counts": report["sporting_counts"], "totals": report["totals"],
        "action_phases": phases, "phase_timers": report["phase_timers"], "sqlite": report["sqlite"],
        "seasons": report.get("session_by_season", []), "head": report["integrity"]["final_head_id"],
        "restore_target": sources[-1] if sources else next(c[3] for c in commands if c[1] == "transition"),
        "main_peak_mib": _own_peak_mib(), "cpu_s": time.process_time(),
    })


def _open(db, pinned):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    if pinned:
        _pin_identity()
    from beta_engine.experiment_gen2.l5store import L5Store

    owner = json.loads(Path(db).with_suffix(".meta.json").read_text())
    return L5Store(Path(db), run_id=owner["run_id"]), owner["run_id"], owner["branch_id"]


def reopen(out, db, pinned):
    store, run_id, branch_id = _open(db, pinned)
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(store):
        start, cpu = time.perf_counter(), time.process_time()
        with closing(L5Runtime.open(store, run_id, branch_id)) as rt:
            opened, opened_cpu = time.perf_counter() - start, time.process_time() - cpu
            start = time.perf_counter()
            audit_checkpoint(store, run_id, rt.head_id, rt.head_root)
            _write(out, {"cold_reopen_s": opened, "cold_reopen_cpu_s": opened_cpu,
                         "audit_checkpoint_s": time.perf_counter() - start, "main_peak_mib": _own_peak_mib(),
                         "head": [rt.head_id, rt.head_root]})


def restore(out, db, pinned, target):
    """Restore the last pre-Finals revision on a copy, then reopen it in the same process."""
    store, run_id, branch_id = _open(db, pinned)
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(store), closing(L5Runtime.open(store, run_id, branch_id)) as rt:
        root = dict(rt.ancestors())[target]
        wanted = store.read_header(run_id, target, root)["components"]
        start, cpu = time.perf_counter(), time.process_time()
        rt.restore(target, "rev-measured-restore", previous_viewer_branch_id=branch_id,
                   restored_viewer_branch_id=branch_id)
        spent, spent_cpu = time.perf_counter() - start, time.process_time() - cpu
        if rt.header["components"] != wanted:
            raise RuntimeError("Restored components differ from their target")
        row = {"restore_s": spent, "restore_cpu_s": spent_cpu, "restored_root": rt.head_root}
    del rt
    gc.collect()
    with closing(_open(db, False)[0]) as store:
        start = time.perf_counter()
        with closing(L5Runtime.open(store, run_id, branch_id)):
            _write(out, {**row, "reopen_after_restore_s": time.perf_counter() - start,
                         "main_peak_mib": _own_peak_mib()})


# ---------------------------------------------------------------- parent
def _processes():
    page, rows = os.sysconf("SC_PAGE_SIZE"), {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            except (OSError, IndexError):
                continue
            rows[int(entry.name)] = (int(fields[1]), int(fields[21]) * page)
    return rows


def tree(root):
    """Resident MiB, pages shared by its processes counted repeatedly, and the number of processes."""
    rows, members = _processes(), {root}
    while grown := {pid for pid, (parent, _) in rows.items() if parent in members} - members:
        members |= grown
    alive = members & rows.keys()
    return sum(rows[pid][1] for pid in alive) >> 20, len(alive)


def tree_rss_mib(root):
    return tree(root)[0]


def _children_cpu_s():
    """CPU time of all ended descendants whose parents have waited for them."""
    import resource

    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime


def _stop(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()


def _switch_environment(switches, writer):
    if isinstance(switches, dict):
        return switches
    env = {name: VALUES.get(name, "1") if name in switches else "0" for name in ALL_SWITCHES}
    env.update(SQUASH_GEN2_CPP_CANONICAL=writer, SQUASH_GEN2_SERIAL_RESULT_BYTES="1",
               SQUASH_GEN2_SLOT_WORKERS="1", SQUASH_GEN2_MAX_READERS="1")
    if "SQUASH_GEN2_FINALS_AHEAD" in switches:
        env["SQUASH_GEN2_MAX_READERS"] = "2"  # the parent and its one child
    if "SQUASH_GEN2_MATCH_WORKERS" in switches:
        del env["SQUASH_GEN2_MAX_READERS"]  # as many helpers as the engine chooses by itself
    return env


def run_child(checkout, switches, args, *, writer="on", limit=LIMIT_MIB, wal=None):
    """Run one phase of a measured tree and return its sampled peaks."""
    env = {name: value for name, value in os.environ.items() if not name.startswith("SQUASH_GEN2_")}
    env.update(PYTHONPATH=os.pathsep.join((str(checkout / "src"), str(checkout))), PYTHONHASHSEED="0",
               PYTHONUTF8="1", BETA_ENGINE_MATCH_WORKERS="0", **_switch_environment(switches, writer))
    start, peak, most, wal_peak, cpu = time.monotonic(), 0, 0, 0, _children_cpu_s()
    with subprocess.Popen([sys.executable, *map(str, args)], cwd=checkout, env=env, start_new_session=True) as proc:
        try:
            while proc.poll() is None:
                held, processes = tree(proc.pid)
                peak, most = max(peak, held), max(most, processes)
                if wal is not None and wal.exists():
                    wal_peak = max(wal_peak, wal.stat().st_size)
                if peak >= limit:
                    raise RuntimeError(f"Process tree reached {peak} MiB")
                time.sleep(0.5)
        finally:
            _stop(proc)
    if proc.returncode:
        raise RuntimeError(f"Phase {args[1]} failed with exit code {proc.returncode}")
    return {"wall_s": time.monotonic() - start, "tree_cpu_s": _children_cpu_s() - cpu,
            "tree_peak_mib": peak, "processes_peak": most, "wal_peak_bytes": wal_peak}


def _copy(source, target):
    subprocess.run(["cp", "--reflink=auto", source, target], check=True)
    subprocess.run(["cp", source.with_suffix(".meta.json"), target.with_suffix(".meta.json")], check=True)


def _kind(label):
    return label.partition("-")[0]


def measure_leg(label, trees, options, folder):
    kind, switches, weekly_rng, entry_format, pinned = LEGS[_kind(label)]
    checkout, me = trees[kind], Path(__file__).resolve()
    # The old engine peaked 220 MiB below the product limit. Only its reference leg may pass it.
    limit = LIMIT_MIB if kind == "candidate" else 10240
    db, partial = folder / f"{label}.sqlite", folder / "phase.json"
    row = {"leg": label, "sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip(),
           "switches": list(switches),
           "values": switches if isinstance(switches, dict) else {name: VALUES.get(name, "1") for name in switches},
           "seed": options.seed, "weekly_rng": weekly_rng, "entry_result": entry_format or "v1"}

    def phase(name, *args, active=switches, wal=None):
        print("START", label, name, flush=True)
        sampled = run_child(checkout, active, (me, "child", args[0], partial, *args[1:]), limit=limit, wal=wal)
        row[name] = {**json.loads(partial.read_text()), **{f"process_{k}": v for k, v in sampled.items()}}
        partial.unlink()
        _write(options.output / f"{label}.json", row)

    phase("play", "play", db, options.target, options.seasons, weekly_rng, entry_format or "", int(pinned), options.seed,
          wal=db.with_name(db.name + "-wal"))
    phase("reopen", "reopen", db, int(pinned))
    variants = {"restore": switches}
    if _kind(label) == "C":
        variants["restore_direct_events"] = (*switches, "SQUASH_GEN2_FINALS_DIRECT_EVENTS")
        phase("reopen_direct_events", "reopen", db, 0, active=variants["restore_direct_events"])
    for name, active in variants.items():
        copy = folder / "restore.sqlite"
        _copy(db, copy)
        phase(name, "restore", copy, int(pinned), row["play"]["restore_target"], active=active)
        for path in folder.glob("restore.*"):
            path.unlink()
    if label in options.replay:
        print("START", label, "full Replay, reference implementations", flush=True)
        log = folder / "replay.jsonl"
        env = {name: "0" for name in ALL_SWITCHES}
        env.update(SQUASH_GEN2_CPP_CANONICAL=options.replay_writer, SQUASH_GEN2_SERIAL_RESULT_BYTES="1",
                   PYTHONHASHSEED="0", BETA_ENGINE_MATCH_WORKERS="0")
        with log.open("w") as out:
            done = subprocess.run([sys.executable, trees["candidate"] / "tools/measure_gen2_replay_memory.py", db],
                                  env={**os.environ, **env}, stdout=out, check=False).returncode
        lines = [json.loads(line) for line in log.read_text().splitlines()]
        row["replay"] = {"exit": done, "writer": options.replay_writer, "result": lines[-2:],
                         "revisions": sum("revision" in line for line in lines)}
        _write(options.output / f"{label}.json", row)
        if done:
            raise RuntimeError("Full Replay failed")
    return row


def compare(first, second, *, key="identity"):
    if first["play"][key] != second["play"][key]:
        raise RuntimeError(f"{first['leg']} and {second['leg']} differ in {key}")
    if key == "identity" and first["restore"]["restored_root"] != second["restore"]["restored_root"]:
        raise RuntimeError("Restored roots differ")


def main():
    if sys.argv[1:2] == ["child"]:
        name, out, *args = sys.argv[2:]
        if name == "play":
            db, target, seasons, weekly_rng, entry_format, pinned, seed = args
            play(out, db, int(target), int(seasons), weekly_rng, entry_format or None, pinned == "1", int(seed))
        else:
            db, pinned, *rest = args
            {"reopen": reopen, "restore": restore}[name](out, db, pinned == "1", *rest)
        return
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--legs", required=True, help="Comma-separated, measured in this order: " + ", ".join(LEGS) + "; X-2 repeats X")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--target", type=int, default=122, help="Weeks to play; 122 is S0 and the complete S1.")
    parser.add_argument("--seasons", type=int, default=2, help="Planned sporting seasons of the career.")
    parser.add_argument("--seed", type=int, default=SEED, help="Seed of the career.")
    parser.add_argument("--replay", default="", help="Comma-separated legs to replay completely.")
    parser.add_argument("--replay-writer", choices=("off", "on"), default="off")
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output = options.output.resolve()
    options.output.mkdir()
    options.replay = tuple(filter(None, options.replay.split(",")))
    trees = {"candidate": ROOT, "baseline": options.baseline and options.baseline.resolve()}
    sys.path.insert(0, str(ROOT))
    from tools.gen2_benchmark_runner import assess_runner, safe_probe

    rows = []
    with tempfile.TemporaryDirectory(prefix="gen2-integration-", dir=os.environ.get("RUNNER_TEMP")) as folder:
        for label in options.legs.split(","):
            before = safe_probe()
            row = measure_leg(label, trees, options, Path(folder))
            row.update(runner_before=before, runner_after=safe_probe())
            _write(options.output / f"{label}.json", row)
            for old in rows:
                compare(old, row, key="sport" if {old["leg"], label} == {"E1", "E2"} else "identity")
            rows.append(row)
            for path in Path(folder).glob(f"{label}.*"):
                path.unlink()
    _write(options.output / "assessment.json", {"legs": [row["leg"] for row in rows], "equal": len(rows) > 1,
                                                "runner": assess_runner(rows)})


if __name__ == "__main__":
    main()
