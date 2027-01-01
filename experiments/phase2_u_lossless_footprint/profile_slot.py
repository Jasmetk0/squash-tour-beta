"""Diagnostic profile, never mixed with uninstrumented measurements."""

import cProfile
import json
import pstats
import sys
from contextlib import closing
from pathlib import Path

import bench
import capsule as c
import variants


def profile(source):
    digest = c.validate(source)
    with closing(c.connect(source)) as db:
        raw = bench.read_stock(db, bench.select_slots(db)[0])
    result = {"sha256": digest, "slot_bytes": len(raw)}
    for operation in ("encode", "decode"):
        profiler = cProfile.Profile()
        if operation == "encode":
            frame = profiler.runcall(variants.encode, "columns", raw)
        else:
            c.check(
                profiler.runcall(variants.decode, "columns", frame, len(raw)) == raw,
                "profile delta",
            )
        stats = pstats.Stats(profiler)
        result[operation] = {
            "total_s": stats.total_tt,
            "top_self": [
                {
                    "function": key[-1],
                    "calls": values[1],
                    "self_s": values[2],
                    "inclusive_s": values[3],
                }
                for key, values in sorted(stats.stats.items(), key=lambda x: -x[1][2])[
                    :10
                ]
            ],
        }
    return result


if __name__ == "__main__":
    print(json.dumps(profile(Path(sys.argv[1])), indent=2))
