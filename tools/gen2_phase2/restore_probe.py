"""Time a Restore, a Fork from an ancestor and the next open, each in this process.

    python -m tools.gen2_phase2.restore_probe OWN_COPY.sqlite TARGET_REVISION

CHANGES the given file, so give it a copy. Switches come from the environment.
"""
import argparse
from contextlib import closing
import json
import resource
import sqlite3
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("db")
parser.add_argument("target")


def main():
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(sqlite3.connect(args.db)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
    run, branch = header["run_id"], header["branch_id"]
    spent = {}

    def timed(label, action):
        wall, cpu = time.perf_counter(), time.process_time()
        result = action()
        spent[label] = [round(time.perf_counter() - wall, 2), round(time.process_time() - cpu, 2)]
        return result

    with closing(L5Store(args.db, run_id=run)) as store:
        with closing(timed("open", lambda: L5Runtime.open(store, run, branch, pointer=branch))) as rt:
            target = next((rid, root) for rid, root in rt.ancestors() if rid == args.target)
            version = store.db.execute("PRAGMA data_version").fetchone()[0]
            fork = timed("fork", lambda: rt.fork("probe-fork", "probe-fork-1", target_saved=target,
                                                 reviewed_version=version))
            restored = timed("restore", lambda: rt.restore(args.target, "probe-restored"))
            week, tour = rt.state.week.ordinal, rt.tour_fingerprint
        with closing(timed("open_fork", lambda: L5Runtime.open(store, run, branch, pointer="probe-fork"))) as child:
            same = child.tour_fingerprint == tour
    print(json.dumps({"week": week, "fork": fork["root"], "restored": restored["root"], "fork_equals_restore": same,
                      "wall_cpu": spent, "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}))


if __name__ == "__main__":
    main()
