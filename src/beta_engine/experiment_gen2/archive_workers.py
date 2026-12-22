"""Strict validation of archived events in read-only child processes (opt-in).

A long career must validate many archived slots to find a few Finals matches.
Children open their own read-only connection, authenticate each text, build and
validate the same strict model and check its owner. They return only one kind
of statement: this event is valid and holds none of the wanted matches. The
parent reads every other event itself, so it never accepts foreign model data,
and every failure is raised by the ordinary serial path at the same position.
"""

import multiprocessing
import os
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import closing
from dataclasses import dataclass
from itertools import islice

from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.inspection_budget import reader_limit
from beta_engine.experiment_gen2.l5store import L5Store

# A child pays for its imports first. Few events are faster in the parent.
MIN_EVENTS = 24
CHUNK = 2
# One archived slot of a full field can hold over 100 MB of JSON, about 1.7 GiB
# as models. Two children keep a long career below the 8 GiB product limit.
MAX_CHILDREN = 2
CHILD_MIB = 2048


@dataclass(frozen=True)
class _Archive:
    path: str
    run_id: str
    branch_id: str
    identity: tuple


def _absent(source, digests, wanted):
    """For each digest: True only for a completely valid event without a wanted match."""
    from beta_engine.domain.tournaments.inspection_inputs import saved_load_inputs
    from beta_engine.experiment_gen2.native_encoding import (
        active_writer,
        configured_writer,
    )
    from beta_engine.experiment_gen2.runtime_l5 import _event_model, _Sink
    from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

    verdicts = []
    with closing(L5Store.inspection_reader(source.path, source.run_id, source.identity)) as store:
        sink = _Sink(store)
        with saved_load_inputs(), active_writer(configured_writer(store)):
            for digest in digests:
                try:
                    with paused_cyclic_gc():
                        accepted = history_lookup._accepted(
                            source, history_lookup.read(sink, digest), _event_model)
                        verdicts.append(all(m.match_id not in wanted for m in accepted))
                        del accepted
                except Exception:  # the parent repeats this event and reports its failure
                    verdicts.append(False)
        store.assert_same_file()
    return tuple(verdicts)


def _readers(rt, count, select_model):
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    if (os.environ.get("SQUASH_GEN2_ARCHIVE_READERS") != "1" or count < MIN_EVENTS
            or select_model is not _event_model or type(rt.store) is not L5Store):
        return 1
    return min(MAX_CHILDREN, reader_limit(worker_mib=CHILD_MIB))


def absent_events(rt, groups, select_model):
    """Return a function telling whether a child has proven one event irrelevant, or None.

    ``groups`` are ``(digests, wanted)`` pairs in reading order. ``wanted`` is
    the caller's live set: once it is empty, the rest of the group is not read.
    """
    count = sum(len(digests) for digests, _ in groups)
    readers = _readers(rt, count, select_model)
    if readers < 2:
        return None
    source = _Archive(rt.store.path, rt.run_id, rt.branch_id, rt.store.file_identity)
    return _Verdicts(source, groups, readers)


class _Verdicts:
    def __init__(self, source, groups, readers):
        self.source, self.readers = source, readers
        self.parts = self._parts(groups)
        self.waiting = deque()
        self.known = {}
        self.pool = None

    @staticmethod
    def _parts(groups):
        for group, (digests, wanted) in enumerate(groups):
            everything = frozenset(wanted)
            pending = iter(enumerate(digests))
            while wanted and (part := tuple(islice(pending, CHUNK))):
                yield group, wanted, part, everything

    def __enter__(self):
        try:
            self.pool = ProcessPoolExecutor(
                max_workers=self.readers, mp_context=multiprocessing.get_context("spawn"))
            self._fill()
        except (BrokenProcessPool, OSError):  # resource limits can prevent child creation
            self._stop()
        return self

    def __exit__(self, *_):
        self._stop()

    def _stop(self):
        pool, self.pool = self.pool, None
        self.waiting.clear()
        if pool is not None:
            pool.shutdown(wait=True, cancel_futures=True)

    def _fill(self):
        # One spare part per child keeps them busy and bounds speculative work.
        while len(self.waiting) < 2 * self.readers and (item := next(self.parts, None)):
            group, wanted, part, everything = item
            future = self.pool.submit(_absent, self.source, tuple(d for _, d in part), everything)
            self.waiting.append((group, wanted, part, future))

    def __call__(self, group, index):
        """True only after a child has validated exactly this event."""
        while self.pool is not None and (group, index) not in self.known:
            try:
                self._fill()
                if not self.waiting:
                    break
                owner, wanted, part, future = self.waiting.popleft()
                if not wanted:
                    future.cancel()
                    continue
                for (position, _), verdict in zip(part, future.result(), strict=True):
                    self.known[owner, position] = verdict is True
            except Exception:  # no verdict: the parent validates everything that is left
                self._stop()
        return self.known.pop((group, index), False)
