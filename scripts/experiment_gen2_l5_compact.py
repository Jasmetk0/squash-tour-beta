"""Gen II-L5 cold-tier compaction: closed history blobs zlib -> xz (lossless, root-neutral).

EXPERIMENT — DO NOT MERGE. Run on a store (a copy for measurements); prints the
byte totals, the time, and the size of a VACUUM INTO copy before and after.
Every recompressed body is checked to inflate to the digest's exact text.

Usage: experiment_gen2_l5_compact.py STORE [--branch branch] [--preset 6]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from beta_engine.experiment_gen2.l5store import L5Store, closed_digests


def _vacuum_size(store):
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(store.path))) as tmp:
        target = os.path.join(tmp, "v.l5")
        store.db.execute("VACUUM INTO ?", (target,))
        return os.path.getsize(target)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("store")
    parser.add_argument("--branch", default="branch")
    parser.add_argument("--preset", type=int, default=6)
    args = parser.parse_args(argv)
    store = L5Store(args.store)
    total_before = store.db.execute("SELECT sum(length(body)) FROM l5_blobs").fetchone()[0]
    file_before = _vacuum_size(store)
    t = time.perf_counter()
    digests = closed_digests(store, store.run_id, args.branch)
    result = store.compact_cold(digests, preset=args.preset)
    elapsed = time.perf_counter() - t
    total_after = store.db.execute("SELECT sum(length(body)) FROM l5_blobs").fetchone()[0]
    file_after = _vacuum_size(store)
    t = time.perf_counter()
    texts = store.get_blobs(digests)
    read_s = time.perf_counter() - t
    raw = sum(len(x.encode()) for x in texts.values())
    store.close()
    print(json.dumps({**result, "closed_text_bytes": raw, "seconds": round(elapsed, 1),
                      "read_all_closed_s": round(read_s, 2),
                      "all_blob_bytes_before": total_before, "all_blob_bytes_after": total_after,
                      "vacuumed_file_before": file_before, "vacuumed_file_after": file_after}))


if __name__ == "__main__":
    main()
