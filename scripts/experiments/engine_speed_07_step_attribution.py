"""Measure native worker receipt verification by call site, using the existing real harness.

Diagnostic only; no runtime/CI changes. Prepare input with the unmodified harness.
The --self-test mode requires only the standard library and tests the wrapper,
not the native engine. Normal execution requires a complete repository checkout.
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import sys
import threading
import time
from collections import defaultdict


class Attribution:
    def __init__(self, module_name):
        self.module_name = module_name
        self.records = []
        self.lock = threading.Lock()

    def wrap(self, original):
        @functools.wraps(original)
        def measured(payload, ctx):
            # The existing profiler inserts a wrapper between this wrapper and
            # the real caller. Identify the first actual native module frame.
            frame = sys._getframe(1)
            while frame is not None and frame.f_globals.get("__name__") != self.module_name:
                frame = frame.f_back
            caller = frame.f_code.co_name if frame is not None else "external"
            del frame
            children = len(payload["children"])
            wall, cpu = time.perf_counter(), time.thread_time()
            succeeded = False
            try:
                result = original(payload, ctx)
                succeeded = True
                return result
            finally:
                record = {"caller": caller, "children": children, "ok": succeeded,
                          "wall_s": time.perf_counter()-wall,
                          "thread_cpu_s": time.thread_time()-cpu}
                with self.lock:
                    self.records.append(record)
        return measured

    def summarize(self):
        groups = defaultdict(lambda: {"calls": 0, "failures": 0, "children_examined": 0,
                                     "wall_s": 0.0, "thread_cpu_s": 0.0})
        for record in self.records:
            group = groups[record["caller"]]
            group["calls"] += 1
            group["failures"] += not record["ok"]
            group["children_examined"] += record["children"]
            group["wall_s"] += record["wall_s"]
            group["thread_cpu_s"] += record["thread_cpu_s"]
        return dict(groups)


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def self_test():
    # The wrapper must preserve return values, exception identity, call counts
    # and the original arguments. Nested wrappers must not obscure the caller.
    tracker = Attribution(__name__)
    marker, err = object(), ValueError("bad receipt")
    payload = {"children": [1, 2, 3]}
    ctx = {"state": marker}
    def original(p, c):
        assert p is payload and c is ctx
        if len(p["children"]) == 2:
            raise err
        return marker
    measured = tracker.wrap(original)
    ns = {"__name__": "external_profiler", "measured": measured}
    exec("def outer(p, c): return measured(p, c)", ns)
    def _plan_step():
        return ns["outer"](payload, ctx)
    def _install_prepared_step():
        return ns["outer"](payload, ctx)
    assert _plan_step() is marker
    payload["children"].pop()
    try:
        _install_prepared_step()
    except ValueError as exc:
        assert exc is err
    else:
        raise AssertionError("exception lost")
    groups = tracker.summarize()
    assert groups["_plan_step"]["calls"] == 1
    assert groups["_plan_step"]["children_examined"] == 3
    assert groups["_plan_step"]["failures"] == 0
    assert groups["_install_prepared_step"]["calls"] == 1
    assert groups["_install_prepared_step"]["children_examined"] == 2
    assert groups["_install_prepared_step"]["failures"] == 1
    assert all(r["wall_s"] >= 0 and r["thread_cpu_s"] >= 0 for r in tracker.records)
    print("PASS: call site, count, argument/return identity, exception identity, timing")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--clock", choices=("global", "short"), default="global")
    parser.add_argument("--label", default="exp07-attribution")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if args.root is None or args.input is None or args.root.exists():
        parser.error("--input and a fresh --root are required")
    repo = Path(__file__).resolve().parents[2]
    input_db = args.input / "start.db"
    input_meta = args.input / "input.json"
    initial = {p.name: digest(p) for p in (input_db, input_meta)}
    if Path(str(input_db) + "-wal").exists() and Path(str(input_db) + "-wal").stat().st_size:
        raise RuntimeError("Checkpoint the closed fixture before profiling")
    sys.path[:0] = [str(repo / "src"), str(repo)]
    from beta_engine.application import native_full_simulation as native
    tracker = Attribution(native.__name__)
    original = native.authenticate_children
    native.authenticate_children = tracker.wrap(original)
    script = repo / "scripts/profile_native_full_simulation_step.py"
    previous_argv = sys.argv
    try:
        # The existing helper opens its source with sqlite3.connect, not in
        # read-only mode. WAL recovery/checkpointing can change physical bytes
        # even without a sporting write. Give it only a disposable exact copy.
        with tempfile.TemporaryDirectory(prefix="exp07-input-") as directory:
            scratch = Path(directory)
            for source in (input_db, input_meta):
                shutil.copyfile(source, scratch / source.name)
            if {p.name: digest(p) for p in scratch.iterdir()} != initial:
                raise RuntimeError("Fixture copy differs from immutable input")
            sys.argv = [str(script), "--root", str(args.root), "--input", str(scratch),
                        "--clock", args.clock, "--label", args.label]
            runpy.run_path(str(script), run_name="__main__")
    finally:
        native.authenticate_children = original
        sys.argv = previous_argv
    final = {p.name: digest(p) for p in (input_db, input_meta)}
    if final != initial:
        raise RuntimeError("immutable input was changed")
    report = json.loads((args.root / "report.json").read_text())
    if not report["passed"] or report["uncommitted_source_changes"]:
        raise RuntimeError("invalid underlying engine evidence")
    groups = tracker.summarize()
    worker_calls = report["worker_calls"].get("authenticate_children", 0)
    other_calls = report["other_threads"]["calls"].get("authenticate_children", 0)
    if len(tracker.records) != worker_calls + other_calls or not tracker.records:
        raise RuntimeError("attribution incomplete")
    if not any(r["caller"] == "_plan_step" for r in tracker.records):
        raise RuntimeError("native planning not observed")
    output = {"clock": args.clock, "input_sha256": initial,
              "production_source_tree": report["production_source_tree"],
              "worker_wall_s": report["worker_wall_seconds"],
              "worker_thread_cpu_s": report["worker_thread_cpu_seconds"],
              "worker_auth_wall_s_inclusive": report["worker_seconds"].get("authenticate_children", 0),
              "worker_auth_calls": worker_calls, "other_auth_calls": other_calls,
              "all_threads_by_caller": groups, "records": tracker.records,
              "history": report["history"]}
    # Nested/inclusive wall times are not additive. Caller groups cover all
    # threads; use the existing worker-only inclusive number for worker share.
    output["worker_auth_wall_fraction"] = (
        output["worker_auth_wall_s_inclusive"] / output["worker_wall_s"]
        if output["worker_wall_s"] else None)
    (args.root / "receipt-attribution.json").write_text(json.dumps(output, indent=2))
    print(json.dumps({k: v for k, v in output.items() if k not in {"records", "history"}}, indent=2))


if __name__ == "__main__":
    main()
