"""Cost of strictly decoding archived match slots, the kernel of open, Finals admission, Restore and Replay.

    python -m tools.gen2_phase2.decode_kernel CAREER.sqlite [--slots 6] [--rounds 5] [--profile OUT.pstats]

Decodes the same evenly chosen closed slots several times and reports the best and median pass.
"""
import argparse
from contextlib import closing
import cProfile
import gc
import json
import sqlite3
import statistics
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("db")
parser.add_argument("--slots", type=int, default=6)
parser.add_argument("--rounds", type=int, default=5)
parser.add_argument("--profile")


def main():
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import history_lookup, native_math
    from beta_engine.experiment_gen2.match_rng import active_match_rng
    from beta_engine.experiment_gen2.native_encoding import active_writer
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, _event_model, world_stream

    with closing(sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
    run, branch = header["run_id"], header["branch_id"]
    with (closing(L5Store(args.db, run_id=run)) as store,
          closing(L5Runtime.open(store, run, branch, pointer=branch)) as rt):
        found = [digest for digest, in store.db.execute(
            "SELECT digest FROM l5_blobs WHERE length(body)>300000 ORDER BY digest")]
        texts = []
        for digest in found:
            text = store._inflate(digest, store._read_blob_body(digest))
            if text.startswith('{"accepted":'):
                texts.append(text)
            if len(texts) == args.slots:
                break
        stream = world_stream(rt.world)
        times, matches = [], 0
        profile = cProfile.Profile() if args.profile else None
        with active_match_rng(stream=stream), active_writer(rt._native_writer), history_lookup._own_memos():
            for _ in range(args.rounds):
                gc.collect()
                gc.disable()
                started = time.process_time()
                if profile:
                    profile.enable()
                events = [history_lookup.decode_event(text, _event_model) for text in texts]
                if profile:
                    profile.disable()
                times.append(time.process_time() - started)
                matches = sum(len(event.accepted) for event in events)
                del events
                gc.enable()
        if profile:
            profile.dump_stats(args.profile)
        mib = sum(map(len, texts)) / 2**20
        print(json.dumps({
            "slots": len(texts), "matches": matches, "mib": round(mib, 1), "best_s": round(min(times), 3),
            "median_s": round(statistics.median(times), 3), "ms_per_match": round(1000 * min(times) / matches, 2),
            "native_math": native_math.accelerator(stream, replay=False) is not None,
            "numerics": getattr(stream, "numerics", None),
        }))


if __name__ == "__main__":
    main()
