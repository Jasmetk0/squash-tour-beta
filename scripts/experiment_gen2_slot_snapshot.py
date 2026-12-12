"""EXPERIMENT — DO NOT MERGE. Parent only, unchanged JSON workers, one process per trial."""
from __future__ import annotations

import argparse
import cProfile
import hashlib
import io
import json
import os
import pstats
import resource
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from experiment_gen2_season import _Driver

from beta_engine.application import calendar_global_slot_service as service
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot as Snapshot,
)
from beta_engine.domain.tournaments.calendar_global_slots import (
    CalendarEditionAuthority,
    GlobalSlot,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority as Binding,
)
from beta_engine.experiment_gen2 import runtime_l5


def emit(op, **fields):
    print(json.dumps(dict(op=op, **fields), separators=(",", ":"), ensure_ascii=False), flush=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def state(rt):
    return {"head": rt.head_id, "root": rt.head_root, "cp": rt.cp_fp, "tour": rt.tour_fingerprint}


@contextmanager
def driver(path):
    out = io.StringIO()
    d = _Driver(SimpleNamespace(store=path, size=8, editions=16), out)
    try:
        assert len(d.rt.health.players) == 1040
        emit("open", **state(d.rt), seconds=json.loads(out.getvalue())["wall"])
        yield d
    finally:
        d.pool.close()
        d.rt.close()
        assert d.store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0
        d.store.close()


class Meter:
    """Charge each interval once, to the innermost active boundary."""
    def __init__(self):
        self.wall, self.cpu, self.calls = Counter(), Counter(), Counter()
        self.current = None

    def switch(self, label):
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        if self.current:
            self.wall[self.current] += wall - self.start
            self.cpu[self.current] += cpu - self.used
        self.current, self.start, self.used = label, wall, cpu

    def timed(self, label, fn):
        def measured(*args, **kwargs):
            outer = self.current
            self.calls[label] += 1
            self.switch(label)
            try:
                return fn(*args, **kwargs)
            finally:
                self.switch(outer)
        return measured

    @contextmanager
    def measure(self, d):
        with ExitStack() as stack:
            for obj, name, label in [
                (service, "freeze_slot", "assemble"), (service, "prepare_global_slot", "prepare"),
                (d.pool, "compute", "pool_codec"), (d.pool, "_run_chunks", "pool_submit_wait"),
                (d.rt, "_validate_tour", "validate_tour"), (d.rt, "cp_fingerprint", "cp_hash"),
                (d.rt, "_sync_lists", "sync"), (Binding, "_fingerprint", "binding_hash"),
            ]:
                stack.enter_context(patch.object(obj, name, self.timed(label, getattr(obj, name))))
            stack.enter_context(patch.object(Snapshot, "fingerprint", property(
                self.timed("ranking_fp", Snapshot.fingerprint.fget))))
            # Observe the actual decoder selected by this runtime, including any scoped patch.
            freeze = service.freeze_slot

            def traced(*args, **kwargs):
                decode = self.timed("validate_slot", GlobalSlot.model_validate_json)
                with patch.object(GlobalSlot, "model_validate_json", staticmethod(decode)):
                    return freeze(*args, **kwargs)

            stack.enter_context(patch.object(service, "freeze_slot", traced))
            self.switch("other")
            try:
                yield
            finally:
                self.switch(None)


@contextmanager
def profile():
    """Separate census. Count full serializations at model boundaries and nested Python validators."""
    copies = Counter()
    profiler = cProfile.Profile()

    def observe(cls, name):
        original = getattr(cls, name)

        def wrapped(obj, *args, **kwargs):
            value = original(obj, *args, **kwargs)
            # Count actual subtrees, including those emitted by the Rust serializer.
            if name == "model_dump_json":
                n = value.count('"schema_version":"calendar_official_ranking_candidate.v1"')
            elif name == "model_dump":
                def count(body):
                    if "authorities" in body:
                        return sum(map(count, body["authorities"]))
                    if "ranking_authority" in body:
                        return count(body["ranking_authority"] or {})
                    if "ranking_snapshot" in body:
                        return count(body["ranking_snapshot"])
                    return int(body.get("schema_version") == "calendar_official_ranking_candidate.v1")
                n = count(value)
            else:
                n = 1
            copies[cls.__name__ + "." + name] += n
            return value
        return patch.object(cls, name, wrapped)

    with ExitStack() as stack:
        for cls in (Snapshot, Binding, CalendarEditionAuthority, GlobalSlot):
            for name in ("model_dump", "model_dump_json"):
                stack.enter_context(observe(cls, name))
        for name in ("__copy__", "__deepcopy__"):
            stack.enter_context(observe(Snapshot, name))
        profiler.enable()
        yield
        profiler.disable()
    rows = {}
    for (filename, line, name), (_, calls, own, total, _) in pstats.Stats(profiler).stats.items():
        if name in {"validate_snapshot", "validate_local_consistency", "validate_sources",
                    "validate_scope_and_week", "canonical_evidence", "_hash", "_fingerprint",
                    "freeze_slot", "build_initial", "model_validate_json", "_validate_tour"}:
            rows[f"{Path(filename).name}:{line}:{name}"] = [calls, round(own, 6), round(total, 6)]
    emit("profile", copies=copies, inclusive=rows)


def census(rt):
    authorities = [a for a in rt.state.editions if a.edition.week == rt.cp.week]
    snapshots = [a.ranking_authority.ranking_snapshot for a in authorities]
    texts = {s.model_dump_json().encode() for s in snapshots}
    assert len(snapshots) == 16 and len(texts) == 1
    text = texts.pop()
    emit("source", authorities=len(snapshots), instances=len(set(map(id, snapshots))),
         ranking_sha256=hashlib.sha256(text).hexdigest(), bytes=len(text),
         rows=len(snapshots[0].rows), results=sum(len(r.counted_results) for r in snapshots[0].rows),
         current=rt.state.rankings[-1].model_dump_json().encode() == text)
    return text


def run_trial(d, name, profiling):
    meter = Meter()
    with ExitStack() as stack:
        if profiling:
            census(d.rt)
            stack.enter_context(profile())
        stack.enter_context(meter.measure(d))
        rec = d.step("next-slot", name)
    started, cpu = time.perf_counter(), time.process_time()
    d.save(rec)
    emit("trial", **state(d.rt), name=name, wall_ns=meter.wall, cpu_ns=meter.cpu, calls=meter.calls,
         wall=sum(meter.wall.values()) / 1e9, cpu=sum(meter.cpu.values()) / 1e9,
         save=time.perf_counter() - started, save_cpu=time.process_time() - cpu,
         hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, pool=d.pool.stats)


def proof(d, args, index, name):
    """Emit the first differing byte in execution order. No proof I/O in timings."""
    rt = d.rt
    expected = args.compare
    folder = expected or args.record
    reference = census(rt)
    records = {}

    def check(key, value):
        raw = (value if isinstance(value, str) else json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)).encode()
        target = folder / f"{index}-{key}"
        if expected:
            original = target.read_bytes()
            if original != raw:
                offset = next((i for i, (a, b) in enumerate(zip(original, raw)) if a != b),
                              min(len(original), len(raw)))
                raise AssertionError((name, key, offset, original[offset:offset+64], raw[offset:offset+64]))
        else:
            with target.open("xb") as stream:
                stream.write(raw)
        records[key] = [len(raw), hashlib.sha256(raw).hexdigest()]

    def inspect(authorities):
        rankings = [a.ranking_authority.ranking_snapshot for a in authorities]
        assert len(rankings) == 16 and all(s.model_dump_json().encode() == reference for s in rankings)
        return len({id(s.rows) for s in rankings})

    check("inspection", service.slot_inspection(rt.state, rt.cp))
    preview, execute, chunks, freeze = rt.preview, rt.execute, d.pool._run_chunks, service.freeze_slot
    shared = []

    def review(command):
        prepared = preview(command)
        check("preview", prepared[0])
        return prepared

    def commit(request):
        check("request", request)
        result = execute(request)
        check("result", result)
        return result

    def frozen(*pos, **kw):
        slot = freeze(*pos, **kw)
        check("freeze" + str(len(shared)), slot.model_dump_json())
        shared.append(inspect(slot.authorities))
        return slot

    def transfer(slot_json, ids):
        check("worker_input", slot_json)
        check("chunks", ids)
        texts, missing = chunks(slot_json, ids)
        assert not missing and len(texts) == 64 >> index
        check("worker_results", sorted(texts.items()))
        return texts, missing

    with (patch.object(rt, "preview", review), patch.object(rt, "execute", commit),
          patch.object(service, "freeze_slot", frozen), patch.object(d.pool, "_run_chunks", transfer)):
        rec = d.step("next-slot", name)
    assert len(shared) == 3
    assert all(records[f"freeze{i}"] == records["worker_input"] for i in range(3))
    check("completed_slot", rt.cp.events[-1].model_dump_json())
    check("fingerprints", [rt.cp_fp, rt.tour_fingerprint, rt.cp.events[-1].snapshot_fingerprint])
    check("editions", [a.model_dump_json() for a in rt.state.editions])
    shared.append(inspect([a for a in rt.state.editions if a.edition.week == rt.cp.week]))
    d.save(rec)
    check("save", state(rt))
    check("header", rt.store.read_header(rt.run_id, rt.head_id, rt.head_root))
    emit("proof", name=name, **state(rt), compared=bool(expected), row_sets=shared, fields=records)


