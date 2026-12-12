"""EXPERIMENT — DO NOT MERGE. Serial fresh processes over four immutable #2136 Saves."""

import argparse
import cProfile
import gc
import hashlib
import io
import json
import os
import platform
import pstats
import resource
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
REFERENCE = ROOT / "docs/diagnostics/experiment_gen2_fax_w21"
BASE = "472c7ce3244f0bc6a4777926fb93e88b60c7a0c9"
# Saved phase and expected number of live matches, followed by the next real command and Save.
CUTS = {
    "start": ("w20", 0, ("next-match", "s0w20-first-match", "first")),
    "before-last": ("slot-7", 84, ("next-slot", "s0w20-slot-8", "slot-8")),
    "before-publish": ("confirm-027", 86, ("transition", "s0w21", "publish")),
    "w21": ("publish", 0, None),
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def mark():
    return time.perf_counter(), time.process_time(), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def elapsed(before, after):
    return {
        "wall": round(after[0] - before[0], 6),
        "cpu": round(after[1] - before[1], 6),
        "peak_kib": after[2],
    }


def identity(rt):
    return {
        "root": rt.head_root,
        "revision": rt.head_id,
        "cp": rt.cp_fp,
        "tour": rt.tour_fingerprint,
        "week": rt.cp.week.week,
    }


def expected(proof, phase):
    return {k: v for k, v in proof[phase]["end"].items() if k != "matches"}


def profile_summary(profile):
    rows = []
    watched = {
        "open",
        "_decode",
        "_decode_cp",
        "_decode_tour",
        "_validate_tour",
        "cp_fingerprint",
        "_event_text",
        "_freeze_heap",
        "_inflate",
        "validate_event",
        "validate_sources",
        "canonical_evidence",
        "canonical_matches",
        "snapshot_fingerprint",
        "_check_canonical_evidence",
        "plan",
        "freeze_knockout_feeder_plan",
        "validate_evidence",
        "validate_frozen_draw",
        "validate_source_draw",
        "verify",
        "loads",
        "read_event",
    }
    for (name, line, fn), stat in pstats.Stats(profile).stats.items():
        if fn not in watched:
            continue
        rows.append(
            {
                "module": Path(name).name,
                "line": line,
                "function": fn,
                "calls": stat[1],
                "own_s": round(stat[2], 6),
                "inclusive_s": round(stat[3], 6),
                "callers": [
                    [Path(key[0]).name, key[2], val[1], round(val[3], 6)]
                    for key, val in stat[4].items()
                    if fn == "plan" or key[2] == "_decode_cp"
                ],
            }
        )
    return sorted(rows, key=lambda a: -a["inclusive_s"])


def measure(path, cut, profile=False):
    # Same imports and start/stop points as #2136. No warm Runtime or pre-opened DB.
    from experiment_gen2_fax_w21 import _Driver

    assert sys.version_info[:3] == (3, 11, 16)
    phase, count, operation = CUTS[cut]
    proof = json.loads((REFERENCE / "reports.json").read_text())["reports"]
    args = SimpleNamespace(store=path)
    output = io.StringIO()
    observations = []
    tick = 0.0

    def observe(which, info):
        nonlocal tick
        if which == "start":
            tick = time.perf_counter()
        else:
            observations.append((info["generation"], time.perf_counter() - tick, info["collected"]))

    if profile:
        profiler = cProfile.Profile()
        gc.callbacks.append(observe)
        profiler.enable()
    policy = gc.isenabled(), gc.get_threshold()
    start = mark()
    driver = _Driver(args, output)
    opened = mark()
    if profile:
        profiler.disable()
        gc.callbacks.remove(observe)
    rt = driver.rt
    try:
        assert policy == (gc.isenabled(), gc.get_threshold())
        assert Path(sys.modules[type(rt).__module__].__file__).resolve().is_relative_to(Path.cwd() / "src")
        assert driver.pool is None and not rt.pending and len(rt.health.players) == 1040
        assert identity(rt) == expected(proof, phase)
        assert sum(len(getattr(e, "accepted", ())) for e in rt.cp.events) == count
        opening = json.loads(output.getvalue().splitlines()[0])
        row = {
            "pid": os.getpid(),
            "source": identity(rt),
            "accepted": count,
            "open": elapsed(start, opened),
            "runtime_wall": opening["wall"],
            "native_slots": getattr(rt, "fax_compared", 0),
            "counters": opening["counters"],
            "action": None,
            "save": None,
        }
        if os.getenv("G2_FAX_NATIVE") == "1":
            assert rt.fax_compared == {"before-last": 7, "before-publish": 8}.get(cut, 0)
        if profile:
            row["functions"] = profile_summary(profiler)
            row["gc"] = [
                {
                    "gen": i,
                    "calls": len(batch),
                    "wall": round(sum(v[1] for v in batch), 6),
                    "collected": sum(v[2] for v in batch),
                }
                for i in range(3)
                for batch in [[v for v in observations if v[0] == i]]
            ]
        elif operation:
            action, command_id, next_phase = operation
            successor = expected(proof, next_phase)
            before = mark()
            driver.step(action, command_id)
            executed = mark()
            rt.save(successor["revision"])
            saved = mark()
            row.update(
                action=action,
                execute=elapsed(before, executed),
                save=elapsed(executed, saved),
                successor=identity(rt),
                through_save=elapsed(start, saved),
            )
            assert row["successor"] == successor and not rt.pending
        return row
    finally:
        rt.close()
        driver.store.close()


def revision(folder):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=folder, text=True).strip()


