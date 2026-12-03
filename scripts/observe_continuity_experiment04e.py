"""04E: measure duplicate complete-payload hashes in one Tour operation.

Observer never substitutes a digest. A ContextVar is created only for inspect
or execute, reset on exit, and owns at most one candidate reference.
"""
from collections import Counter
from contextvars import ContextVar
import functools
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import threading
import time
from unittest.mock import patch


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    import pytest
    from beta_engine.application import calendar_native_tour_context as working
    from beta_engine.application import calendar_tour_save_projection as continuity
    from beta_engine.application.calendar_tour_service import CalendarTourService

    assert subprocess.check_output(["git", "rev-parse", "HEAD:src"], cwd=root,
                                   text=True).strip() == "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989"
    assert not subprocess.check_output(["git", "status", "--porcelain",
                                       "--untracked-files=no", "--", "src"], cwd=root, text=True).strip()
    os.environ["GITHUB_EVENT_NAME"] = "experiment04e_acceptance"
    os.environ["GLOBAL_SLOT_CALENDAR"] = "52"
    os.environ.pop("GLOBAL_SLOT_PREPARED_DATABASE", None)
    carrier = ContextVar("experiment04e_operation", default=None)
    phase = "setup"
    counts = {}
    lock = threading.Lock()
    times = {}

    def add(route, **values):
        with lock:
            bucket = counts.setdefault(phase, {}).setdefault(route, Counter())
            bucket.update(values)

    def wrap_operation(name, original):
        @functools.wraps(original)
        def wrapped(*args, **kwargs):
            token = carrier.set({"route": name, "last": None})
            try:
                return original(*args, **kwargs)
            finally:
                carrier.reset(token)
        return wrapped

    old_signature = working.working_proof_signature
    old_hash = continuity.canonical_hash
    old_projection = continuity.saved_inspection_value_fingerprint

    def signature(revision, payload):
        start = time.thread_time_ns()
        result = old_signature(revision, payload)
        elapsed = time.thread_time_ns() - start
        context = carrier.get()
        route = context["route"] if context is not None else "outside"
        add(route, working_calls=1, working_cpu_ns=elapsed)
        if context is not None:
            context["last"] = (payload, result[0], result[1])
        return result

    # Measure only the actual canonical_hash invocation, not eligibility SQL.
    active_projection = ContextVar("experiment04e_projection", default=None)

    def projection(session, payload, *, expected_head):
        context = carrier.get()
        route = context["route"] if context is not None else "outside"
        state = {"route": route, "payload": payload, "expected_head": expected_head,
                 "last": context["last"] if context is not None else None, "hashed": False}
        token = active_projection.set(state)
        try:
            result = old_projection(session, payload, expected_head=expected_head)
            assert state["hashed"] == (result is not None)
            add(route, projection_calls=1, eligible=int(result is not None))
            return result
        finally:
            active_projection.reset(token)

    def hash_payload(payload):
        start = time.thread_time_ns()
        result = old_hash(payload)
        elapsed = time.thread_time_ns() - start
        state = active_projection.get()
        assert state is not None and state["payload"] is payload
        state["hashed"] = True
        last = state["last"]
        same = last is not None and last[0] is payload and last[1] == state["expected_head"]
        equal = same and last[2] == result
        add(state["route"], hash_calls=1, hash_cpu_ns=elapsed,
            same_object_and_head=int(same), equal_duplicate=int(equal),
            changed_digest=int(same and not equal),
            duplicate_cpu_ns=elapsed if equal else 0)
        return result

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

    with (patch.object(working, "working_proof_signature", signature),
          patch.object(continuity, "canonical_hash", hash_payload),
          patch.object(continuity, "saved_inspection_value_fingerprint", projection),
          patch.object(CalendarTourService, "inspect", wrap_operation("inspect", CalendarTourService.inspect)),
          patch.object(CalendarTourService, "execute", wrap_operation("execute", CalendarTourService.execute))):
        status = pytest.main([
            "-q", "-s", "--maxfail=1",
            str(root / "tests/api/test_calendar_global_slots.py") +
            "::test_real_overlapping_slots_save_restart_and_points",
        ], plugins=[Plugin()])
    report = {"status": int(status), "phases": counts, "times_wall_cpu_s": times,
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()}
    print("EXPERIMENT04E_CONTINUITY_OBSERVATION " + json.dumps(report, sort_keys=True), flush=True)
    if status != 0:
        raise SystemExit(int(status))
    assert counts["call"]["inspect"]["hash_calls"] > 0
    assert counts["call"]["inspect"]["working_calls"] > 0


if __name__ == "__main__":
    main()
