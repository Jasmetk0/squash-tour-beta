"""EXPERIMENT — DO NOT MERGE. Serialized, fresh-process L5 vs K-27 trials.

Run from the frozen candidate tree. The same driver imports each checkout's
engine. All SQLite writes are to new copies. A week includes every Preview,
Execute, Save, slot inspection, blocker check and (for B) the first conversion.
Do not compare the instrumented attribution probe with these measurements.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

CONTROL = "02d8173b95afd7415e0ea51ad31add79e69d1a00"
SCRIPT = Path(__file__).resolve()
CANDIDATE = SCRIPT.parents[1]


def emit(op, **fields):
    print(json.dumps({"op": op, **fields}, separators=(",", ":")), flush=True)


def _workers(pool):
    """Live Linux worker CPU seconds. Cumulative within a process, without the parent."""
    total = 0
    for pid in (getattr(pool.pool, "_processes", None) or {}):
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        total += int(fields[11]) + int(fields[12])
    return total / os.sysconf("SC_CLK_TCK")


def _size(path):
    return sum(f.stat().st_size for f in (path, Path(str(path) + "-wal")) if f.exists())


def segment(args):
    from experiment_gen2_season import _Driver, _rss

    from beta_engine.experiment_gen2 import runtime_l5

    if Path(runtime_l5.__file__).resolve() != Path.cwd() / "src/beta_engine/experiment_gen2/runtime_l5.py":
        raise RuntimeError("Loaded the wrong checkout")

    class Driver(_Driver):
        def write(self, record):
            if record.get("op") == "open":
                emit("open", from_spawn=time.perf_counter() - args.started, cpu=time.process_time(),
                     head=self.rt.head_id, root=self.rt.head_root, cp=self.rt.cp_fp, tour=self.rt.tour_fingerprint,
                     window=[len(self.rt._saved_life), len(self.rt._saved_health)],
                     **{k: v for k, v in record.items() if k != "op"})
            elif record.get("op") == "stop":
                raise RuntimeError(record["reason"])

        def step(self, action, name, **kwargs):
            result = super().step(action, name, **kwargs)
            self.commands += 1
            if action == "next-slot":
                self.slot += result["execute"]
            if action in ("transition", "season-transition"):
                self.transition_wall = result["execute"]
                self.boundary = action
            self.history += self.rt.timers.get("life_history", 0)
            self.closing += self.rt.timers.get("close", 0)
            # K-21 covers every result/receipt, and K-24 covers every rally.
            self.proof.update(json.dumps([name, self.rt.cp_fp, self.rt.tour_fingerprint]).encode())
            return result

        def save(self, rec):
            self.counter += 1
            self.saves += 1
            started, cpu = time.perf_counter(), time.process_time()
            self.rt.save(f"g2-drive-{self.counter:06d}")
            self.save_wall += time.perf_counter() - started
            self.save_cpu += time.process_time() - cpu

        def measure_week(self, number):
            self.commands = self.saves = self.history = self.closing = 0
            self.slot = self.transition_wall = self.save_wall = self.save_cpu = 0
            self.proof = hashlib.sha256()
            rt, pool = self.rt, self.pool
            before = dict(pool.stats)
            worker_cpu = _workers(pool)
            started, cpu = time.perf_counter(), time.process_time()
            week = self.play_week()
            wall, cpu = time.perf_counter() - started, time.process_time() - cpu
            worker_cpu = _workers(pool) - worker_cpu
            if not week or pool.stats["restarts"] or pool.stats["parent_fallback"]:
                raise RuntimeError(f"Invalid week or worker recovery: {pool.stats}")
            if len(rt.health.players) != args.population:
                raise RuntimeError("Unexpected fixture population")
            seqs = {k: [w.count, runtime_l5.acc_fold(w.acc, w.digests)]
                    for k, w in rt.windows.items() if k in ("lifecycle.states", "health.states")}
            if os.environ["G2_K27"] == "1" and (len(rt._saved_life), len(rt._saved_health)) != (1, 1):
                raise RuntimeError("K-27 did not close the old states")
            emit("week", n=number, start=[week["season_index"], week["week"]],
                 end=[rt.cp.week.season_index, rt.cp.week.week], action=self.boundary,
                 wall=wall, cpu=cpu, worker_cpu=worker_cpu, save=self.save_wall, save_cpu=self.save_cpu,
                 transition=self.transition_wall, life_history=self.history, closing=self.closing, slots=self.slot,
                 pool_s=pool.stats["seconds"] - before["seconds"], matches=pool.stats["matches"] - before["matches"],
                 worker_hwm_sum_mib=pool.stats.get("worker_hwm_mb", 0),
                 transfer=pool.stats["transfer_bytes"] - before["transfer_bytes"],
                 commands=self.commands, saves=self.saves, pairs=seqs["health.states"][0],
                 window=[len(rt._saved_life), len(rt._saved_health)], events=rt.events_total(),
                 receipts=rt.receipts_total(), head=rt.head_id, root=rt.head_root,
                 cp=rt.cp_fp, tour=rt.tour_fingerprint, states=seqs, steps=self.proof.hexdigest(),
                 db_wal_bytes=_size(args.store), **_rss())

    driver = Driver(args, None)
    if not driver.pool or driver.rt.recovery is not None:
        raise RuntimeError("Benchmark requires a clean start and a worker pool")
    for number in range(args.offset + 1, args.offset + args.weeks + 1):
        driver.measure_week(number)
    driver.pool.close()
    driver.rt.close()
    if driver.store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
        raise RuntimeError("SQLite checkpoint busy")
    driver.store.close()
    emit("closed", head=driver.rt.head_id, root=driver.rt.head_root, store_bytes=args.store.stat().st_size,
         from_spawn=time.perf_counter() - args.started, cpu=time.process_time(), pool=driver.pool.stats, **_rss())


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _commit(directory):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=directory, text=True).strip()
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError(f"{directory} has changes")
    return git("rev-parse", "HEAD")


def _read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def compare_rows(control, candidate):
    """Locate the first non-physical difference, including restart identity."""
    keys = {"open": ("head", "cp", "tour"),
            "week": ("n", "head", "start", "end", "action", "commands", "saves", "matches", "transfer",
                     "events", "receipts", "cp", "tour", "states", "steps"),
            "closed": ("head",)}
    for index, (a, b) in enumerate(zip(control, candidate, strict=True)):
        for key in ("op", *keys[a["op"]]):
            if a[key] != b[key]:
                raise ValueError(f"First difference at row {index}, {key}: {a[key]} != {b[key]}")


def run(args):
    if min(args.weeks, args.block, args.population, args.editions, args.size) < 1:
        raise ValueError("All counts must be positive")
    a, b = args.control.resolve(), CANDIDATE
    pins = {"A": _commit(a), "B": _commit(b)}
    if pins["A"] != CONTROL:
        raise ValueError("Wrong baseline SHA")
    fixture = args.input.resolve()
    if Path(str(fixture) + "-wal").exists():
        raise ValueError("Input must be a checkpointed, closed SQLite database")
    digest = _sha(fixture)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    settings = {"PYTHONHASHSEED": "0", "G2_L5": "1", "G2_SHARE": "1", "G2_INCR": "1",
                "G2_PARALLEL": "4", "G2_PARALLEL_TRANSFER": "json"}
    deps = {name: importlib.metadata.version(name) for name in
            ("pydantic", "pydantic-core", "sqlalchemy", "fastapi", "pytest")}
    info = {"pins": pins, "sha256": digest, "input_bytes": fixture.stat().st_size, "settings": settings,
            "python": platform.python_version(), "platform": platform.platform(), "sqlite": sqlite3.sqlite_version,
            "deps": deps, "population": args.population, "editions": args.editions, "size": args.size,
            "block": args.block, "weeks": args.weeks, "order": args.order, "driver_sha256": _sha(SCRIPT)}
    (out / "run.json").write_text(json.dumps(info, indent=2) + "\n")
    emit("setup", **info)
    for i, arm in enumerate(args.order, 1):
        tree = a if arm == "A" else b
        trial = f"{i}{arm}"
        store = out / (trial + ".sqlite")
        start = time.perf_counter()
        shutil.copyfile(fixture, store)
        copy_s = time.perf_counter() - start
        if _sha(store) != digest:
            raise RuntimeError("Input copy mismatch")
        emit("copy", trial=trial, seconds=copy_s, sha256=digest)
        config = {**env, **settings, "G2_K27": str(int(arm == "B")),
                  "PYTHONPATH": os.pathsep.join(map(str, (tree / "src", tree / "scripts", tree)))}
        trace = []
        for offset in [*range(0, args.weeks, args.block), args.weeks]:
            # The last process performs only the final cold reopen.
            if _commit(tree) != pins[arm] or _sha(SCRIPT) != info["driver_sha256"]:
                raise RuntimeError("Pinned tree or harness changed")
            count = min(args.block, args.weeks - offset)
            path = out / f"{trial}-{offset:03d}.jsonl"
            emit("start", trial=trial, offset=offset, weeks=count, utc=time.strftime("%FT%TZ", time.gmtime()))
            with path.open("x") as log, path.with_suffix(".err").open("x") as err:
                started = time.perf_counter()
                result = subprocess.run(
                    [sys.executable, SCRIPT, "_segment", store, "--offset", str(offset),
                     "--weeks", str(count), "--started", str(started), "--editions", str(args.editions),
                     "--size", str(args.size), "--population", str(args.population)],
                    env=config, cwd=tree, stdout=log, stderr=err, check=False,
                )
            emit("process", trial=trial, offset=offset, seconds=time.perf_counter()-started, rc=result.returncode)
            result.check_returncode()
            rows = _read(path)
            if [r["op"] for r in rows] != ["open", *(["week"] * count), "closed"]:
                raise RuntimeError("Incomplete process output")
            if trace and any(trace[-1][k] != rows[0][k] for k in ("head", "root")):
                raise RuntimeError("Restart changed HEAD")
            if i > 1:
                compare_rows(_read(out / f"1{args.order[0]}-{offset:03d}.jsonl"), rows)
            trace.extend(rows)
        if _sha(fixture) != digest:
            raise RuntimeError("Input fixture changed")
        emit("complete", trial=trial, seconds=time.perf_counter()-start, store_bytes=store.stat().st_size,
             sha256=digest, root=trace[-1]["root"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    outer, child = sub.add_parser("run"), sub.add_parser("_segment")
    for target in (outer, child):
        target.add_argument("--population", type=int, required=True)
        target.add_argument("--weeks", type=int, required=True)
        target.add_argument("--editions", type=int, required=True)
        target.add_argument("--size", type=int, default=8)
    outer.add_argument("control", type=Path)
    outer.add_argument("input", type=Path)
    outer.add_argument("output", type=Path)
    outer.add_argument("--order", default="ABBA", choices=("AB", "ABBA", "BA"))
    outer.add_argument("--block", type=int, required=True)
    outer.set_defaults(fn=run)
    child.add_argument("store", type=Path)
    child.add_argument("--offset", type=int, required=True)
    child.add_argument("--started", type=float, required=True)
    child.set_defaults(fn=segment)
    args = parser.parse_args()
    args.fn(args)
