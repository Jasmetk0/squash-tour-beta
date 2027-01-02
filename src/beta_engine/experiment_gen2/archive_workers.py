"""Strict validation of archived events in read-only child processes (opt-in).

A long career must validate many archived slots to find a few Finals matches.
Children open their own read-only connection, authenticate each text, validate
it with the same strict models and check its owner. They return only the IDs of
the matches of a valid event. The parent skips an event without a wanted match
and reads every other event itself, so it never accepts foreign model data, and
every failure is raised by the ordinary serial path at the same position.
"""

import logging
import multiprocessing
import os
from collections import deque
from concurrent.futures import ProcessPoolExecutor, wait
from contextlib import closing
from dataclasses import dataclass

from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.experiment_gen2 import history_lookup, slot_parts
from beta_engine.experiment_gen2.inspection_budget import (
    STALL_SECONDS,
    end_process,
    end_readers,
    end_with_parent,
    helpers_stalled,
    reader_limit,
)
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.match_rng import active_match_rng, current_stream

# A child pays for its imports first. Few events are faster in the parent.
MIN_EVENTS = 24
MAX_CHILDREN = 2
# A child validates one match after the other (slot_parts.py) and held at most 430 MiB
# in ten FAX seasons. The rest is a margin. It never validates a slot with matches as a whole,
# which needs up to 950 MiB: the parent does that, and reports what is wrong with the slot.
CHILD_MIB = 640
# Meanwhile the parent can hold a complete slot, plus its texts.
PARENT_MIB = 2560


@dataclass(frozen=True)
class _Archive:
    path: str
    run_id: str
    branch_id: str
    identity: tuple
    stream: object = None  # the sporting stream whose arithmetic the career was played with


def archive_of(rt, run_id=None, branch_id=None):
    """What a child needs to validate the events of a career exactly like this process."""
    stream = current_stream() or world_stream(getattr(rt, "world", None))
    return _Archive(rt.store.path, run_id or rt.run_id, branch_id or rt.branch_id, rt.store.file_identity, stream)


def validated_match_ids(source, store, digest):
    """Authenticate, strictly decode and owner-check one event. Raises what is wrong with it."""
    return validated_event(source, store, digest)[0]


def validated_event(source, store, digest):
    """``(match IDs, Editions it is about)`` of one event after the same checks."""
    from beta_engine.experiment_gen2.runtime_l5 import _event_model, _Sink
    from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

    with paused_cyclic_gc():
        text = history_lookup.read(_Sink(store), digest)
        match_ids = slot_parts.match_ids(source, text, _event_model)
        if match_ids is None:  # no slot with matches, or not decided in parts
            if text.startswith(history_lookup._ACCEPTED + history_lookup._MATCH_START):
                raise G2IntegrityError("The parent validates this slot as a whole")
            accepted = history_lookup._accepted(source, text, _event_model)
            match_ids = tuple(match.match_id for match in accepted)
            del accepted
    return match_ids, history_lookup.named_editions(text)


def _match_ids(source, digest):
    """The match IDs of a completely valid event of this Branch, otherwise None."""
    row = validated_row(source, digest)
    return None if row is None else row[0]


def validated_row(source, digest):
    """``(match IDs, digest of the stored bytes)`` of a completely valid event, otherwise None."""
    from beta_engine.domain.tournaments.inspection_inputs import saved_load_inputs
    from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer

    with closing(L5Store.inspection_reader(source.path, source.run_id, source.identity)) as store:
        store.read_trace = {}
        try:
            with (saved_load_inputs(), active_writer(configured_writer(store)),
                  active_match_rng(stream=source.stream)):
                match_ids = validated_match_ids(source, store, digest)
        except Exception:  # the parent repeats this event and reports its failure
            return None
        store.assert_same_file()
        return match_ids, store.read_trace[digest]


def _readers(rt, count, select_model):
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    if (rt._replay or rt.store.read_trace is not None or os.environ.get("SQUASH_GEN2_ARCHIVE_READERS") != "1" or count < MIN_EVENTS
            or select_model is not _event_model or type(rt.store) is not L5Store):
        return 1
    from beta_engine.experiment_gen2 import match_workers
    from beta_engine.experiment_gen2.finals_ahead import give_way

    give_way(rt.store)
    match_workers.release(rt.store)  # they start again at a later slot
    return min(MAX_CHILDREN, reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB))


def absent_events(rt, groups, select_model):
    """Return a function giving the match IDs of an event a child has proven irrelevant, or None.

    ``groups`` are ``(digests, wanted)`` pairs in reading order. ``wanted`` is
    the caller's live set: once it is empty, the rest of the group is not read.
    A digest replaced by None is an event for which the caller asks no answer.
    """
    count = sum(digest is not None for digests, _ in groups for digest in digests)
    readers = _readers(rt, count, select_model)
    if readers < 2:
        return None
    source = archive_of(rt)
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
            for index, digest in enumerate(digests):
                if not wanted:
                    break
                if digest is not None:
                    yield group, wanted, index, digest

    def __enter__(self):
        try:
            self.pool = ProcessPoolExecutor(
                max_workers=self.readers, mp_context=multiprocessing.get_context("spawn"),
                initializer=end_with_parent)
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
        end_readers(pool)  # their answers are not needed any more
        try:
            pool.shutdown(wait=True, cancel_futures=True)
        except RuntimeError:
            # Its manager thread never started, so nothing else ends the children.
            for child in children:
                end_process(child)

    def _lost(self, failure):
        logging.getLogger(__name__).warning(
            "Gen II archive readers stopped, continuing in this process: %s", type(failure).__name__)
        self._stop()

    def _fill(self):
        # A started event cannot be cancelled, so keep only one spare event waiting.
        while len(self.waiting) <= self.readers and (item := next(self.parts, None)):
            group, wanted, index, digest = item
            future = self.pool.submit(_match_ids, self.source, digest)
            self.waiting.append((group, wanted, index, future))

    def __call__(self, group, index):
        """Match IDs, only after a child has validated exactly this event without a wanted match."""
        while self.pool is not None and (group, index) not in self.known:
            try:
                self._fill()
                if not self.waiting:
                    break
                owner, wanted, position, future = self.waiting.popleft()
                if not wanted:
                    future.cancel()
                    continue
                if not wait((future,), timeout=STALL_SECONDS).done:
                    helpers_stalled()
                    raise TimeoutError("No answer")
                match_ids = future.result()
                if type(match_ids) is not tuple or not wanted.isdisjoint(match_ids):
                    match_ids = None
                self.known[owner, position] = match_ids
            except Exception as failure:  # the parent validates everything that is left
                self._lost(failure)
        return self.known.pop((group, index), None)
