"""EXPERIMENT — DO NOT MERGE. Prepare immutable post-Save inputs and profile cold opens of copies."""
from __future__ import annotations

import argparse
import cProfile
import io
import json
import os
import pstats
import resource
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_slot_matrix import FLAGS, ROOT, digest, emit, file_sha, state

BASE = dict(FLAGS, G2_PARALLEL_INPUT="compact", G2_SLOT_RANKING="1")
# Prefix, round, matches now and after reopening, population, editions, draw.
PLANS = {
    "late": ("s1w6", 1, 64, 32, 1040, 16, 8),
    "semi": ("s0w11", 2, 32, 16, 1040, 16, 8),
    "partial": ("s0w6", 1, 3, 2, 32, 2, 4),
}


def mark():
    return time.perf_counter(), time.process_time(), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def elapsed(start, end):
    return {"wall": end[0] - start[0], "cpu": end[1] - start[1], "hwm_kib": end[2]}


def head():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def close(d):
    d.pool.close()
    d.rt.close()
    d.store.close()


def driver(plan, path):
    from experiment_gen2_season import _Driver

    from beta_engine.experiment_gen2 import runtime_l5

    assert Path(runtime_l5.__file__).resolve().is_relative_to(ROOT)
    count, editions, size = PLANS[plan][4:]
    d = _Driver(SimpleNamespace(store=path, editions=editions, size=size), io.StringIO())
    assert d.pool.compact_input and d.pool.workers == 4 and d.pool.mode == "json"
    assert d.pool.observer is None and d.rt.recovery is None and d.rt.slot_ranking
    assert len(d.rt.health.players) == count
    return d


def prepare(args):
    with args.target.open("xb") as out, args.db.open("rb") as source:
        shutil.copyfileobj(source, out)
    assert file_sha(args.target) == file_sha(args.db)
    d = driver(args.plan, args.target)
    name, number, first = PLANS[args.plan][:3]
    before = state(d.rt)
    try:
        record = d.step("next-slot", f"{name}-slot-{number}")
        d.save(record)
        after = state(d.rt)
        assert d.pool.stats["matches"] == first and not d.pool.stats["restarts"]
        assert not d.pool.stats["parent_fallback"]
    finally:
        close(d)
    assert not Path(str(args.target) + "-wal").exists()
    emit("prepared", before=before, state=after, sha=file_sha(args.target), size=args.target.stat().st_size,
         pool=d.pool.stats, step=record)


def profile_stats(prof):
    def key(item):
        filename, line, name = item
        return f"{Path(filename).name}:{line}:{name}"

    stats = pstats.Stats(prof).stats
    return {key(k): [nc, cc, own, total,
                     {key(owner): values for owner, values in parents.items() if values[3] >= 0.002}]
            for k, (cc, nc, own, total, parents) in stats.items() if total >= 0.002 or own >= 0.001}


