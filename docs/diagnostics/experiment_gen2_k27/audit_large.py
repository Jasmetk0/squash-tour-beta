"""EXPERIMENT — DO NOT MERGE. Replay every K-27 command from migration with no anchor."""
import json
import sys
import time

from experiment_gen2_season import _rss

from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.parallel_slots import install_from_env


def main():
    start = time.perf_counter()
    pool = install_from_env()
    store = L5Store(sys.argv[1])
    store.slot_pool = pool
    before = store.branch_head("run", "branch")
    print(json.dumps({"op": "start", "head": before, "utc": time.strftime("%FT%TZ", time.gmtime())}), flush=True)

    def progress(n, rid):
        if n % 100 == 0:
            print(json.dumps({"op": "progress", "revisions": n, "head": rid, "s": time.perf_counter()-start,
                              "cpu": time.process_time(), "matches": pool.stats["matches"], **_rss()}), flush=True)

    try:
        res = replay_audit(store, "run", "branch", progress=progress, from_anchor=False, anchor=False)
        assert res["head"] == before[0] and store.branch_head("run", "branch") == before
        assert pool.stats["restarts"] == pool.stats["parent_fallback"] == 0
        print(json.dumps({"op": "replayed", "wall": time.perf_counter()-start, "cpu": time.process_time(),
                          "result": res, "pool": pool.stats, **_rss()}), flush=True)
    finally:
        pool.close()
        store.close()


if __name__ == "__main__":
    main()
