"""EXPERIMENT — DO NOT MERGE. Inspect actual G/H checkpoint validation in fresh L5 opens."""
from __future__ import annotations

import argparse
import cProfile
import gc
import hashlib
import os
import pstats
import shutil
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

from experiment_gen2_restart_profile import BASE, elapsed, head, mark
from experiment_gen2_slot_matrix import ROOT, emit, file_sha, state

FLAGS = dict(BASE, G2_CP_TAGGED="1")


class Collections:
    """Stop the cProfile clock during Python GC. Observe every generation without changing policy."""

    def __init__(self):
        self.started = None
        self.totals = [[0, 0, 0.0, 0.0] for _ in range(3)]
        self.paused = 0.0

    def observe(self, phase, info):
        now = time.perf_counter()
        if phase == "start":
            self.started = now
            self.cpu = time.process_time()
            return
        cost = now - self.started
        row = self.totals[info["generation"]]
        row[0] += 1
        row[1] += info["collected"]
        row[2] += cost
        row[3] += time.process_time() - self.cpu
        self.paused += cost
        self.started = None

    def timer(self):
        return (time.perf_counter() if self.started is None else self.started) - self.paused


def functions(profiler):
    """Call counts, exclusive/inclusive seconds and significant incoming edges."""
    def key(item):
        filename, line, name = item
        return f"{Path(filename).name}:{line}:{name}"

    stats = pstats.Stats(profiler).stats
    return {key(k): [nc, cc, own, total,
                     {key(owner): values for owner, values in parents.items()
                      if values[3] >= 0.001 or "calendar_official" in owner[0] or "ranking_snapshot_authority" in owner[0]}]
            for k, (cc, nc, own, total, parents) in stats.items()
            if total >= 0.001 or "calendar_official" in k[0] or "ranking_snapshot_authority" in k[0]}


def inspect_open(args, path):
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    measurements = {}
    profiler = None

    class Probe(L5Runtime):
        def _decode_cp(self, *a):
            nonlocal profiler
            assert self.tagged_events and self.slot_ranking
            assert getattr(self, "checkpoint_ranking", False) == (args.arm == "H")
            gc_clock = Collections()
            allocations = args.mode == "memory"
            if allocations:
                tracemalloc.start(1)
            if args.mode == "calls":
                profiler = cProfile.Profile(timer=gc_clock.timer)
            blocks = sys.getallocatedblocks()
            gc.callbacks.append(gc_clock.observe)
            start = mark()
            try:
                if profiler:
                    result = profiler.runcall(super()._decode_cp, *a)
                else:
                    result = super()._decode_cp(*a)
            finally:
                end = mark()
                gc.callbacks.remove(gc_clock.observe)
            measurements["blocks_delta"] = sys.getallocatedblocks() - blocks
            if allocations:
                measurements["live_peak_bytes"] = tracemalloc.get_traced_memory()
                measurements["tracer_bytes"] = tracemalloc.get_tracemalloc_memory()
                tracemalloc.stop()
            measurements.update(cp=elapsed(start, end), gc=gc_clock.totals, outside_gc=end[0] - start[0] - gc_clock.paused)
            return result

    start = mark()
    store = L5Store(path)
    rt = Probe.open(store, "run", "branch", semantic=True)
    opened = elapsed(start, mark())
    try:
        assert not rt.recovery
        # All content inspections are outside the clocks, including all extra serializations.
        keys, rankings, bindings = [], [], []
        for obj, key in zip(rt.cp.events, rt.windows["cp.events"].digests, strict=True):
            assert u_text(obj.model_dump(mode="json")) == store.get_blob(key)
            keys.append(key)
            for authority in getattr(obj, "authorities", ()):
                if authority.ranking_authority is not None:
                    bindings.append(authority.ranking_authority)
                    rankings.append(bindings[-1].ranking_snapshot)

        def content(values):
            raw = [v.model_dump_json().encode() for v in values]
            return {"objects": len(set(map(id, values))), "contents": len(set(raw)),
                    "bytes": sum(map(len, raw)), "sha": [hashlib.sha256(v).hexdigest() for v in raw]}

        emit("profile", state=state(rt), opened=opened, detail=measurements, keys=keys, rankings=content(rankings),
             calendars=len({id(v.run_calendar) for v in rankings}), bindings=content(bindings),
             calls=functions(profiler) if profiler else {})
    finally:
        rt.close()
        store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=("late", "semi"))
    parser.add_argument("db", type=Path)
    parser.add_argument("mode", choices=("clock", "calls", "memory"))
    parser.add_argument("arm", choices=("G", "H"))
    args = parser.parse_args()
    if not __debug__ or Path(str(args.db) + "-wal").exists() or os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Use assertions, PYTHONHASHSEED=0 and checkpointed SQLite")
    for key in list(os.environ):
        if key.startswith(("G2_", "BETA_ENGINE_")):
            del os.environ[key]
    flags = dict(FLAGS, G2_CP_RANKING=str(int(args.arm == "H")))
    os.environ.update(flags)
    sha = file_sha(args.db)
    assert Path(__file__).resolve().is_relative_to(ROOT)
    emit("input", pin=head(), script=file_sha(Path(__file__)), plan=args.plan, sha=sha,
         flags=flags, mode=args.mode, arm=args.arm)
    with tempfile.TemporaryDirectory() as temp:
        path = shutil.copyfile(args.db, Path(temp) / "copy.sqlite")
        assert file_sha(path) == sha
        inspect_open(args, path)
    assert file_sha(args.db) == sha
