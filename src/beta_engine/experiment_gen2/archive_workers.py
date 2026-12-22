"""Strict validation of archived events in read-only child processes (opt-in).

A long career must validate many archived slots to find a few Finals matches.
Children open their own read-only connection, authenticate each text, build and
validate the same strict model and check its owner. They return only one kind
of statement: this event is valid and holds none of the wanted matches. The
parent reads every other event itself, so it never accepts foreign model data,
and every failure is raised by the ordinary serial path at the same position.
"""

import logging
import multiprocessing
import os
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from dataclasses import dataclass

from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.inspection_budget import reader_limit
from beta_engine.experiment_gen2.l5store import L5Store

# A child pays for its imports first. Few events are faster in the parent.
MIN_EVENTS = 24
# One archived slot of a full field can hold over 100 MB of JSON, about 1.7 GiB
# as models. Two children keep a long career below the 8 GiB product limit.
MAX_CHILDREN = 2
CHILD_MIB = 2048
# Meanwhile the parent can hold such a slot as well, plus its texts.
PARENT_MIB = 2560


@dataclass(frozen=True)
class _Archive:
    path: str
    run_id: str
    branch_id: str
    identity: tuple


def _absent(source, digest, wanted):
    """True only for a completely valid event of this Branch without a wanted match."""
    from beta_engine.domain.tournaments.inspection_inputs import saved_load_inputs
    from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
    from beta_engine.experiment_gen2.runtime_l5 import _event_model, _Sink
    from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

    with closing(L5Store.inspection_reader(source.path, source.run_id, source.identity)) as store:
        try:
            with saved_load_inputs(), active_writer(configured_writer(store)), paused_cyclic_gc():
                accepted = history_lookup._accepted(
                    source, history_lookup.read(_Sink(store), digest), _event_model)
                absent = all(match.match_id not in wanted for match in accepted)
                del accepted
        except Exception:  # the parent repeats this event and reports its failure
            return False
        store.assert_same_file()
    return absent


def _readers(rt, count, select_model):
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    if (os.environ.get("SQUASH_GEN2_ARCHIVE_READERS") != "1" or count < MIN_EVENTS
            or select_model is not _event_model or type(rt.store) is not L5Store):
        return 1
    return min(MAX_CHILDREN, reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB))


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
            for index, digest in enumerate(digests):
                if not wanted:
                    break
                yield group, wanted, index, digest, everything

    def __enter__(self):
        try:
            self.pool = ProcessPoolExecutor(
                max_workers=self.readers, mp_context=multiprocessing.get_context("spawn"))
            self._fill()
        except Exception as failure:  # resource limits can prevent a process or its thread
            self._lost(failure)
        except BaseException:
            self._stop()
            raise
        return self

    def __exit__(self, *_):
        self._stop()

    def _stop(self):
        pool, self.pool = self.pool, None
        self.waiting.clear()
        if pool is None:
            return
        children = tuple((getattr(pool, "_processes", None) or {}).values())
        try:
            pool.shutdown(wait=True, cancel_futures=True)
        except RuntimeError:
            # Its manager thread never started, so nothing else ends the children.
            for child in children:
                child.terminate()
                child.join()

    def _lost(self, failure):
        logging.getLogger(__name__).warning(
            "Gen II archive readers stopped, continuing in this process: %s", type(failure).__name__)
        self._stop()

    def _fill(self):
        # A started event cannot be cancelled, so keep only one spare event waiting.
        while len(self.waiting) <= self.readers and (item := next(self.parts, None)):
            group, wanted, index, digest, everything = item
            future = self.pool.submit(_absent, self.source, digest, everything)
            self.waiting.append((group, wanted, index, future))

    def __call__(self, group, index):
        """True only after a child has validated exactly this event."""
        while self.pool is not None and (group, index) not in self.known:
            try:
                self._fill()
                if not self.waiting:
                    break
                owner, wanted, position, future = self.waiting.popleft()
                if not wanted:
                    future.cancel()
                    continue
                self.known[owner, position] = future.result() is True
            except Exception as failure:  # the parent validates everything that is left
                self._lost(failure)
        return self.known.pop((group, index), False)