def launch(folder, cut, arm, n, tmp, profile, flags=None):
    checkout = folder.resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith("G2_")}
    env.update(
        PYTHONPATH=os.pathsep.join(str(checkout / d) for d in ("src", "scripts", ".")),
        PYTHONHASHSEED="0",
        G2_L5="1",
        G2_INCR="1",
        G2_SHARE="1",
        G2_K27="1",
        G2_FAX_V4="1",
        G2_FAX_W21="1",
        G2_FAX_OPEN=str(int(arm == "B")),
        BETA_ENGINE_MATCH_WORKERS="0",
        BETA_ENGINE_NEW_RUN_SAVED_STORAGE="saved_v2",
    )
    env.update(flags or {})
    # -c keeps imports on the nominated checkout, including for the unchanged base.
    snippet = "import runpy,sys; runpy.run_path(sys.argv.pop(1),run_name='__main__')"
    command = [sys.executable, "-c", snippet, str(HERE), "child", cut, str(tmp)]
    if profile:
        command.append("--profile")
    wall = time.perf_counter()
    with (
        tempfile.TemporaryFile() as log,
        subprocess.Popen(command, cwd=checkout, env=env, stdout=log, stderr=subprocess.STDOUT) as proc,
    ):
        _, status, usage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        total = time.perf_counter() - wall
        log.seek(0)
        text = log.read().decode()
    data = {
        "cut": cut,
        "arm": arm,
        "flags": flags,
        "order": n,
        "exit": proc.returncode,
        "profile": profile,
        "process": {
            "wall": round(total, 6),
            "cpu": round(usage.ru_utime + usage.ru_stime, 6),
            "peak_kib": usage.ru_maxrss,
        },
    }
    if proc.returncode:
        data["error"] = text[-2500:]
    else:
        data.update(json.loads(text.strip().splitlines()[-1]))
        data["output_sha256"] = sha(tmp)
    return data


