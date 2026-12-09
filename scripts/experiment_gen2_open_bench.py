#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. One cold open of STORE in THIS fresh process, measured.

The runtime is chosen by the environment exactly as in every experiment script
(``G2_L4=1`` -> Gen II-L4 with ``G2_L4_AUDIT``; otherwise Gen II-L2/L3 by its
flags). Prints one JSON line: wall and CPU seconds, VmHWM (peak) and VmRSS
after the open, the runtime's timers and verification levels, ledger read
counters, and optionally the time of ``--queries`` historical match-detail
look-ups (the first and the last closed match).
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def memory():
    out = {}
    for line in open("/proc/self/status"):
        if line.startswith(("VmRSS", "VmHWM")):
            key, value = line.split(":")
            out[key] = int(value.split()[0]) // 1024
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store")
    parser.add_argument("--no-semantic", action="store_true")
    parser.add_argument("--queries", action="store_true")
    parser.add_argument("--label", default="")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "src"))
    import beta_engine.application.calendar_tour_service  # noqa: F401 - import cost excluded
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    cls = runtime_class()
    store = L2Store(args.store)
    before = memory()
    cpu, wall = time.process_time(), time.perf_counter()
    rt = cls.open(store, "run", "branch", semantic=not args.no_semantic, recover=False)
    if hasattr(rt, "await_audit"):
        rt.await_audit()
    out = {"label": args.label, "store": Path(args.store).name, "runtime": cls.__name__,
           "wall_s": round(time.perf_counter() - wall, 2), "cpu_s": round(time.process_time() - cpu, 2),
           "children_cpu_s": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime, 2),
           "rss_before_mb": before["VmRSS"], **{k + "_mb": v for k, v in memory().items()},
           "head": rt.head_id, "root": rt.head_root, "events": len(rt.cp.events),
           "timers": {k: round(v, 2) for k, v in rt.timers.items()},
           "levels": getattr(rt, "levels", None), "verified": rt._verified,
           "segments": getattr(rt, "segment_stats", None), "counters": store.counters.as_dict(),
           "store_mb": round(Path(args.store).stat().st_size / 2**20, 1)}
    if args.queries:
        ids = [m.match_id for e in rt.cp.events for m in (getattr(e, "accepted", ()) or ())]
        timings = []
        for match_id in (ids[0], ids[len(ids) // 2], ids[0]):
            t = time.perf_counter()
            detail = rt.match_detail(match_id)
            timings.append(round(time.perf_counter() - t, 3))
            assert detail.result.rally_log is not None
        out["match_detail_s"] = timings  # first, middle, first again (LRU)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
