"""EXPERIMENT — DO NOT MERGE. Additional D proof with a fresh Python and pool after each week."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import experiment_gen2_slot_matrix as matrix


def cold(args):
    with args.reference.open() as f:
        ref = [json.loads(row) for row in f]
    assert ref[0]["plan"] == "weeks" and ref[0]["arm"] == "D" and ref[-1]["op"] == "complete"
    assert not Path(str(args.db) + "-wal").exists()
    assert matrix.file_sha(args.db) == ref[0]["sha"]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    env.update(ref[0]["flags"], PYTHONHASHSEED="0")
    with tempfile.TemporaryDirectory() as folder:
        db = shutil.copyfile(args.db, Path(folder) / "resume.sqlite")
        for i in range(3):
            run = subprocess.run([sys.executable, __file__, str(db), "--child"], env=env,
                                 check=True, stdout=subprocess.PIPE)
            rows = [json.loads(line) for line in run.stdout.splitlines()]
            assert rows[0]["script"] == ref[0]["script"] and rows[0]["engine"] == ref[0]["engine"]
            assert rows[0]["flags"] == ref[0]["flags"]
            assert rows[1]["state"] == ref[1 + i * 2]["state"]
            assert rows[2]["proof"] == ref[2 + i * 2]["proof"]
            assert rows[2]["wire"] == ref[2 + i * 2]["wire"]
            assert rows[3]["state"] == ref[3 + i * 2]["state"] and rows[4]["op"] == "complete"
            sys.stdout.buffer.write(run.stdout)
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not __debug__ or args.child == bool(args.reference):
        parser.error("Use assertions and --reference path/to/4D.jsonl")
    if args.child:
        args.plan, args.arm, args.sha = "single", "D", matrix.file_sha(args.db)
        args.pin = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=matrix.ROOT, text=True).strip()
        matrix.PLANS["single"] = (1040, 16, 8, 1)
        matrix.measure(args)
    else:
        cold(args)
