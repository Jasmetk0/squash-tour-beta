"""04G: observe actual physical graph costs without changing any proof."""
from collections import Counter
import functools
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import threading
import time
from contextlib import ExitStack
from unittest.mock import patch


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    import pytest
    from beta_engine.infrastructure.db import native_fork_runtime_state as runtime

    assert subprocess.check_output(["git", "rev-parse", "HEAD:src"], cwd=root,
                                   text=True).strip() == "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989"
    assert not subprocess.check_output(["git", "status", "--porcelain",
                                       "--untracked-files=no", "--", "src"], cwd=root, text=True).strip()
    os.environ["GITHUB_EVENT_NAME"] = "experiment04g_acceptance"
    os.environ["GLOBAL_SLOT_CALENDAR"] = "52"
    os.environ.pop("GLOBAL_SLOT_PREPARED_DATABASE", None)
    phase = "setup"
    counts = {"setup": Counter(), "call": Counter(), "teardown": Counter()}
    times = {}
    local = threading.local()
    lock = threading.Lock()
    original = runtime.actual_dependency_signature
    cache_original = runtime._physical_read_cache

    def observe_cache(session):
        result = cache_original(session)
        state = getattr(local, "state", None)
        if state is not None and not state["cache_seen"]:
            state["cache_seen"] = True
            if result is not None:
                # The actual cache object belongs to one unchanged snapshot.
                # Inspect the existing closure memo, no extra query or storage.
                state["same_root"] = state["key"] in result.get("dependency_closures", {})
                state["cache_available"] = True
        return result

    def measured(name, fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            state = getattr(local, "state", None)
            if state is None:
                return fn(*args, **kwargs)
            start = time.thread_time_ns()
            try:
                return fn(*args, **kwargs)
            finally:
                state["counts"][name + "_calls"] += 1
                state["counts"][name + "_cpu_ns"] += time.thread_time_ns() - start
        return wrapper

    @functools.wraps(original)
    def observe(session, revision, **kwargs):
        previous = getattr(local, "state", None)
        state = {"key": (revision.run_id, revision.revision_id),
                 "cache_seen": False, "cache_available": False,
                 "same_root": False, "counts": Counter()}
        local.state = state
        start = time.thread_time_ns()
        try:
            result = original(session, revision, **kwargs)
            elapsed = time.thread_time_ns() - start
            stats = state["counts"]
            stats["calls"] += 1
            stats["cpu_ns"] += elapsed
            stats["nodes"] += len(result[1])
            stats["max_nodes"] = len(result[1])
            if state["cache_available"]:
                stats["snapshot_calls"] += 1
            if state["same_root"]:
                stats["same_root_calls"] += 1
                stats["same_root_cpu_ns"] += elapsed
                stats["same_root_nodes"] += len(result[1])
            with lock:
                bucket = counts[phase]
                largest = max(bucket.get("max_nodes", 0), stats.pop("max_nodes"))
                bucket.update(stats)
                bucket["max_nodes"] = largest
            return result
        finally:
            local.state = previous

    class Plugin:
        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_setup(self, item):
            nonlocal phase
            phase = "setup"
            start = time.perf_counter(), time.process_time()
            yield
            times["setup"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_call(self, item):
            nonlocal phase
            phase = "call"
            start = time.perf_counter(), time.process_time()
            yield
            times["call"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_teardown(self, item, nextitem):
            nonlocal phase
            phase = "teardown"

    with ExitStack() as stack:
        stack.enter_context(patch.object(runtime, "_physical_read_cache", observe_cache))
        stack.enter_context(patch.object(runtime, "actual_dependency_signature", observe))
        for name in ("read_physical_row", "_physical_row_signature", "_dependency_references",
                     "_actual_branch_owner", "row_matches_model", "_materialized_row"):
            stack.enter_context(patch.object(runtime, name, measured(name, getattr(runtime, name))))
        status = pytest.main([
            "-q", "-s", "--maxfail=1",
            str(root / "tests/api/test_calendar_global_slots.py") +
            "::test_real_overlapping_slots_save_restart_and_points",
        ], plugins=[Plugin()])
    report = {"status": int(status), "phases": {k: dict(v) for k, v in counts.items()},
              "times_wall_cpu_s": times, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()}
    print("EXPERIMENT04G_DEPENDENCY_OBSERVATION " + json.dumps(report, sort_keys=True), flush=True)
    if status != 0:
        raise SystemExit(int(status))
    assert counts["call"]["calls"] > 0


if __name__ == "__main__":
    main()
