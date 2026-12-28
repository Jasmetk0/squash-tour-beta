"""Two-week control on a disposable W9 first-slot fixture. No production inputs."""

import argparse
import json
import os
import platform
import re
import shutil
import sqlite3
import tempfile
import weakref
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench
from tools.bench_gen2_recovery import _digest
from tools.make_gen2_recovery_depth import _advance, _played_slot


def _watch_first(rt):
    for i, event in enumerate(rt.cp.events):
        for match in getattr(event, "accepted", ()):
            if match.result is None:
                continue
            result = match.result
            objects = dict(event=event, match=match, result=result, rally=result.rally_log,
                           timeline=result.timeline_log, stamina=result.stamina_log)
            # Refuse partial coverage for this exact fixture.
            return rt.closed["cp.events"].base + i, {k: weakref.ref(v) for k, v in objects.items()}
    raise ValueError("No played GlobalSlot in the active window")


def _sample(rt, watch):
    event_index, refs = watch
    closed = rt.closed["cp.events"].base
    memo = None if rt._persist is None else rt._persist[0].get("result_match_json")
    return dict(closed=closed, window=len(rt.cp.events), saved_window=len(rt.saved.events),
                retired=closed > event_index, saved_is_working=rt.saved is rt.cp,
                live=[name for name, ref in refs.items() if ref() is not None],
                digests=len(rt._digests), memo_present=memo is not None,
                memo_entries=len(memo or ()), memo_bytes=sum(len(v[1]) for v in (memo or {}).values()))


def _meter(fn, name, totals):
    def observed(*args, **kwargs):
        start = perf_counter_ns()
        value = fn(*args, **kwargs)
        elapsed = perf_counter_ns() - start
        # ClosedPlayed.__len__ includes historical matches outside the tuple.
        size = tuple.__len__(value) if isinstance(value, tuple) else len(value)
        row = totals.setdefault(name, dict(calls=0, items=0, max_items=0, inclusive_ns=0))
        row["calls"] += 1
        row["items"] += size
        row["max_items"] = max(size, row["max_items"])
        row["inclusive_ns"] += elapsed
        return value

    return observed


@contextmanager
def _observe(totals):
    from beta_engine.application import calendar_global_slot_service as service
    from beta_engine.domain.tournaments import calendar_global_slots as slots, calendar_groups

    cls = slots.GlobalCompetitionCheckpoint
    with ExitStack() as stack:
        # Install before L5 captures the getters in its private step scope.
        for key in ("week_events", "played_continuations"):
            getter = getattr(cls, key).fget
            stack.enter_context(patch.object(cls, key, property(_meter(getter, key, totals))))
        for module in (service, slots, calendar_groups):
            target = module.group_resolved_matches
            name = module.__name__.rsplit(".", 1)[-1] + ".group_resolved_matches"
            stack.enter_context(patch.object(module, "group_resolved_matches", _meter(target, name, totals)))
        yield


class _Phases:
    """Expose just the four methods used by _exec_and_save. No patch on the runtime."""

    def __init__(self, rt, watch, phases):
        self.rt, self.watch, self.phases = rt, watch, phases

    def tour_view(self):
        return self.rt.tour_view()

    def _phase(self, key, fn, arg):
        totals = {}
        with _observe(totals):
            result = fn(arg)
        self.phases[key] = dict(metrics=totals, state=_sample(self.rt, self.watch))
        return result

    def preview_payload(self, cmd):
        return self._phase("preview", self.rt.preview_payload, cmd)

    def execute(self, req):
        return self._phase("execute", self.rt.execute, req)

    def save(self, rid):
        return self._phase("save", self.rt.save, rid)


def _identity(rt):
    return [rt.head_id, rt.head_root, rt.cp_fp, rt.tour_fingerprint, rt.state.week.ordinal]


def _run(rt, observe):
    seq = re.fullmatch(r"rev-(\d{6})", rt.head_id)
    if (rt.pending or rt.recovery or not seq or len(rt.world.players) != 72
            or rt.state.week.ordinal != 8 or rt.state.week.week != 9 or rt._native_writer is None):
        raise ValueError("Expected the clean 72-player native W9 first-slot control")
    report = dict(start=_identity(rt), steps=[], observer=observe)
    watch = _watch_first(rt) if observe else None
    if observe:
        report["sample_index"] = watch[0]
        report["initial"] = _sample(rt, watch)

    def step(runtime, action, command, **kwargs):
        row = dict(action=action, command=command, before=_identity(runtime))
        if observe:
            row["phases"] = {}
            target = _Phases(runtime, watch, row["phases"])
        else:
            target = runtime
        result = bench._exec_and_save(target, action, command, **kwargs)
        if runtime.pending or runtime.head_id != kwargs["save_id"]:
            raise ValueError("Incomplete Save")
        if action == "next-slot":
            row["played"] = _played_slot(runtime, result)
        row["after"] = _identity(runtime)
        report["steps"].append(row)
        return result

    _advance(rt, None, False, 10, step, start=8, seq=int(seq[1]))
    if rt.state.week.ordinal != 10 or not any(r.get("played") for r in report["steps"]):
        raise ValueError("Expected played matches followed by W11")
    return report


def run(source, observe):
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.native_module import native_module
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    source = source.resolve(strict=True)
    if source.name != "first-slot.sqlite" or any(
        Path(str(source) + tail).exists() for tail in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("Expected the offline first-slot fixture")
    settings = {k: v for k, v in os.environ.items() if k.startswith(("SQUASH_GEN2_", "G2_"))
                and k.endswith(("WORKERS", "PROFILE", "CANONICAL", "READERS", "FREEZE", "SCOPE"))}
    if (settings.get("SQUASH_GEN2_SLOT_WORKERS") != "1"
            or settings.get("SQUASH_GEN2_MATCH_WORKERS") != "0"
            or os.getenv("PYTHONHASHSEED") != "0"):
        raise ValueError("Use the serial lab environment with a fixed hash seed")
    digest = _digest(source)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "copy.sqlite"
        shutil.copyfile(source, db)
        if _digest(db) != digest:
            raise ValueError("Changed input")
        with closing(sqlite3.connect(db)) as conn:
            (run_id,) = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
            [(branch, head, root)] = conn.execute("SELECT branch_id,head_revision_id,head_root FROM l5_branches")
        with closing(L5Store(db, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch)) as rt:
                if (rt.head_id, rt.head_root) != (head, root):
                    raise ValueError("Different source revision")
                report = _run(rt, observe)
        with closing(L5Store(db, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch)) as reopened:
                if reopened.pending or reopened.recovery or _identity(reopened) != report["steps"][-1]["after"]:
                    raise ValueError("Restart drift")
    if _digest(source) != digest:
        raise ValueError("Source changed")
    report.update(input=digest, run=run_id, branch=branch, python=platform.python_version(),
                  settings=settings, binary=_digest(Path(native_module().__file__)))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--observe", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.observe), sort_keys=True))
