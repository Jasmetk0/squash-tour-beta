"""Reversible R3 overlay on the stock module in one dedicated, single-owner leg."""

from contextlib import contextmanager, ExitStack
from time import perf_counter
from unittest.mock import patch
import weakref

from beta_engine.experiment_gen2 import match_workers as mw, runtime_l5
from . import guard, policy
from .cup import ms
from .prepare import require


def _check(pool, task, reply, verify, codec, finished):
    guard.strict_reply(reply, codec)
    result = mw.MatchWorkers._result(pool, task, reply, verify, codec, finished)
    try:
        return guard.check_result(task, reply, result, verified=verify)
    except BaseException:
        pool.played -= 1
        raise


class CheckedPool(mw.MatchWorkers):
    _result = _check


class Controller:
    """One generation per owner/settings. Only the step owner resizes it."""

    def __init__(self, config, costs, probe):
        self.config = config
        self.costs = costs
        self.probe = probe
        self.generation = None
        self.failed = self.busy = False
        self.last = self.closed = None
        self.selection = None
        self.stock_active = mw.active_match_workers
        self.stock_begin = mw.begin
        self.diagnostics = []
        self.limit = 4
        require(config.queue in (1, 2), "queue outside stock limit")

    def close(self):
        if mw._WORKERS is not None:
            mw._WORKERS.close()
            mw._WORKERS = None
            self.closed = perf_counter()
        self.selection = None

    def maintain(self, rt):
        # Called at the same idle-step boundary as stock prepare, including
        # non-match commands. Never infer sporting work or start a child here.
        if self.busy or rt._replay:
            return
        tick = perf_counter()
        with mw._LOCK:
            if (
                self.generation is None
                or self.generation[0]() is not rt.store
                or self.generation[1] != guard.settings()
            ):
                self.close()
                self.generation = weakref.ref(rt.store), guard.settings()
                self.failed = False
                self.closed = self.last = None
            if not mw._mode() or (
                self.last is not None and ms(self.last) >= self.config.idle_ms
            ):
                self.close()
        self.probe.scheduler_ms += ms(tick)

    def select(self, rt, slot):
        if self.busy or rt._replay:
            return False
        self.maintain(rt)
        tick = perf_counter()
        with mw._LOCK:
            workers = mw._WORKERS
            children = workers.children if workers else []
            if workers and any(not ch.ready for ch in children):
                width = len(children)
                workers._greet()
                self.failed |= len(children) != width
            cap = min(self.limit, policy.engine_cap())
            x = policy.Inputs(
                len(slot.remaining),
                cap,
                live=len(children),
                ready=sum(child.ready for child in children),
                idle_ms=ms(self.last) if self.last else 0.0,
                since_close_ms=ms(self.closed) if self.closed else None,
                failed=self.failed,
            )
            decision = policy.decide(x, self.config, self.costs)
            self.probe.scheduler_ms += ms(tick)
            event = dict(
                cap=cap,
                matches=x.matches,
                ready=x.ready,
                reason=decision.reason,
                keep=decision.keep,
                use=decision.use,
                queue=decision.queue,
            )
            self.diagnostics.append(event)
            self.selection = None
            if not decision.keep:
                self.close()
                return False
            if not workers:
                try:
                    mw._OWNER = weakref.ref(rt.store)
                    mw._WORKERS = CheckedPool(decision.keep, guard.settings())
                except (
                    Exception
                ) as error:  # construction only, never result verification
                    self.failed = True
                    event.update(
                        reason="launch_failed", error=type(error).__name__, use=False
                    )
                    self.close()
                    return False
            elif len(children) > decision.keep:
                # Any in-flight work here belongs to a speculative Preview.
                # Never remove a helper from an executing turn.
                children.sort(key=lambda c: not c.ready)
                while len(children) > decision.keep:
                    children.pop().stop()
                workers._begun = None
            if decision.use:
                self.selection = (
                    weakref.ref(rt.store),
                    guard.settings(),
                    decision.keep,
                    weakref.ref(rt),
                )
                self.last = perf_counter()
                return True
            return False

    def preview(self, rt, slot):
        if any(
            profile.numeric_calibration_required
            for item in slot.remaining
            for profile in item.health.player_profiles
        ):
            self.selection = None
            return
        if self.select(rt, slot):
            self.stock_begin(rt, slot)

    @contextmanager
    def active(self, rt):
        chosen = self.selection
        if not rt._replay and chosen and chosen[3]() is rt:
            self.selection = None
        if (
            rt._replay
            or chosen is None
            or chosen[3]() is not rt
            or chosen[0]() is not rt.store
            or chosen[1] != guard.settings()
            or not mw._mode()
        ):
            yield False
            return
        tick = perf_counter()
        with mw._LOCK:
            pool = mw._WORKERS
            width = len(pool.children) if pool else 0
            self.failed |= width != chosen[2]
            # Cached Preview can be old. Before Execute, discard speculation
            # on loss or budget pressure, never an active result.
            allowed = min(self.limit, policy.engine_cap())
            expired = self.last is None or ms(self.last) >= self.config.idle_ms
            if self.failed or width > allowed or expired:
                reason = "loss" if self.failed else "expired" if expired else "budget"
                self.diagnostics[-1]["execute_refusal"] = reason
                self.close()
                width = 0
        self.probe.scheduler_ms += ms(tick)
        if not width:
            yield False
            return
        self.busy = True
        try:
            with self.stock_active(rt) as active:
                yield active
        finally:
            self.busy = False
            self.failed |= len(pool.children) < width
            self.last = perf_counter()

    @contextmanager
    def installed(self):
        require(mw._WORKERS is None and not self.busy, "nonempty process")
        with ExitStack() as stack:
            for owner, name, value in [
                (mw, "prepare", self.maintain),
                (mw, "begin", self.preview),
                (mw, "_settings", guard.settings),
                (mw, "QUEUE", self.config.queue),
                (mw, "active_match_workers", self.active),
                (runtime_l5, "active_match_workers", self.active),
            ]:
                stack.enter_context(patch.object(owner, name, value))
            try:
                yield self
            finally:
                with mw._LOCK:
                    self.close()
                    mw._OWNER = None
