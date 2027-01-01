"""Reconcile changes in logical body lengths and physical page occupancy."""

import json
import sys
from contextlib import closing
from pathlib import Path

import capsule as c


def measure(path):
    checksum = c.checksum(path)
    with closing(c.connect(path)) as db:
        mode = c.info(db)
        size, payload, unused, overflow = db.execute("""
            SELECT sum(pgsize),sum(payload),sum(unused),
            sum(CASE WHEN pagetype='overflow' THEN pgsize ELSE 0 END) FROM dbstat
        """).fetchone()
        (bodies,) = db.execute("SELECT sum(length(body)) FROM u_bodies").fetchone()
        c.check(size == path.stat().st_size, "expected dense fixture")
    return mode, {
        "sha256": checksum,
        "file": size,
        "body": bodies,
        "other_payload": payload - bodies,
        "unused": unused,
        "overhead": size - unused - payload,
        "overflow_subset": overflow,
    }


if __name__ == "__main__":
    print(json.dumps(dict(measure(Path(p)) for p in sys.argv[1:]), indent=2))
