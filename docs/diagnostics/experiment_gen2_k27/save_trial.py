"""EXPERIMENT — DO NOT MERGE. Check the follow-up Save guard on a late, already segmented week.

PYTHONPATH must contain the B scripts directory. Use the closed SQLite file
from trial 2B, ordinary copies, a new folder and the frozen B/C worktrees.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from experiment_gen2_k27_bench import SCRIPT, _commit, _read, _sha, compare_rows, emit

PINS = {"B": "751d6b126106bd23803a3c84d018922ee24b538e", "C": "7df9b3e8a14a587eac36126d11161f1fecb26ab6"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree_b", type=Path)
    parser.add_argument("tree_c", type=Path)
    parser.add_argument("input", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--population", type=int, required=True, choices=(256, 1040))
    args = parser.parse_args()
    trees = {"B": args.tree_b.resolve(), "C": args.tree_c.resolve()}
    assert SCRIPT.parents[1] == trees["B"]
    assert not Path(str(args.input) + "-wal").exists()
    args.work.mkdir(parents=True, exist_ok=False)
    source = _sha(args.input)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    settings = {"PYTHONHASHSEED": "0", "G2_L5": "1", "G2_SHARE": "1", "G2_INCR": "1",
                "G2_PARALLEL": "4", "G2_PARALLEL_TRANSFER": "json", "G2_K27": "1"}
    editions = 8 if args.population == 256 else 16
    emit("setup", order="BCCB", pins=PINS, sha256=source, settings=settings, source="2B",
         population=args.population, editions=editions, size=8, driver_sha256=_sha(SCRIPT))
    baseline = None
    for i, arm in enumerate("BCCB", 1):
        trial = f"{i}{arm}"
        tree = trees[arm]
        assert _commit(tree) == PINS[arm]
        runenv = {**env, **settings, "PYTHONPATH": os.pathsep.join(map(str, (tree / "src", tree / "scripts", tree)))}
        started_utc = time.strftime("%FT%TZ", time.gmtime())
        start = time.perf_counter()
        path = args.work.resolve() / f"{trial}.sqlite"
        shutil.copyfile(args.input, path)
        assert _sha(path) == source
        emit("copy", trial=trial, utc=started_utc, sha256=source, copy_and_verify_s=time.perf_counter()-start)
        trace = []
        for offset in (0, 1):
            log = path.with_suffix(f".{offset}.jsonl")
            with log.open("x") as out:
                started = time.perf_counter()
                subprocess.run([sys.executable, SCRIPT, "_segment", path, "--offset", str(offset),
                                "--weeks", str(1-offset), "--started", str(started), "--editions", str(editions),
                                "--size", "8", "--population", str(args.population)], cwd=tree, env=runenv,
                               stdout=out, check=True)
            for row in _read(log):
                print(json.dumps({"trial": trial, "offset": offset, **row}, separators=(",", ":")), flush=True)
                trace.append(row)
        assert [r["op"] for r in trace] == ["open", "week", "closed", "open", "closed"]
        assert all(row["root"] == trace[1]["root"] for row in trace[2:])
        assert all(row["window"] == [1, 1] for row in trace if "window" in row)
        assert trace[1]["start"] == [1, 11 if args.population == 256 else 6]
        if baseline is None:
            baseline = trace
        compare_rows(baseline, trace)
        assert [r["root"] for r in baseline] == [r["root"] for r in trace]
        assert _sha(args.input) == source
        emit("complete", trial=trial, seconds=time.perf_counter()-start, utc=time.strftime("%FT%TZ", time.gmtime()),
             sha256=source, root=trace[-1]["root"])


if __name__ == "__main__":
    main()
