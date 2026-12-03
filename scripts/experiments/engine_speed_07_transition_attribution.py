"""Experiment H5: attribute repeated Signed lifecycle validation inside transition preparation."""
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
    from beta_engine.application.calendar_tour_service import CalendarTourService as Tour
    from beta_engine.domain.tournaments import calendar_native_tour_week as week
    from beta_engine.infrastructure.db import player_health_state as health
    from beta_engine.infrastructure.db import player_lifecycle_state as life

    trace = Trace()
    contexts = []
    original = Tour._transition_candidate
    original_life = life.load_saved_lifecycle

    @functools.wraps(original)
    def candidate(*args, **kwargs):
        if getattr(trace.local, "invocation", None) is None:
            return original(*args, **kwargs)
        previous = getattr(trace.local, "transition", None)
        frame = {"invocation": trace.local.invocation, "direct": [], "nested": [],
                 "matched": 0, "matched_wall_s": 0.0, "matched_cpu_s": 0.0}
        trace.local.transition = frame
        try:
            return original(*args, **kwargs)
        finally:
            trace.local.transition = previous
            contexts.append({k: v for k, v in frame.items() if k not in ("direct", "nested")}
                            | {"direct_calls": len(frame["direct"]), "nested_calls": len(frame["nested"])})

    @functools.wraps(original_life)
    def compare(payload, *, run_id, branch_id):
        frame = getattr(trace.local, "transition", None)
        if frame is None:
            return original_life(payload, run_id=run_id, branch_id=branch_id)
        stack = getattr(trace.local, "stack", [])
        nested = any(x["label"] == "load_saved_health" for x in stack)
        wall, cpu = time.perf_counter(), time.thread_time()
        result = original_life(payload, run_id=run_id, branch_id=branch_id)
        elapsed, consumed = time.perf_counter()-wall, time.thread_time()-cpu
        key = (run_id, branch_id)
        # Compare actual object identity and returned complete values only.
        # This is diagnostic equality, NOT a proof of immutable input bytes.
        # Equality overhead is outside the individual measured decoder timer.
        if nested:
            frame["nested"].append(key)
            if any(p is payload and k == key and value == result for p, k, value in frame["direct"]):
                frame["matched"] += 1
                frame["matched_wall_s"] += elapsed
                frame["matched_cpu_s"] += consumed
        else:
            frame["direct"].append((payload, key, result))
        return result

    Tour._transition_candidate = trace.wrap("transition_candidate", candidate)
    life.load_saved_lifecycle = trace.wrap("load_saved_lifecycle", compare)
    health.load_saved_health = trace.wrap("load_saved_health", health.load_saved_health)
    week.prepare_native_tour_week = trace.wrap("prepare_native_tour_week", week.prepare_native_tour_week)
    Driver = native.NativeFullSimulationDriver
    for owner, name, label in [
        (Driver, "_read_prepared_step", "read_prepared"),
        (Driver, "_install_calendar_step", "install_calendar"),
        (Driver, "_simulate_full_path", "full_path"),
        (Tour, "_verify_installed", "verify_installed"),
        (Tour, "_context", "tour_context"),
        (Tour, "_prepare_from_context", "prepare_tour"),
        (Tour, "_apply", "apply_tour"),
    ]:
        setattr(owner, name, trace.wrap(label, getattr(owner, name)))
    tasks.FullSimulationTaskWorker._execute = trace.worker(tasks.FullSimulationTaskWorker._execute)
    base.main()
    report = json.loads((root / "report.json").read_text())
    if not report["passed"] or trace.next_id != report["worker_invocations"]:
        raise RuntimeError("incomplete worker profile")
    for label, old in (("transition_candidate", "_transition_candidate"),
                       ("tour_context", "_context"), ("prepare_tour", "_prepare_from_context")):
        actual = sum(r["label"] == label for r in trace.records)
        expected = report["worker_calls"].get(old, 0)
        if actual != expected:
            raise RuntimeError(f"incomplete {label}: {actual} != {expected}")
    if not contexts or not any(c["direct_calls"] and c["nested_calls"] for c in contexts):
        raise RuntimeError("expected actual transition preparation and nested Health lifecycle read")
    by_path = {}
    for r in trace.records:
        group = by_path.setdefault("/".join(r["path"]), {"calls": 0, "wall_s": 0.0, "cpu_s": 0.0,
                                                          "self_wall_s": 0.0})
        group["calls"] += 1
        for key in ("wall_s", "cpu_s", "self_wall_s"):
            group[key] += r[key]
    matched = sum(c["matched_wall_s"] for c in contexts)
    result = {"source_tree": report["production_source_tree"],
              "worker_wall_s": report["worker_wall_seconds"],
              "matched_lifecycle_wall_s": matched,
              "matched_lifecycle_fraction": matched / report["worker_wall_seconds"],
              "contexts": contexts, "by_path": by_path, "records": trace.records}
    (root / "transition-attribution.json").write_text(json.dumps(result, indent=2))
    print("H5_TRANSITION", json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
