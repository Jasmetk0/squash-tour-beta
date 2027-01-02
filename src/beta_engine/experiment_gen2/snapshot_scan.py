"""Cooperative fallback for a single Admin reader on the SQLite owner thread."""

import asyncio
from contextvars import Context

from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer


def _steps(projection, pending):
    """Stop between event validations and projections, never within a domain call.

    Keep the same week boundary rule as the process reader, including consecutive
    week markers. Only compact projections survive the per-week replay scope.
    """
    rt = projection.runtime
    writer = configured_writer(rt.sink.store)
    while True:
        with history.sporting_scope(rt), history._closed_week(), active_writer(writer):
            week = []
            for digest in pending:
                event = history._event(rt, digest)
                yield True
                if event is None and week:
                    break
                if event is not None:
                    week.append(event)
            if not week:
                return
            direct = [e for e in week if not isinstance(e, history.GlobalSlot)]
            completed = history.completed_tournaments(week)
            yield True
            for tournament in (*direct, *completed):
                projection.add((tournament,), week)
                del tournament
                yield True
            del completed, direct, week


async def scan(projection, digests, check, *, require_boundary=False):
    """The owner can accept commands while reading, even without child processes.

    Neither the SQLite connection nor the changing runtime may move to another
    thread. Keep private replay/encoding ContextVars inside the generator and
    verify the read position every time the event loop returns control.
    """
    pending = iter(digests)
    if require_boundary:
        with history.sporting_scope(projection.runtime):
            if history._event(projection.runtime, next(pending)) is not None:
                return False
    scope = Context()
    steps = _steps(projection, pending)
    try:
        while scope.run(next, steps, False):
            await asyncio.sleep(0.001)
            check()
    finally:
        scope.run(steps.close)
    return True
