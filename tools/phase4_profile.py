"""Separate server phases on a real HTTP read without changing production code."""
import cProfile
import functools
import json
import pstats
import sys
import time
from collections import Counter
from pathlib import Path

from tools.gen2_fax_w2 import request, serve, source_identity
from tools.gen2_fax_regular import ROOT, SOURCE, STORE, canonical_hash


def server():
    import fastapi.routing
    import starlette.responses
    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.experiment_gen2 import edition_inspection as ei
    from beta_engine.experiment_gen2 import internal
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    stats = Counter()
    calls = Counter()

    def measure(obj, name, key):
        method = getattr(obj, name)

        @functools.wraps(method)
        def timed(*args, **kwargs):
            start = time.perf_counter()
            try:
                return method(*args, **kwargs)
            finally:
                stats[key] += time.perf_counter() - start
                calls[key] += 1
        setattr(obj, name, timed)

    measure(L5Store, "__init__", "store")
    measure(L5Runtime, "open", "runtime")
    measure(ei, "_directory", "directories")
    measure(ei, "_read", "blobs")
    measure(ei, "_event", "event-incl-blob")
    measure(ei, "completed_tournaments", "completed")
    measure(ei, "project_edition", "project")
    measure(ei, "append_contributions", "contributions")
    measure(ei.EditionInspection, "_combine", "combine")
    measure(ei.EditionInspection, "_refresh", "refresh")
    measure(CalendarTourService, "_inspection_from_context", "live")
    measure(starlette.responses.JSONResponse, "render", "render")
    serialize = fastapi.routing.serialize_response

    @functools.wraps(serialize)
    async def report(*args, **kwargs):
        now = time.perf_counter()
        try:
            return await serialize(*args, **kwargs)
        finally:
            stats["serialize"] += time.perf_counter() - now
            print("PHASE4_TIMES", json.dumps([stats, calls]), flush=True)
            stats.clear()
            calls.clear()

    fastapi.routing.serialize_response = report
    original = ei.EditionInspection.attach

    @functools.wraps(original)
    def profile(*args, **kwargs):
        if not sys.flags.optimize and Path("fax-verification/enable-profile").is_file():
            Path("fax-verification/enable-profile").unlink()
            trace = cProfile.Profile()
            try:
                return trace.runcall(original, *args, **kwargs)
            finally:
                data = pstats.Stats(trace).strip_dirs()
                data.sort_stats("cumulative").print_stats(55)
                data.sort_stats("tottime").print_stats(22)
        return original(*args, **kwargs)
    ei.EditionInspection.attach = profile
    internal.main()


def client():
    import subprocess
    run, branch, _, _ = source_identity(SOURCE, "v5")
    popen = subprocess.Popen

    def instrument(cmd, *args, **kwargs):
        assert cmd[1:3] == ["-m", "beta_engine.experiment_gen2.internal"]
        return popen([cmd[0], __file__, *cmd[3:]], *args, **kwargs)

    subprocess.Popen = instrument
    for trace in (False, True):
        if trace:
            (ROOT / "enable-profile").touch()
        start = time.perf_counter()
        with serve(STORE, run, branch) as url:
            ready = time.perf_counter()
            first = request(url + "/calendar-tour", 200)
            after = time.perf_counter()
            second = request(url + "/calendar-tour", 200)
            warm = time.perf_counter() - after
            assert first == second and first["saved"]
            print("PHASE4_HTTP", json.dumps(dict(trace=trace, startup=ready-start, cold=after-ready,
                  warm=warm, view=canonical_hash(first), editions=len(first["edition_evidence"]),
                  players=len(first["players"]))), flush=True)


if __name__ == "__main__":
    server() if len(sys.argv) > 1 else client()
