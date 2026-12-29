"""Time one cold open of a Saved career in this fresh process, and what it decodes.

    python -m tools.gen2_phase2.open_probe CAREER.sqlite [--profile OUT.pstats]

Works read-only on the caller's own copy. Switches come from the environment.
"""
import argparse
from collections import Counter
from contextlib import closing
import cProfile
import json
import resource
import sqlite3
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("db")
parser.add_argument("--profile")


def main():
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import history_lookup
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
    run, branch = header["run_id"], header["branch_id"]
    decoded, seconds, size, original = Counter(), Counter(), Counter(), history_lookup.decode_event

    def decode(text, model):
        started = time.perf_counter()
        event = original(text, model)
        name = type(event).__name__
        decoded[name] += 1
        seconds[name] += time.perf_counter() - started
        size[name] += len(text)
        return event

    history_lookup.decode_event = decode
    profile = cProfile.Profile() if args.profile else None
    wall, cpu = time.perf_counter(), time.process_time()
    with closing(L5Store(args.db, run_id=run)) as store:
        if profile:
            profile.enable()
        with closing(L5Runtime.open(store, run, branch, pointer=branch)) as rt:
            if profile:
                profile.disable()
                profile.dump_stats(args.profile)
            wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
            print(json.dumps({
                "week": rt.state.week.ordinal, "head": rt.head_id, "root": rt.head_root,
                "wall": round(wall, 2), "cpu": round(cpu, 2),
                "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
                "archive_events": dict(decoded), "archive_seconds": {k: round(v, 2) for k, v in seconds.items()},
                "archive_mib": {k: round(v / 2**20, 1) for k, v in size.items()},
                "window": {name: len(window.objs) for name, window in rt.windows.items()},
            }))


if __name__ == "__main__":
    main()
