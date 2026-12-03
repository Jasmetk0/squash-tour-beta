"""Experiment 07 H3: attribute repeated lifecycle decode on the original engine."""
from __future__ import annotations

import functools
import json
from pathlib import Path
import sys
import time

from engine_speed_07_context_attribution import Trace, self_test
import engine_speed_07_step_attribution as base


def main():
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        return
    root = Path(sys.argv[sys.argv.index("--root") + 1])
    repo = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(repo / "src"), str(repo)]
    from beta_engine.application import native_full_simulation as native
    from beta_engine.application import full_simulation_tasks as tasks
    from beta_engine.application import calendar_native_tour_context as working
    from beta_engine.application import calendar_tour_service as tour
    from beta_engine.infrastructure.db import player_lifecycle_state as life

    trace = Trace()
    contexts = []
    Tour = tour.CalendarTourService
    original_context = Tour._context_from_saved

    @functools.wraps(original_context)
    def compare_rows(*args, **kwargs):
        if getattr(trace.local, "invocation", None) is None:
            return original_context(*args, **kwargs)
        previous = getattr(trace.local, "lifecycle", None)
        frame = {"captured": {}, "live_rows": 0, "matched_rows": 0,
                 "matched_wall_s": 0.0, "matched_cpu_s": 0.0, "different_rows": 0}
        trace.local.lifecycle = frame
        try:
            return original_context(*args, **kwargs)
        finally:
            trace.local.lifecycle = previous
            # Retain counts, not raw row payloads or model references.
            frame["capture_rows"] = len(frame.pop("captured"))
            frame["invocation"] = trace.local.invocation
            contexts.append(frame)

    def decode(fn, *, capture):
        @functools.wraps(fn)
        def wrapped(row, run_id, branch_id, week_ordinal):
            frame = getattr(trace.local, "lifecycle", None)
            # Only compare the two explicit readers in the same context.
            stack = getattr(trace.local, "stack", [])
            active = any(item["label"] == "capture_lifecycle" for item in stack)
            live = any(item["label"] == "live_lifecycle" for item in stack)
            if frame is None or (capture and not active) or (not capture and not live):
                return fn(row, run_id, branch_id, week_ordinal)
            wall, cpu = time.perf_counter(), time.thread_time()
            result = fn(row, run_id, branch_id, week_ordinal)
            elapsed, consumed = time.perf_counter()-wall, time.thread_time()-cpu
            key = (run_id, branch_id, week_ordinal)
            actual = (row.payload_json, row.fingerprint)
            if capture:
                frame["captured"][key] = actual
            else:
                frame["live_rows"] += 1
                if frame["captured"].get(key) == actual:
                    frame["matched_rows"] += 1
                    frame["matched_wall_s"] += elapsed
                    frame["matched_cpu_s"] += consumed
                else:
                    frame["different_rows"] += 1
            return result
        return wrapped

    Tour._context_from_saved = trace.wrap("context_from_saved", compare_rows)
    Tour._live_lifecycle = staticmethod(trace.wrap("live_lifecycle", Tour._live_lifecycle))
    Tour._verify_lifecycle_and_entry = staticmethod(trace.wrap("verify_lifecycle_entry", Tour._verify_lifecycle_and_entry))
    Tour._context = trace.wrap("tour_context", Tour._context)
    native.native_context = trace.wrap("native_context", native.native_context)
    working.capture_saved_lifecycle = trace.wrap("capture_lifecycle", working.capture_saved_lifecycle)
    tour.decode_prevalidated_lifecycle = trace.wrap("decode_saved_lifecycle", tour.decode_prevalidated_lifecycle)
    life._load = decode(life._load, capture=True)
    tour.load_lifecycle_row = decode(tour.load_lifecycle_row, capture=False)
    life.get_lifecycle = trace.wrap("get_lifecycle", life.get_lifecycle)
    tour.get_lifecycle = trace.wrap("tour_get_lifecycle", tour.get_lifecycle)
    tasks.FullSimulationTaskWorker._execute = trace.worker(tasks.FullSimulationTaskWorker._execute)
    base.main()
    report = json.loads((root / "report.json").read_text())
    if not report["passed"] or trace.next_id != report["worker_invocations"]:
        raise RuntimeError("incomplete worker profile")
    for label, old in (("native_context", "native_context"), ("tour_context", "_context")):
        if sum(r["label"] == label for r in trace.records) != report["worker_calls"].get(old, 0):
            raise RuntimeError(f"incomplete {label}")
    if len(contexts) != sum(r["label"] == "context_from_saved" for r in trace.records):
        raise RuntimeError("incomplete context attribution")
    if not any(r["capture_rows"] and r["live_rows"] for r in contexts):
        raise RuntimeError("capture and live paths not exercised")
    if any(r["matched_rows"] + r["different_rows"] != r["live_rows"] for r in contexts):
        raise RuntimeError("incomplete row comparison")
    by_label = {}
    for record in trace.records:
        group = by_label.setdefault(record["label"], {"calls": 0, "wall_s": 0.0, "cpu_s": 0.0, "self_wall_s": 0.0})
        group["calls"] += 1
        for key in ("wall_s", "cpu_s", "self_wall_s"):
            group[key] += record[key]
    matched = sum(r["matched_wall_s"] for r in contexts)
    result = {"source_tree": report["production_source_tree"],
              "worker_wall_s": report["worker_wall_seconds"],
              "matched_decode_wall_s": matched,
              "matched_decode_fraction": matched / report["worker_wall_seconds"],
              "contexts": contexts, "by_label": by_label, "records": trace.records}
    (root / "lifecycle-attribution.json").write_text(json.dumps(result, indent=2))
    print("H3_LIFECYCLE", json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
