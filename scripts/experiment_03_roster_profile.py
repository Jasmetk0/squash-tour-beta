"""Observe exact v13 roster reconstruction on one authenticated stage.

Execute from the unmodified baseline checkout; no engine source changes,
no cache, no bypass of earlier events. Timing is diagnostic only.
"""
import json
from pathlib import Path
import sys
import time
import weakref
from collections import defaultdict

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.domain.replay_scope import active_memo
from beta_engine.domain.tournaments import calendar_global_slots as slots
from scripts import profile_native_week_transition as driver


def main():
    root = Path.cwd().resolve()
    assert Path(slots.__file__).resolve().is_relative_to(root / "src")
    assert Path(driver.__file__).resolve().is_relative_to(root / "scripts")
    cls = slots.GlobalCompetitionCheckpoint
    original = cls.players
    assert isinstance(original, property)
    prepare = CalendarTourService._prepare_from_context
    phase = "context"
    seen = defaultdict(dict)
    counts = defaultdict(lambda: defaultdict(int))
    callers = defaultdict(lambda: defaultdict(int))
    depth = 0

    def observed(self):
        nonlocal depth
        # The global property can reach a nested root. Count only the outer
        # call's inclusive cost, never charge nested projection twice.
        if depth:
            return original.fget(self)
        frame = sys._getframe(1)
        filename = Path(frame.f_code.co_filename)
        if filename.is_absolute() and filename.is_relative_to(root):
            filename = filename.relative_to(root)
        caller = f"{filename}:{frame.f_code.co_name}:{frame.f_lineno}"
        del frame
        exact = type(self) is cls
        in_scope = active_memo() is not None
        stats = counts[phase]
        by_caller = callers[(phase, caller)]
        prior = seen[phase].get(id(self))
        repeated = prior is not None and prior() is self
        # Weak reference: instrumentation must not retain old checkpoints.
        seen[phase][id(self)] = weakref.ref(self)
        depth += 1
        cpu = time.thread_time_ns()
        wall = time.perf_counter_ns()
        try:
            result = original.fget(self)
        finally:
            wall_ns = time.perf_counter_ns() - wall
            cpu_ns = time.thread_time_ns() - cpu
            depth -= 1
        for row in (stats, by_caller):
            row["calls"] += 1
            row["cpu_ns"] += cpu_ns
            row["wall_ns"] += wall_ns
            row["events_visited"] += len(self.events)
            row["max_events"] = max(row["max_events"], len(self.events))
            row["max_players"] = max(row["max_players"], len(result))
            row["exact_v13_calls"] += exact
            row["in_replay_scope_calls"] += in_scope
            if repeated:
                row["same_identity_repeat_calls"] += 1
                row["same_identity_repeat_cpu_ns"] += cpu_ns
                row["same_identity_repeat_events"] += len(self.events)
        return result

    def observed_prepare(self, *args, **kwargs):
        nonlocal phase
        old = phase
        phase = "prepare"
        try:
            return prepare(self, *args, **kwargs)
        finally:
            phase = old

    cls.players = property(observed, doc=original.__doc__)
    CalendarTourService._prepare_from_context = observed_prepare
    try:
        driver.main(["stage", *sys.argv[1:]])
    finally:
        cls.players = original
        CalendarTourService._prepare_from_context = prepare
    rows = [{"phase": p, "caller": c, **dict(v)}
            for (p, c), v in sorted(callers.items())]
    print("EXPERIMENT03_ROSTER_PROFILE " + json.dumps({
        "counts": {p: dict(v) for p, v in counts.items()},
        "callers": rows,
        "method": "inclusive outermost v13 getter, weakref identity within phase",
    }, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