def simulate(args, path):
    with driver(path) as d:
        week = d.rt.cp.week
        if args.mode == "prepare":
            d.enter_due_editions(week.model_dump(mode="json"))
            census(d.rt)
            emit("ready", **state(d.rt))
        inspection = service.slot_inspection(d.rt.state, d.rt.cp)
        assert not inspection["blockers"] and not inspection["conflicts"]
        assert inspection["remaining"] == 64 and len({m["edition_id"] for m in inspection["matches"]}) == 16
        if args.mode == "proof":
            for i in range(3):
                proof(d, args, i, f"s{week.season_index}w{week.week}-slot-{i+1}")
            assert service.slot_inspection(d.rt.state, d.rt.cp) is None
            assert d.pool.stats["matches"] == 112 and not d.pool.stats["parent_fallback"]
            assert not d.pool.stats["restarts"]
            saved = state(d.rt)
        elif args.mode != "prepare":
            run_trial(d, f"s{week.season_index}w{week.week}-slot-1", args.mode == "profile")
            assert d.pool.stats["matches"] == 64
            assert d.pool.stats["restarts"] == d.pool.stats["parent_fallback"] == 0


    if args.mode == "proof":
        with driver(path) as reopened:
            assert state(reopened.rt) == saved
            emit("reopened", **saved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "profile", "bench", "proof"))
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--record", type=Path)
    group.add_argument("--compare", type=Path)
    args = parser.parse_args()
    if (args.mode == "proof") != bool(args.record or args.compare):
        parser.error("Use --record or --compare for proof only")
    if args.record:
        args.record.mkdir()
    if not __debug__ or (args.mode == "prepare") != bool(args.out):
        parser.error("Use assertions and provide --out only for prepare")
    flags = {k: v for k, v in os.environ.items() if k.startswith("G2_")}
    assert flags["G2_L5"] == flags["G2_INCR"] == flags["G2_SHARE"] == "1"
    assert flags["G2_PARALLEL"] == "4" and flags["G2_PARALLEL_TRANSFER"] == "json"
    assert os.environ["PYTHONHASHSEED"] == "0"
    engine = Path(runtime_l5.__file__).resolve().parents[3]
    assert not Path(str(args.source) + "-wal").exists()
    with tempfile.TemporaryDirectory(dir=args.source.parent) as tmp:
        target = args.out or Path(tmp) / "trial.sqlite"
        with args.source.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        emit("input", mode=args.mode, flags=flags, fixture=digest(target), size=target.stat().st_size,
             driver=digest(Path(__file__)), engine=subprocess.check_output(
                 ["git", "-C", engine, "rev-parse", "HEAD"], text=True).strip())
        simulate(args, target)
        if args.out:
            emit("prepared", fixture=digest(target), size=target.stat().st_size)


if __name__ == "__main__":
    main()
