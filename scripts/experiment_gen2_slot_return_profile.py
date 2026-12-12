"""EXPERIMENT — DO NOT MERGE. Diagnostic only. Times are ns on one host's monotonic clock.

No monkey patches. The parent runs SlotPool's actual submit/consume/accept code.
Only the child payload carries extra timestamps. Keep this out of paired timings.
"""

import argparse
import io
import os
import resource
import shutil
import subprocess
import tempfile
import time
import weakref
from pathlib import Path
from types import FunctionType, SimpleNamespace

from experiment_gen2_slot_matrix import FLAGS, ROOT, digest, emit, file_sha, state

from beta_engine.experiment_gen2 import parallel_slots as pool


def stamp():
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    with open("/proc/self/statm") as f:
        rss = int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 1024
    return [wall, cpu, rss, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss]


class Batch(list):
    """Same ordered (id, JSON) pairs, plus separate worker evidence."""


def work(wire, ids):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    log = {"pid": os.getpid(), "start": stamp()}
    slot = pool.SlotWorkerInput.model_validate_json(wire)
    items = {s.match_id: s for s in slot.scheduled}
    assert slots._replay_projections.get() is None
    wall, cpu, peak = {}, {}, {}
    calls = 0

    def timed(key, call, *args, **kwargs):
        start = stamp()
        result = call(*args, **kwargs)
        end = stamp()
        wall[key] = wall.get(key, 0) + end[0] - start[0]
        cpu[key] = cpu.get(key, 0) + end[1] - start[1]
        peak[key] = max(peak.get(key, 0), start[2], end[2])
        return result

    # Private diagnostic copy of the exact code object. No module or model
    # mutation. Outside replay this boundary is RNG + MatchEngine.simulate.
    def engine(*args, **kwargs):
        nonlocal calls
        calls += 1
        return timed("engine", slots._simulate_slot_match, *args, **kwargs)

    original = slots.calculate_match
    calculate = FunctionType(original.__code__, dict(original.__globals__, _simulate_slot_match=engine))
    out = Batch()
    log["ready"] = stamp()
    for mid in ids:
        match = timed("calculate", calculate, slot, items[mid])
        out.append((mid, timed("serialize", match.model_dump_json)))
    assert calls == len(ids)
    for times in (wall, cpu):
        times["other_match"] = times.pop("calculate") - times["engine"]
    out.probe = dict(log, wall=wall, cpu=cpu, rss_kib=peak, calls=calls, finish=stamp())
    return out


class Dispatch:
    def __init__(self, executor, trace):
        self.executor, self.trace = executor, trace

    def submit(self, fn, wire, ids, mode, *, compact):
        assert fn is pool._work and mode == "json" and compact
        batch = {"ids": ids, "submit": stamp()}
        self.trace.append(batch)

        def received(future):
            arrived = stamp()
            values = future.result()
            weakref.finalize(values, lambda: batch.update(list_freed=stamp()))
            batch.update(received=arrived, worker=values.probe,
                         size=sum(len(t) if t.isascii() else len(t.encode()) for _, t in values))

        future = self.executor.submit(work, wire, ids)
        future.add_done_callback(received)
        return future


class Texts(dict):
    """Measure the two distinct traversals made by compute (decode and byte count)."""

    def items(self):
        self.trace["decode_start"] = stamp()
        yield from super().items()
        self.trace["decode_end"] = stamp()

    def values(self):
        self.trace["count_start"] = stamp()
        yield from super().values()
        self.trace["count_end"] = stamp()


class Profile(pool.SlotPool):
    def __init__(self):
        super().__init__(4)
        self.trace = {"batches": []}

    def _pool(self):
        return Dispatch(super()._pool(), self.trace["batches"])

    def _run_chunks(self, wire, chunks):
        self.trace["dispatch"] = stamp()
        values, missing = super()._run_chunks(wire, chunks)
        self.trace["collected"] = stamp()
        assert not missing and len(values) == sum(map(len, chunks))
        # Shallow dict copy for diagnostics only. Strings remain the original references.
        texts = Texts(values)
        texts.trace = self.trace
        weakref.finalize(texts, lambda: self.trace.update(texts_freed=stamp()))
        self.trace["raw"] = len({id(t) for t in values.values()})
        return texts, missing

    def _decode_ready(self, wire, chunks):
        self.trace["dispatch"] = stamp()
        self.trace["decodes"] = []
        result = super()._decode_ready(wire, chunks)
        self.trace["collected"] = stamp()
        return result

    def _decode_chunk(self, chunk, pairs):
        start = stamp()
        result = super()._decode_chunk(chunk, pairs)
        self.trace["decodes"].append({"start": start, "stop": stamp(), "ids": chunk})
        return result

    def compute(self, *args):
        self.trace["compute"] = stamp()
        results = super().compute(*args)
        self.trace["decoded"] = len(results)
        self.trace["accept"] = stamp()
        return results

    def accept_slot(self, *args, **kwargs):
        self.trace["enter"] = stamp()
        outcome = super().accept_slot(*args, **kwargs)
        self.trace["end"] = stamp()
        return outcome


def run(db):
    from experiment_gen2_season import _Driver

    driver = _Driver(SimpleNamespace(store=db, editions=16, size=8), io.StringIO())
    driver.pool.close()
    p = driver.pool = driver.store.slot_pool = Profile()
    rt = driver.rt
    assert len(rt.health.players) == 1040 and rt.slot_ranking and p.compact_input
    assert rt.recovery is None and p.observer is None
    name = f"s{rt.cp.week.season_index}w{rt.cp.week.week}-slot-1"
    before = state(rt)
    start = stamp()
    driver.step("next-slot", name)
    stop = stamp()
    p.close()
    event = rt.cp.events[-1]
    assert len(event.accepted) == p.stats["matches"] == 64
    assert not p.stats["restarts"] and not p.stats["parent_fallback"]
    emit("profile", before=before, start=start, stop=stop, trace=p.trace, pool=p.stats,
         results=[[m.match_id, digest(m.model_dump_json())] for m in event.accepted],
         cp=rt.cp_fp, tour=rt.tour_fingerprint)
    rt.close()
    driver.store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    if not __debug__ or Path(str(args.source) + "-wal").exists():
        parser.error("Use assertions and a checkpointed file")
    assert all(os.environ[k] == v for k, v in FLAGS.items())
    flags = {k: v for k, v in os.environ.items() if k.startswith("G2_")}
    pin = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory() as folder:
        path = shutil.copyfile(args.source, Path(folder) / "copy.sqlite")
        emit("input", pin=pin, sha=file_sha(path), flags=flags, script=file_sha(Path(__file__)))
        run(path)