# W20 ablations are isolated processes. Shared runs have a second live thread.
MODES = {
    "off": {"G2_FAX_OPEN": "0"},
    "decode": {"G2_FAX_OPEN": "1", "G2_FAX_OPEN_PART": "decode"},
    "gc": {"G2_FAX_OPEN": "1", "G2_FAX_OPEN_PART": "gc"},
    "both": {"G2_FAX_OPEN": "1"},
    "standalone": {"G2_FAX_OPEN": "1", "G2_FAX_PLANS": "1"},
    "shared": {"G2_FAX_OPEN": "1", "G2_FAX_SHARED": "1"},
    "native": {"G2_FAX_OPEN": "1", "G2_FAX_SHARED": "1", "G2_FAX_NATIVE": "1"},
    "solo": {"G2_FAX_OPEN": "1", "G2_FAX_PLANS": "1", "G2_FAX_NATIVE": "1"},
    "thread": {"G2_FAX_OPEN": "1"},
    "legacy": {"G2_FAX_OPEN": "0"},
}


def series(args):
    fixtures = json.loads((args.saves / "fixtures.json").read_text())
    roots = {"A": args.control.resolve(), "B": ROOT}
    hashes = {k: revision(v) for k, v in roots.items()}
    if not args.pair:
        assert hashes["A"] == BASE
    elif args.pair[0] in ("thread", "legacy"):
        assert hashes["A"] == "2035ec678adc26ca5401f1f84fce1ec18f691803"
    flags = dict(zip("AB", args.pair or ()))
    threaded = bool({"thread", "shared", "native"}.intersection(flags.values()))
    for checkout in roots.values():
        subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "src", "scripts"], cwd=checkout, check=True)
    order = "AB" if args.profile else "ABBA"
    with args.output.open("x", buffering=1) as stream:
        for cut in args.cuts or CUTS:
            source = args.saves / (cut + ".sqlite")
            digest = sha(source)
            assert digest == fixtures[cut]["sha256"]
            outputs = set()
            for n, arm in enumerate(order, 1):
                assert revision(roots[arm]) == hashes[arm]
                with tempfile.TemporaryDirectory() as work:
                    tmp = Path(work) / "snapshot.sqlite"
                    shutil.copyfile(source, tmp)
                    assert sha(tmp) == digest
                    selected = dict(MODES[flags[arm]]) if flags else {}
                    if threaded:
                        selected["G2_BENCH_THREAD"] = "1"
                        # Keep the older runtime from freezing the other thread's heap.
                        selected["G2_GC_FREEZE"] = "0"
                    row = launch(roots[arm], cut, arm, n, tmp, args.profile, selected)
                    row["mode"] = flags.get(arm)
                    row.update(
                        sha=hashes[arm],
                        input_sha256=digest,
                        python=platform.python_version(),
                        sqlite=sqlite3.sqlite_version,
                        script=sha(HERE),
                    )
                    print(json.dumps(row, sort_keys=True), file=stream)
                    print(cut, n, arm, row.get("open"), row.get("save"), row.get("error", ""), flush=True)
                    assert row["exit"] == 0 and sha(source) == digest
                    outputs.add(row["output_sha256"])
                    if args.profile or cut == "w21":
                        assert row["output_sha256"] == digest
                    assert len(outputs) == 1, "SQLite bytes diverged after the same Save"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    child = modes.add_parser("child")
    child.add_argument("cut", choices=CUTS)
    child.add_argument("store", type=Path)
    batch = modes.add_parser("series")
    for name in ("control", "saves", "output"):
        batch.add_argument(name, type=Path)
    batch.add_argument("--pair", nargs=2, choices=MODES)
    batch.add_argument("--cuts", nargs="+", choices=CUTS)
    for sub in (child, batch):
        sub.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    if args.mode == "child":
        import threading

        done = threading.Event()
        peer = threading.Thread(target=done.wait)
        if os.getenv("G2_BENCH_THREAD") == "1":
            peer.start()
        try:
            print(json.dumps(measure(args.store, args.cut, args.profile), sort_keys=True))
        finally:
            done.set()
            if peer.ident is not None:
                peer.join()
    else:
        series(args)


if __name__ == "__main__":
    main()
