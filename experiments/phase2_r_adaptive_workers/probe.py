"""Counters for the isolated child. Do not retain matches or change order."""

from collections import Counter
import os
from contextlib import ExitStack
from time import perf_counter, perf_counter_ns
from unittest.mock import patch

from .cup import ms


class Probe(ExitStack):
    def __init__(self, profile=False):
        super().__init__()
        from beta_engine.experiment_gen2 import match_workers as mw

        self.mw = mw
        self.profile = profile
        self.launched, self.requests = {}, {}
        self.spawned = self.accepted = 0
        self.slots = []
        self.totals = Counter()
        self.scheduler_ms = 0.0
        self.begin()
        self.hook(mw._Child, "__init__", "launch_ms")
        self.hook(mw.MatchWorkers, "_result", "decode_ms")
        if profile:
            from beta_engine.domain.tournaments import calendar_global_slots

            self.hook(mw.MatchEngine, "simulate", "compute_ms")
            self.hook(mw._Child, "request", "send_ms")
            self.hook(mw._Child, "reply", "receive_ms")
            self.hook(mw.MatchWorkers, "_answering", "wait_ms")
            self.hook(mw.MatchWorkers, "_failed", "failure_ms")
            self.hook(calendar_global_slots, "_prepare_match_inputs", "input_ms")

    def hook(self, owner, name, key):
        original = getattr(owner, name)

        def timed(obj, *args, **kwargs):
            start = perf_counter()
            stamp = perf_counter_ns()
            if self.profile and key == "launch_ms":
                # Windows venv launcher and actual worker can have different PIDs.
                obj.r_index = self.spawned
                with patch.dict(os.environ, R_WORKER_INDEX=str(obj.r_index)):
                    result = original(obj, *args, **kwargs)
            else:
                result = original(obj, *args, **kwargs)
            self.times[key] += ms(start)
            self.times[key[:-3] + "_n"] += 1
            if key == "launch_ms":
                self.spawned += 1
                obj.r_launch = start
                if self.profile:
                    self.launched[obj.r_index] = stamp
            if key == "send_ms":
                self.requests.setdefault(obj.r_index, []).append(stamp)
            if key == "decode_ms":
                self.accepted += 1
            if key == "receive_ms" and result is None and not self.times["start_ms"]:
                self.times["start_ms"] = ms(obj.r_launch)
            return result

        self.enter_context(patch.object(owner, name, timed))

    def begin(self):
        self.times = Counter()
        if self.profile:
            self.times["cap"] = self.mw._count()
        self.before = self.accepted

    def finish(self, size, elapsed):
        workers = self.mw._WORKERS
        children = workers.children if workers else []
        self.totals.update(self.times)
        self.last = dict(
            elapsed,
            size=size,
            accepted=self.accepted - self.before,
            ready=sum(w.ready for w in children),
            **self.times,
        )
        self.last["ipc_ms"] = round(
            sum(self.times[k] for k in ("send_ms", "receive_ms", "decode_ms")), 4
        )
        self.last["parent_matches"] = size - self.last["accepted"]
        if self.last["accepted"] > size:
            raise ValueError("Too many accepted results")
        if size:
            self.slots.append(self.last)

    def report(self):
        return dict(
            spawned=self.spawned,
            accepted=self.accepted,
            slots=self.slots,
            scheduler_ms=self.scheduler_ms,
            compute_ms=self.totals["compute_ms"],
            phases=self.totals,
        )
