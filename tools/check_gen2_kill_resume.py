"""Kill a FAX career process again and again, resume it, and compare it with an undisturbed one.

The process gets SIGKILL, half of the times as soon as its WAL file changes, so
it dies around a Save. After every kill a copy of the files must pass SQLite's
integrity check. The same database is then resumed and has to end with exactly
the head, root and state of a career that was never interrupted.

    PYTHONPATH=src:. python tools/check_gen2_kill_resume.py --target 64 --kills 8
"""
import argparse
import json
import os
import random
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

PLAYERS, SEED = 1040, 2030001


def _save_recovered_draft(db):
    """A kill between Execute and Save leaves a durable unsaved step. Save it, as its author would have."""
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    owner = json.loads(db.with_suffix(".meta.json").read_text(encoding="utf-8"))
    with closing(L5Store(db, run_id=owner["run_id"])) as store:
        with closing(L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as rt:
            if rt.pending:
                number = int(rt.head_id.split("-")[-1]) if rt.head_id.startswith("rev-") else 0
                rt.save(f"rev-{number + 1:06d}")
                print("RECOVERED", rt.head_id, flush=True)


def play(db, target, out):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    if Path(db).with_suffix(".meta.json").exists():
        _save_recovered_draft(Path(db))
    report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2, target_ordinal=target,
                                 db_path=Path(db), verbose=False, verify_reopen_restore=False)
    Path(out).write_text(json.dumps({
        "head": report["integrity"]["final_head_id"], "root": report["integrity"]["final_head_root"],
        "state": report["saved_state_digest"], "counts": {
            key: n for key, n in report["sporting_counts"].items() if "session" not in key}}), encoding="utf-8")


def _start(db, target, out, log):
    return subprocess.Popen([sys.executable, __file__, "--play", str(db), "--target", str(target),
                             "--out", str(out)], stdout=log, stderr=log, env=os.environ | {"PYTHONPATH": "src:."})


def _kill(child, wal, wait_s, on_save):
    """Return False when the career finished before its turn to die."""
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        if child.poll() is not None:
            return False
        time.sleep(0.05)
    before = wal.stat().st_mtime_ns if wal.exists() else 0
    while on_save and child.poll() is None and (wal.stat().st_mtime_ns if wal.exists() else 0) == before:
        time.sleep(0.0005)
    if child.poll() is not None:
        return False
    child.send_signal(signal.SIGKILL)
    child.wait()
    return True


def _check_files(db, folder):
    """Recover the WAL on a copy, so the resumed career still finds the files as the kill left them."""
    copy = Path(folder) / "copy"
    copy.mkdir()
    for path in db.parent.glob(db.name + "*"):
        shutil.copy2(path, copy / path.name)
    wal = copy / (db.name + "-wal")
    size = wal.stat().st_size if wal.exists() else 0
    with closing(sqlite3.connect(copy / db.name)) as connection:
        result = connection.execute("PRAGMA integrity_check").fetchall()
    shutil.rmtree(copy)
    if result != [("ok",)]:
        raise RuntimeError(f"SQLite integrity check failed after a kill: {result[:3]}")
    return size


def check(target, kills, seed):
    rng = random.Random(seed)
    with tempfile.TemporaryDirectory() as folder, open(Path(folder) / "log", "w+", encoding="utf-8") as log:
        root = Path(folder)
        (root / "whole").mkdir()
        (root / "killed").mkdir()
        whole = _start(root / "whole" / "career.sqlite", target, root / "whole.json", log)
        db, done = root / "killed" / "career.sqlite", []
        while True:
            child = _start(db, target, root / "killed.json", log)
            # A resume needs its metadata, which the first Save of a career precedes.
            while not db.with_suffix(".meta.json").exists() and child.poll() is None:
                time.sleep(0.05)
            on_save = len(done) % 2 == 0
            if len(done) == kills or not _kill(child, Path(f"{db}-wal"), rng.uniform(8, 25), on_save):
                break
            done.append({"on_save": on_save, "wal_bytes": _check_files(db, folder)})
            print("KILLED", done[-1], flush=True)
        if child.wait() or whole.wait():
            log.seek(0)
            raise RuntimeError(log.read()[-3000:])
        rows = [json.loads((root / f"{name}.json").read_text()) for name in ("whole", "killed")]
        if rows[0] != rows[1]:
            raise RuntimeError(f"The killed career differs: {rows}")
        if not done:
            raise RuntimeError("The career finished before the first kill")
        log.seek(0)
        print(json.dumps({"kills": len(done), "recovered_drafts": log.read().count("RECOVERED"), "around_save": sum(row["on_save"] for row in done), **rows[0]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=int, default=64)
    parser.add_argument("--kills", type=int, default=8)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--play")
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.play:
        play(args.play, args.target, args.out)
    else:
        check(args.target, args.kills, args.seed)
