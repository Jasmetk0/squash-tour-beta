"""Experiment 07 H2: nested, worker-only context attribution; no engine edits."""
from __future__ import annotations

import functools
import json
from pathlib import Path
import sys
import threading
import time

import engine_speed_07_step_attribution as base


class Trace:
    def __init__(self):
        self.local = threading.local()
        self.lock = threading.Lock()
        self.next_id = 0
        self.records = []

    def worker(self, fn):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            with self.lock:
                self.next_id += 1
                number = self.next_id
            previous = getattr(self.local, "invocation", None)
            self.local.invocation = number
            self.local.stack = []
            try:
                return fn(*args, **kwargs)
            finally:
                self.local.invocation = previous
                self.local.stack = []
        return wrapped

    def wrap(self, label, fn, classify=None):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            invocation = getattr(self.local, "invocation", None)
            if invocation is None:
                return fn(*args, **kwargs)
            stack = self.local.stack
            frame = {"label": label, "child_wall": 0.0, "child_cpu": 0.0}
            parent = stack[-1]["label"] if stack else "worker"
            path = [x["label"] for x in stack] + [label]
            stack.append(frame)
            wall, cpu = time.perf_counter(), time.thread_time()
            outcome = "error"
            detail = None
            try:
                result = fn(*args, **kwargs)
                outcome = "ok"
                if classify is not None:
                    detail = classify(result)
                return result
            finally:
                elapsed, consumed = time.perf_counter()-wall, time.thread_time()-cpu
                stack.pop()
                if stack:
                    stack[-1]["child_wall"] += elapsed
                    stack[-1]["child_cpu"] += consumed
                row = {"invocation": invocation, "label": label, "parent": parent,
                       "path": path, "outcome": outcome, "detail": detail,
                       "wall_s": elapsed, "cpu_s": consumed,
                       "self_wall_s": max(0.0, elapsed-frame["child_wall"]),
                       "self_cpu_s": max(0.0, consumed-frame["child_cpu"])}
                with self.lock:
                    self.records.append(row)
        return wrapped


def self_test():
    trace = Trace()
    marker = object()
    error = ValueError("unchanged")
    leaf = trace.wrap("leaf", lambda: marker)
    def fail():
        raise error
    bad = trace.wrap("bad", fail)
    def top():
        assert leaf() is marker
        try:
            bad()
        except ValueError as exc:
            assert exc is error
        return marker
    parent = trace.wrap("parent", top)
    assert parent() is marker and not trace.records
    assert trace.worker(parent)() is marker
    rows = trace.records
    assert [r["label"] for r in rows] == ["leaf", "bad", "parent"]
    assert rows[1]["outcome"] == "error"
    assert rows[0]["path"] == ["parent", "leaf"]
    assert rows[2]["self_wall_s"] <= rows[2]["wall_s"]
    assert all(r["invocation"] == 1 for r in rows)
    print("PASS H2 nested attribution, exclusion outside worker, return and exception identity")


def main():
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        return
    root = Path(sys.argv[sys.argv.index("--root")+1])
    repo = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(repo / "src"), str(repo)]
    from beta_engine.application import native_full_simulation as native
    from beta_engine.application import full_simulation_tasks as tasks
    from beta_engine.application.calendar_tour_service import CalendarTourService as Tour
    trace = Trace()
    driver = native.NativeFullSimulationDriver
    targets = [
        (native, "native_context", "native_context", None),
        (driver, "_read_prepared_step", "read_prepared", lambda v: v.get("kind") if v else "fallback"),
        (driver, "_install_prepared_step", "install_prepared", lambda v: v.get("checkpoint") if v else "fallback"),
        (driver, "_simulate_full_path", "full_path", lambda v: v.get("checkpoint") if v else None),
        (driver, "_plan_step", "plan", lambda v: v[0]),
        (driver, "_install_calendar_step", "install_calendar", None),
        (Tour, "_context", "tour_context", None),
        (Tour, "_context_from_saved", "context_from_saved", None),
        (Tour, "_verify_installed", "verify_installed", None),
    ]
    for owner, name, label, classify in targets:
        setattr(owner, name, trace.wrap(label, getattr(owner, name), classify))
    tasks.FullSimulationTaskWorker._execute = trace.worker(tasks.FullSimulationTaskWorker._execute)
    base.main()
    report = json.loads((root / "report.json").read_text())
    for label, old in (("native_context", "native_context"), ("tour_context", "_context"),
                       ("read_prepared", "driver._read_prepared_step"),
                       ("full_path", "driver._simulate_full_path")):
        actual = sum(r["label"] == label for r in trace.records)
        expected = report["worker_calls"].get(old, 0)
        if actual != expected:
            raise RuntimeError(f"incomplete {label}: {actual} != {expected}")
    if trace.next_id != report["worker_invocations"]:
        raise RuntimeError("worker count mismatch")
    rows = sorted(trace.records, key=lambda x: (x["invocation"], x["path"]))
    result = {"source_tree": report["production_source_tree"],
              "worker_wall_s": report["worker_wall_seconds"],
              "worker_invocations": trace.next_id, "records": rows}
    (root / "context-attribution.json").write_text(json.dumps(result, indent=2))
    print("H2_CONTEXT " + json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
