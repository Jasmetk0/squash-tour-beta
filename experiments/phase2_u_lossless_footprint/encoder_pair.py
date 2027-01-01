"""Isolate the UC4 encoder implementation at identical block width."""

import hashlib
import json
import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import bench
import capsule as c
import variants


def worker(source, key):
    with closing(c.connect(source)) as db:
        raw = c.account.decode(key, c.body(db, "l5_blobs", key))
    frame, times = bench.measure(lambda: variants.encode("wide", raw))
    c.check(variants.decode("wide", frame, len(raw)) == raw, "roundtrip")
    return {
        "native": bool(os.getenv("U_ENCODER")),
        "time": times,
        "frame_sha256": hashlib.sha256(frame).hexdigest(),
        "bytes": len(frame),
    }


def run(source):
    digest = c.validate(source)
    with closing(c.connect(source)) as db:
        key = bench.select_slots(db)[0]
    rows = []
    for arm in "AAABBABAAB":
        env = os.environ.copy()
        env.pop("U_NATIVE", None)
        if arm == "A":
            env.pop("U_ENCODER", None)
        row = json.loads(
            subprocess.check_output([sys.executable, __file__, source, key], env=env)
        )
        c.check(row["native"] == (arm == "B"), "missing native library")
        rows.append(row)
    c.check(len({r["frame_sha256"] for r in rows}) == 1, "frame drift")
    return {
        "source_sha256": digest,
        "runs": rows,
        "summary": {
            label: bench.stats([r["time"]["wall_ms"] for r in group])
            for label, group in (
                ("AA", rows[:2]),
                ("Python", [r for r in rows[2:] if not r["native"]]),
                ("C++", [r for r in rows if r["native"]]),
            )
        },
    }


if __name__ == "__main__":
    path = Path(sys.argv[1])
    print(
        json.dumps(
            run(path) if len(sys.argv) == 2 else worker(path, sys.argv[2]), indent=2
        )
    )
