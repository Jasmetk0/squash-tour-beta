"""Time every step of a Replay between two Saved revisions, like one segment of the full Replay.

    python -m tools.gen2_phase2.replay_probe CAREER.sqlite FIRST LAST [--profile OUT.pstats]

FIRST and LAST are positions in the chain. The stored state FIRST is trusted,
everything after it is executed and compared with its revision. Diagnosis only,
it proves nothing about the revisions before FIRST. Works on your own copy.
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
parser.add_argument("first", type=int)
parser.add_argument("last", type=int)
parser.add_argument("--profile")


def main():
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import history_lookup, l5audit
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
    run, branch = header["run_id"], header["branch_id"]
    spent, reads = Counter(), []

    def timed(owner, name, label):
        original = getattr(owner, name)

        def call(*positional, **named):
            started = time.perf_counter()
            try:
                return original(*positional, **named)
            finally:
                spent[label] += time.perf_counter() - started

        setattr(owner, name, call)

    decode = history_lookup.decode_event

    def decoding(text, model):
        reads.append(hash(text))
        return decode(text, model)

    history_lookup.decode_event = decoding
    timed(L5Runtime, "execute", "execute")
    timed(L5Runtime, "replay_check", "check")
    timed(L5Runtime, "_load_head", "load")
    timed(history_lookup, "decode_event", "archive_decode")
    known, last = set(), [time.perf_counter()]

    def progress(position, revision):
        now = time.perf_counter()
        print(json.dumps({"position": position, "revision": revision, "wall": round(now - last[0], 2),
                          **{name: round(value, 2) for name, value in spent.items()},
                          "archive_events": len(reads), "distinct": len(set(reads)),
                          "seen_in_an_earlier_step": len(set(reads) & known)}), flush=True)
        known.update(reads)
        reads.clear()
        spent.clear()
        last[0] = now

    profile = cProfile.Profile() if args.profile else None
    with closing(L5Store(args.db, run_id=run)) as store:
        chain = [(rid, root) for rid, root, _ in reversed(store.authenticated_lineage(run, branch))]
        if profile:
            profile.enable()
        l5audit.replay_range(store, run, header.get("sporting_branch_id") or branch, branch,
                             chain, args.first, args.last, progress=progress)
        if profile:
            profile.disable()
            profile.dump_stats(args.profile)
    print(json.dumps({"peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}))


if __name__ == "__main__":
    main()
