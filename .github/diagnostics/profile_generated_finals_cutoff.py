"""Read-only, same-cutoff phase telemetry; generated career only."""
import json
import os
import resource
import sys
import time
from contextlib import ExitStack, closing
from pathlib import Path
from unittest.mock import patch

from beta_engine.experiment_gen2.internal import configure_internal_runtime

os.environ.setdefault("SQUASH_GEN2_CPP_CANONICAL", "on")
configure_internal_runtime()

from beta_engine.experiment_gen2 import native_entry_portfolio, native_finals_admission as admission
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

db, output = map(Path, sys.argv[1:])
owner = json.loads(db.with_suffix(".meta.json").read_text())
run, branch = owner["run_id"], owner["branch_id"]
stat = db.stat()
wal = db.with_name(db.name + "-wal")
if wal.exists() and wal.stat().st_size:
    raise ValueError("Profiler requires the owned checkpointed, closed generated store")

phase = {}
calls = {}
def tick(name, elapsed, count=True):
    phase[name] = phase.get(name, 0.) + elapsed
    if count:
        calls[name] = calls.get(name, 0) + 1

def timed(name, original):
    def wrapped(*args, **kwargs):
        now = time.perf_counter()
        try:
            return original(*args, **kwargs)
        finally:
            tick(name, time.perf_counter() - now)
    return wrapped

def timed_iterator(original):
    def wrapped(*args, **kwargs):
        it = iter(original(*args, **kwargs))
        calls["iter_history_editions"] = calls.get("iter_history_editions", 0) + 1
        while True:
            now = time.perf_counter()
            try:
                row = next(it)
            except StopIteration:
                return
            finally:
                tick("iter_history_editions", time.perf_counter() - now, count=False)
            yield row
    return wrapped

started = time.perf_counter()
with closing(L5Store.inspection_reader(db, run, (stat.st_dev, stat.st_ino), immutable=True)) as store:
    store.db.execute("PRAGMA query_only=ON")
    with closing(L5Runtime.open(store, run, branch, recover=False)) as rt:
        reopen_wall = time.perf_counter() - started
        open_counts = store.counters.as_dict()
        peak_open = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        spec = rt.native_qmain.finals_at_cutoff(rt.state.week)
        assert spec is not None and rt.state.week.season_index == 1 and rt.state.week.week == 55
        assert not rt.pending and not rt.state.slot_cursor
        assert rt.state == rt.signed
        original_head = (rt.head_id, rt.head_root)
        command = native_entry_portfolio.key(spec.cutoff_week.ordinal, "finals-admission")
        assert native_entry_portfolio.receipt(rt, command) is None
        before = store.counters.as_dict()
        with ExitStack() as stack:
            for name in ("_cutoff", "_terminal_receipts", "_awards", "winner",
                         "calculate_world_tour_finals_race", "select_world_tour_finals_participants"):
                stack.enter_context(patch.object(admission, name, timed(name, getattr(admission, name))))
            for name in ("published_results_for_editions", "history_edition", "match_detail"):
                stack.enter_context(patch.object(rt, name, timed(name, getattr(rt, name))))
            if hasattr(rt, "iter_history_editions"):
                stack.enter_context(patch.object(rt, "iter_history_editions",
                                                 timed_iterator(rt.iter_history_editions)))
            wall_start, cpu_start = time.perf_counter(), time.process_time()
            result = admission.build(rt, rt.native_qmain, command_id=command,
                                     source_saved_head=rt.head_id, spec=spec)
            build_wall, build_cpu = time.perf_counter() - wall_start, time.process_time() - cpu_start
        after = store.counters.as_dict()
        assert tuple(store.branch_head(run, branch)) == original_head
        assert not rt.pending and store.db.total_changes == 0
        assert len(result.selection.participants) == 8
        report = {"head": original_head, "admission": result.fingerprint,
                  "eligible_results": result.race.eligible_result_count,
                  "reopen_wall_s": reopen_wall, "build_wall_s": build_wall, "build_cpu_s": build_cpu,
                  "peak_open_rss_kb": peak_open,
                  "peak_process_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "open_counters": open_counts,
                  "build_counters": {key: after[key] - before[key] for key in before},
                  "phase_inclusive_s": phase, "calls": calls}
        output.write_text(json.dumps(report), encoding="utf-8")
        print(json.dumps({key: value for key, value in report.items()
                          if key not in ("head", "admission")}, indent=2))
