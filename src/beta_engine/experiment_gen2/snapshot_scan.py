"""Cooperative fallback for a single Admin reader on the SQLite owner thread."""

import asyncio
from contextvars import Context
from functools import partial

from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer


def _steps(projection, pending):
    """Stop between event validations and projections, never within a domain call.

    Keep the same week boundary rule as the process reader, including consecutive
    week markers. Only compact projections survive the per-week replay scope.
    """
    rt = projection.runtime
    writer = configured_writer(rt.sink.store)
    while True:
        with history._closed_week(), active_writer(writer):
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


class SerialReader:
    """One suspended scan per Admin admission lock, on the SQLite owner thread."""

    def __init__(self):
        self._release = None

    def interrupt(self):
        # A confirmed writer should not make its own GC walk a suspended
        # week's players and rallies. Closing the generator also exits the
        # private verification scope. Never cancel the caller's asyncio task.
        if self._release is not None:
            release, self._release = self._release, None
            release()

    async def scan(self, projection, digests, check, *, require_boundary=False):
        digests = tuple(digests)
        while True:
            result = await self._attempt(projection, digests, check, require_boundary)
            if result is not None:
                return result
            # A rejected command can leave the exact same snapshot. Start
            # again from authenticated bytes under the existing reader lock.
            # Nothing projected by the interrupted attempt is evidence.
            projection.rows.clear()
            check()

    async def _attempt(self, projection, digests, check, require_boundary):
        if self._release is not None:
            raise G2ConflictError("Another serial Admin read is still active")
        pending = iter(digests)
        if require_boundary and history._event(projection.runtime, next(pending)) is not None:
            return False
        # Keep replay/encoding ContextVars private even when the owner closes
        # this suspended generator from a different request.
        scope = Context()
        steps = _steps(projection, pending)
        release = self._release = partial(scope.run, steps.close)
        try:
            while scope.run(next, steps, False):
                await asyncio.sleep(0.001)
                check()
                if self._release is not release:
                    return None
        finally:
            if self._release is release:
                self.interrupt()
        return True
