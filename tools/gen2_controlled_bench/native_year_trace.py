"""Private instrumented server for the generated native-year benchmark only."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from types import SimpleNamespace

_active = ContextVar("native_year_trace", default=None)


def clocks():
    return time.perf_counter_ns(), time.thread_time_ns()


class Trace:
    """Disjoint times: a nested measured stage is not also billed to its caller."""

    def __init__(self):
        self.stack = []
        self.counts = Counter()
        self.exclusive = defaultdict(lambda: [0, 0])

    @contextmanager
    def span(self, key):
        start = clocks()
        consumed_by_children = [0, 0]
        self.stack.append(consumed_by_children)
        try:
            yield
        finally:
            total = [end - begin for begin, end in zip(start, clocks(), strict=True)]
            self.stack.pop()
            self.counts[key] += 1
            for i, duration in enumerate(total):
                self.exclusive[key][i] += duration - consumed_by_children[i]
                if self.stack:
                    self.stack[-1][i] += duration

    def result(self):
        return {
            key: {"calls": self.counts[key], "exclusive_wall_ns": wall, "exclusive_thread_cpu_ns": cpu}
            for key, (wall, cpu) in sorted(self.exclusive.items())
        }


def measured(key, fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        trace = _active.get()
        if trace is None:
            return fn(*args, **kwargs)
        with trace.span(key):
            return fn(*args, **kwargs)
    return wrapped


class TraceCursor(sqlite3.Cursor):
    execute = measured("sqlite_execute", sqlite3.Cursor.execute)
    executemany = measured("sqlite_execute_many", sqlite3.Cursor.executemany)
    executescript = measured("sqlite_script", sqlite3.Cursor.executescript)
    fetchone = measured("sqlite_fetch_one", sqlite3.Cursor.fetchone)
    fetchmany = measured("sqlite_fetch_many", sqlite3.Cursor.fetchmany)
    fetchall = measured("sqlite_fetch_all", sqlite3.Cursor.fetchall)
    __next__ = measured("sqlite_cursor_step", sqlite3.Cursor.__next__)


class TraceConnection(sqlite3.Connection):
    def cursor(self):
        return super().cursor(factory=TraceCursor)

    def execute(self, *args, **kwargs):
        return self.cursor().execute(*args, **kwargs)

    def executemany(self, *args, **kwargs):
        return self.cursor().executemany(*args, **kwargs)

    def executescript(self, *args, **kwargs):
        return self.cursor().executescript(*args, **kwargs)

    commit = measured("sqlite_commit", sqlite3.Connection.commit)
    close = measured("sqlite_close", sqlite3.Connection.close)


def open_traced_connection(*args, **kwargs):
    return sqlite3.connect(*args, **kwargs, factory=TraceConnection)


open_traced_connection = measured("sqlite_connect", open_traced_connection)


def install():
    # Patch benchmark-process bindings only. Production canonical recipes,
    # strict validators, SQLite transaction arguments and RNG are untouched.
    from starlette.responses import JSONResponse

    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.domain.matches.match_engine import MatchEngine
    from beta_engine.experiment_gen2 import edition_inspection, l5store, runtime_l5

    l5store.sqlite3 = SimpleNamespace(connect=open_traced_connection)
    targets = (
        ("match_engine", MatchEngine, "simulate"),
        ("history_semantics", runtime_l5.L5Runtime, "_decode"),
        ("history_semantics", runtime_l5.L5Runtime, "replay_check"),
        ("history_semantics", runtime_l5.L5Runtime, "_close_history"),
        ("history_semantics", runtime_l5.L5Runtime, "_validate_tour"),
        ("history_semantics", l5store.L5Store, "authenticated_lineage"),
        ("history_projections", edition_inspection.EditionInspection, "attach"),
        ("history_event_validation", edition_inspection, "_decode_event"),
        ("ledger_canonical_serialization", runtime_l5.L5Runtime, "_canonical_text"),
        ("ledger_canonical_serialization", runtime_l5, "_official_bytes"),
        ("ledger_blob_compress_and_digest", l5store.L5Store, "put_blob"),
        ("ledger_blob_verify_and_inflate", l5store.L5Store, "_inflate"),
        ("http_projection", CalendarTourService, "_inspection_from_context"),
        ("http_json", JSONResponse, "render"),
    )
    for key, owner, name in targets:
        descriptor = vars(owner)[name]
        if isinstance(descriptor, (staticmethod, classmethod)):
            setattr(owner, name, type(descriptor)(measured(key, descriptor.__func__)))
        else:
            setattr(owner, name, measured(key, descriptor))


def run(database, port, run_id, branch_id, phase):
    usual = (database.name == "synthetic.sqlite" and database.parent.name.startswith("gen2-native-year-")
             and phase in {"play", "restart", *(f"play-{n}" for n in range(1, 6))})
    padded = (database.name == "career.sqlite" and database.parent.name.startswith("gen2-native-year-padded-")
              and phase in {"padded-qualifying", "padded-main", "padded-restart"})
    if database.is_symlink() or not (usual or padded):
        raise ValueError("The profiler only accepts its generated native-year fixture")
    database = database.resolve(strict=True)
    os.environ.update(SQUASH_ENGINE_MODE="gen2", SQUASH_GEN2_DATABASE=str(database),
                      SQUASH_GEN2_RUN_ID=run_id, SQUASH_GEN2_BRANCH_ID=branch_id)
    import uvicorn

    from beta_engine.main import app

    install()
    prefix = f"/admin/runs/{run_id}/branches/{branch_id}/calendar-tour"
    with (database.parent / f"year-trace-{phase}.jsonl").open("x", encoding="utf-8", buffering=1) as output:
        async def traced(scope, receive, send):
            if scope["type"] != "http" or not scope["path"].startswith(prefix):
                await app(scope, receive, send)
                return
            trace = Trace()
            token = _active.set(trace)
            before = app.state.gen2.counters.as_dict()
            received, status, response_bytes = [], None, 0

            async def wrapped_receive():
                event = await receive()
                if event["type"] == "http.request":
                    received.append(event.get("body", b""))
                return event

            async def wrapped_send(event):
                nonlocal status, response_bytes
                if event["type"] == "http.response.start":
                    status = event["status"]
                elif event["type"] == "http.response.body":
                    response_bytes += len(event.get("body", b""))
                await send(event)

            try:
                with trace.span("unattributed_server_request"):
                    await app(scope, wrapped_receive, wrapped_send)
                after = app.state.gen2.counters.as_dict()
                # Record only action names, lengths and counters, not request payloads.
                body = json.loads(b"".join(received)) if received and any(received) else {}
                action = body.get("action") or body.get("command", {}).get("action")
                print(json.dumps({"path": scope["path"].removeprefix(prefix), "method": scope["method"],
                                      "action": action, "status": status, "response_bytes": response_bytes,
                                      "exclusive_stages": trace.result(),
                                      "ledger_counters": {k: after[k]-before[k] for k in before}}), file=output)
            finally:
                _active.reset(token)

        uvicorn.run(traced, host="127.0.0.1", port=port, workers=1, lifespan="on")


if __name__ == "__main__":
    mode, path, port, run_id, branch_id, phase = sys.argv[1:]
    if mode != "serve":
        raise SystemExit("Trace is an isolated generated server")
    run(Path(path), int(port), run_id, branch_id, phase)
