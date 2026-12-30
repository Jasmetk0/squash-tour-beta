"""What the automatic archive readers decided and did while a Recovery scenario ran.

The number of constructed readers proves neither that work was done nor why it
was not: with no spare processor or memory the serial load is the right answer.
``observe`` records every decision, the answers that came from a child process,
and the ones the loading process found itself. ``capacity`` answers only the
questions "how many processors, how much memory", the decision stays real.
"""
from collections import Counter
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass, field
from unittest.mock import patch

from beta_engine.experiment_gen2 import inspection_budget, load_readers


@dataclass
class Observed:
    attempts: int = 0  # loads that asked for helpers
    pools: int = 0  # helpers started by such a load, never the check's own reader
    child_answers: int = 0
    parent_answers: int = 0
    left_alive: int = 0
    decisions: list = field(default_factory=list)

    @property
    def granted(self):
        return Counter(row["granted"] for row in self.decisions)

    def summary(self):
        return {"attempts": self.attempts, "pools": self.pools, "child_answers": self.child_answers,
                "parent_answers": self.parent_answers, "left_alive": self.left_alive,
                "granted": {str(n): count for n, count in self.granted.items()},
                "first_decision": self.decisions[0] if self.decisions else None}


@contextmanager
def capacity(*, cpus=None, free_mib=None):
    with ExitStack() as stack:
        if cpus is not None:
            stack.enter_context(patch.object(inspection_budget, "_cpu_budget", lambda: cpus))
        if free_mib is not None:
            stack.enter_context(patch.object(inspection_budget, "_available", lambda: free_mib * 2**20))
        yield


@contextmanager
def observe():
    seen, automatic = Observed(), set()
    readers = load_readers._LoadReaders
    children, started, answer, stop = load_readers._children, load_readers._started, readers.answer, readers.stop

    def decide():
        granted = children()
        available = inspection_budget._available()
        seen.decisions.append({
            "granted": granted, "cpus": inspection_budget._cpu_budget(),
            "free_mib": None if available is None else available // 2**20,
            "uncounted_helpers": len(inspection_budget.other_helpers()),
        })
        return granted

    def start(rt, editions):
        seen.attempts += 1
        found = started(rt, editions)
        if found is not None:
            seen.pools += 1
            automatic.add(id(found))
        return found

    def answered(self, digest, validate):
        future = self.futures.get(digest)
        result = answer(self, digest, validate)
        if id(self) in automatic:
            if result is not None and future is not None and future.done() and not future.cancelled():
                seen.child_answers += 1
            else:
                seen.parent_answers += 1
        return result

    def stopped(self):
        pool = self.pool
        processes = tuple((getattr(pool, "_processes", None) or {}).values()) if pool is not None else ()
        stop(self)
        seen.left_alive += sum(process.is_alive() for process in processes)

    with (patch.object(load_readers, "_children", decide), patch.object(load_readers, "_started", start),
          patch.object(readers, "answer", answered), patch.object(readers, "stop", stopped)):
        yield seen