def observe(args, path):
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalCompetitionCheckpoint,
        GlobalSlot,
    )
    from beta_engine.experiment_gen2.runtime_l4 import _event_model
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, Window

    spans, events, calls = [], [], {}

    @contextmanager
    def span(label, index=None):
        begin = mark()
        try:
            yield
        finally:
            spans.append(dict(elapsed(begin, mark()), name=label, index=index, at=begin[0]))

    class Profile(L5Runtime):
        def _decode_cp(self, manifest, part, blobs):
            with span("decode_cp"):
                if args.mode == "calls":
                    prof = cProfile.Profile()
                    cp = prof.runcall(super()._decode_cp, manifest, part, blobs)
                    calls.update(profile_stats(prof))
                    return cp
                return self.measured(manifest, part, blobs)

        def measured(self, manifest, part, blobs):
            from beta_engine.experiment_gen2.runtime_l5 import _tagged_event_adapter

            # Same D calls in order, splitting the chained expression. Release
            # json.loads' temporary tree BEFORE validation as the real call does.
            cls = GlobalCompetitionCheckpoint
            with span("root"):
                root = self._strict(blobs[manifest["root_cp"]], cls.model_fields["competition_root"].annotation)
            models = []
            if self.tagged_events:
                with span("adapter"):
                    adapter = _tagged_event_adapter()
            for index, key in enumerate(part["window"]):
                text = blobs[key]
                if self.tagged_events:
                    with span("tagged_strict", index):
                        event = adapter.validate_json(text)
                else:
                    with span("loads", index):
                        tree = json.loads(text)
                    with span("select", index):
                        model = _event_model(tree)
                    with span("release", index):
                        del tree
                    with span("strict", index):
                        event = model.model_validate_json(text)
                with span("remember", index):
                    self._remember(event, key)
                    models.append(event)
            with span("construct"):
                frame = manifest["frame"]
                cp = cls.model_construct(**{k: frame[k] for k in ("schema_version", "run_id", "branch_id")},
                                         competition_root=root, events=tuple(models))
            for validator in cls.__pydantic_decorators__.model_validators.values():
                with span("check." + validator.func.__name__):
                    validator.func(cp)
            with span("window"):
                self._remember(root, manifest["root_cp"])
                self.windows["cp.events"] = Window(part["base"], part["closed_acc"], models, part["window"])
            return cp

        def _validate_tour(self, *a, **kw):
            with span("validate_tour"):
                return super()._validate_tour(*a, **kw)

        def _decode_tour(self, *a):
            with span("decode_tour"):
                return super()._decode_tour(*a)

        def cp_fingerprint(self, cp):
            with span("cp_fingerprint"):
                return super().cp_fingerprint(cp)

    start = mark()
    store = L5Store(path)
    rt = Profile.open(store, "run", "branch", semantic=True)
    opened = elapsed(start, mark())
    assert not rt.recovery and rt.slot_ranking
    reads = store.counters.as_dict()
    # Aggregate after the clock stops. Compare complete values to authenticated bytes.
    from beta_engine.experiment_gen2.ledger import u_text

    for key, event in zip(rt.windows["cp.events"].digests, rt.cp.events, strict=True):
        text = store.get_blob(key)
        assert digest(text) == key and u_text(event.model_dump(mode="json")) == text
        row = {"type": type(event).__name__, "version": event.schema_version, "key": key, "bytes": len(text.encode())}
        if type(event) is GlobalSlot:
            snapshots = [a.ranking_authority.ranking_snapshot for a in event.authorities]
            bodies = [snapshot.model_dump_json() for snapshot in snapshots]
            row.update(matches=len(event.accepted), rallies=sum(len(m.result.rally_log.events) for m in event.accepted),
                       result_bytes=sum(len(m.model_dump_json().encode()) for m in event.accepted),
                       ranking_bytes=sum(len(b.encode()) for b in bodies), ranking_models=len(set(map(id, snapshots))),
                       rankings=[digest(b) for b in bodies], snapshot=event.snapshot_fingerprint)
        events.append(row)
    emit("profile", state=state(rt), opened=opened, spans=spans, io=reads, events=events, calls=calls)
    rt.close()
    store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=PLANS)
    parser.add_argument("db", type=Path)
    parser.add_argument("--target", type=Path, help="Prepare a new post-Save fixture at this path")
    parser.add_argument("--mode", choices=("spans", "calls"), default="spans")
    parser.add_argument("--tagged", action="store_true")
    args = parser.parse_args()
    if not __debug__ or Path(str(args.db) + "-wal").exists() or os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Use assertions, PYTHONHASHSEED=0 and checkpointed SQLite")
    for key in list(os.environ):
        if key.startswith(("G2_", "BETA_ENGINE_")):
            del os.environ[key]
    if args.target and args.tagged:
        parser.error("Use D to prepare fixtures")
    flags = dict(BASE, G2_CP_TAGGED=str(int(args.tagged)))
    os.environ.update(flags)
    sha = file_sha(args.db)
    emit("input", pin=head(), plan=args.plan, sha=sha, flags=flags, script=file_sha(Path(__file__)),
         mode="prepare" if args.target else args.mode)
    if args.target:
        prepare(args)
    else:
        with tempfile.TemporaryDirectory() as temp:
            path = shutil.copyfile(args.db, Path(temp) / "copy.sqlite")
            assert file_sha(path) == sha
            observe(args, path)
    assert file_sha(args.db) == sha
