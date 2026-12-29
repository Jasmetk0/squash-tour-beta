"""Opt-in: while a career is loaded, child processes validate the archived slots of past Finals.

Every load verifies each past Finals again. For its few direct-entry champions
that means a complete strict validation of nearly all slots of the season, about
80 % of the first open of a long career, one event after the other.

``SQUASH_GEN2_ARCHIVE_READERS=load``, together with ``SQUASH_GEN2_ARCHIVE_FACTS=1``,
hands these events of *all* past Finals to a few read-only processes when the
verification starts, while the loading process does everything else:

* The child reads the row, authenticates its text, builds the same strict model
  and checks its owner, exactly as the loading process would (archive_workers.py).
  It returns the match IDs and the digest of the stored bytes it has read.
* The loading process learns them as archive facts (archive_facts.py). It still
  decodes and validates each wanted match itself, with everything in its event
  except the other matches, which the child has validated.
* An event no child has started yet is validated by the loading process, so it
  never waits for work that it could do itself.
* A failure is no answer. The loading process then validates the event itself
  and reports the failure at the same place as without children. The same
  happens to all other events after a lost or stuck child.

The index only suggests what is worth reading ahead. A wrong suggestion costs
time, never correctness. A Replay never uses any of this.
"""

import logging
import multiprocessing
import os
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import contextmanager
from functools import partial

from beta_engine.experiment_gen2 import archive_workers
from beta_engine.experiment_gen2.archive_facts import archive_facts
from beta_engine.experiment_gen2.inspection_budget import (
    STALL_SECONDS,
    end_process,
    end_readers,
    end_with_parent,
    held_mib,
    helpers_stalled,
    other_helpers,
    reader_limit,
)
from beta_engine.experiment_gen2.l5store import L5Store

MAX_CHILDREN = 3
CHILD_MIB = 1280
PARENT_MIB = 2048  # what the loading process may still grow meanwhile
TREE_MIB = 8192

_source = _store = _scopes = None  # of a child


def _start(source):
    """In a child: one connection and one bounded set of Draw plans, as in a load."""
    global _source, _store, _scopes
    from beta_engine.domain.tournaments.inspection_inputs import saved_load_inputs
    from beta_engine.experiment_gen2.native_encoding import (
        active_writer,
        configured_writer,
    )

    end_with_parent()
    _source = source
    _store = L5Store.inspection_reader(source.path, source.run_id, source.identity)
    _scopes = saved_load_inputs(), active_writer(configured_writer(_store))  # until the process ends
    for scope in _scopes:
        scope.__enter__()


def _validated(digest):
    """In a child: ``(match IDs, digest of the stored bytes)`` of a valid event, otherwise None."""
    try:
        _store.read_trace = {}
        match_ids = archive_workers.validated_match_ids(_source, _store, digest)
        _store.assert_same_file()
        return match_ids, _store.read_trace[digest]
    except Exception:  # the loading process repeats this event and reports its failure
        return None


def _children():
    held = None if other_helpers() else held_mib()
    if held is None:
        return 0
    by_tree = (TREE_MIB - PARENT_MIB - held) // CHILD_MIB
    # The loading process works as well, so one processor stays free for it.
    return min(MAX_CHILDREN, by_tree, reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB) - 1)


def _unindexed_hints(rt, editions):
    """Portable omits the locator cache. Suggest work from segment keys only.

    A key identifies no particular event. Only the ordinary, complete
    validation of each individual event can supply an answer to the load.
    """
    from beta_engine.experiment_gen2.history_lookup import _read_segment, _segments

    seq = rt.closed["cp.events"]
    latest = {}
    for digest in _segments(rt.sink, seq):
        body = _read_segment(rt.sink, seq, digest)
        for key in body["keys"]:
            if not key.startswith("match:"):
                continue
            match = key.removeprefix("match:")
            edition, marker, suffix = match.rpartition(":main:R")
            if marker and edition in editions:
                number = suffix.partition("-")[0]
                if number.isascii() and number.isdecimal():
                    row = (int(number), match, digest)
                    if edition not in latest or row > latest[edition]:
                        latest[edition] = row
        del body
    hinted = {}
    for _, match, segment in latest.values():
        hinted.setdefault(segment, set()).add(match)
    return hinted


def _suggested(rt, facts, editions):
    """Unknown events up to the last match of these Editions, as ``{digest: segment}`` and what ends a segment."""
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    hinted = {}
    missing = set()
    for eid in editions:
        rows = rt.store.db.execute(
            "SELECT key, segment FROM l5_index WHERE kind='match' AND key>? AND key<?",
            (eid + ":main:R", eid + ":main:S")).fetchall()
        rounds = [(int(key.rsplit(":R", 1)[1].split("-", 1)[0]), key, segment) for key, segment in rows]
        if rounds:
            _, key, segment = max(rounds)  # the last round is the final
            hinted.setdefault(segment, set()).add(key)
        else:
            missing.add(eid)
    if (missing and not hinted
            and reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB) > 1
            and rt.store.db.execute("SELECT 1 FROM l5_index WHERE kind='match' LIMIT 1").fetchone() is None):
        hinted = _unindexed_hints(rt, missing)
    waiting = {}
    for segment in rt.closed["cp.events"].segments(rt.store):
        if segment in hinted:
            elements = rt.store.get_json(segment)["elements"]
            unproven = facts.unproven_events(rt, _event_model, elements, hinted[segment])
            waiting.update((digest, segment) for digest in elements if digest in unproven)
    return waiting, hinted


class _LoadReaders:
    def __init__(self, source, waiting, hinted, children):
        self.hinted, self.segments, self.futures = hinted, {}, {}
        self.order, self.own = list(waiting), {}
        self.pool = ProcessPoolExecutor(
            max_workers=children, mp_context=multiprocessing.get_context("spawn"),
            initializer=_start, initargs=(source,))
        try:
            for digest, segment in waiting.items():
                future = self.futures[digest] = self.pool.submit(_validated, digest)
                self.segments.setdefault(segment, []).append(future)
        except Exception as failure:  # resource limits can prevent a process or its thread
            self.lost(failure)
        except BaseException:
            self.stop()
            raise
        for segment, futures in self.segments.items():
            for future in futures:
                future.add_done_callback(partial(self._finished, segment))

    def _finished(self, segment, future):
        """After the last wanted match of a segment nobody needs its later events. In a thread of the pool."""
        if future.cancelled() or future.exception() is not None or type(future.result()) is not tuple:
            return
        self.hinted[segment].difference_update(future.result()[0])
        if not self.hinted[segment]:
            for later in self.segments[segment]:
                later.cancel()  # does nothing to what is finished or already with a child

    def answer(self, digest, validate):
        """What a child found out about an event, or None: then the caller validates it itself.

        While that child is busy, the caller uses ``validate`` on the events no
        child has begun, the last ones first.
        """
        if digest in self.own:
            return self.own.pop(digest)
        future = self.futures.pop(digest, None)
        if future is None or future.cancel():
            return None  # no child has begun, and none will
        try:
            while not future.done():
                if self._help(validate):
                    continue
                # Others may finish meanwhile, only silence of all of them is a stall.
                pending = {future, *(other for other in self.futures.values() if other.running())}
                if not wait(pending, timeout=STALL_SECONDS, return_when=FIRST_COMPLETED).done:
                    helpers_stalled()
                    raise TimeoutError("No answer")
            answer = future.result()
        except Exception as failure:
            self.lost(failure)
            return None
        if (type(answer) is not tuple or len(answer) != 2 or type(answer[0]) is not tuple
                or type(answer[1]) is not bytes):
            return None
        return answer

    def _help(self, validate):
        while self.order:
            digest = self.order.pop()
            future = self.futures.get(digest)
            if future is not None and not future.cancelled() and future.cancel():
                del self.futures[digest]
                try:
                    self.own[digest] = validate(digest)
                except Exception:  # raised where the caller needs this event
                    self.own[digest] = None
                return True
        return False

    def lost(self, failure):
        logging.getLogger(__name__).warning(
            "Gen II load readers stopped, continuing in this process: %s", type(failure).__name__)
        self.stop()

    def stop(self):
        pool, self.pool = self.pool, None
        self.futures.clear()
        self.order.clear()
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


def _started(rt, editions):
    facts = archive_facts(rt)
    if (os.environ.get("SQUASH_GEN2_ARCHIVE_READERS") != "load" or facts is None or facts.verify
            or type(rt.store) is not L5Store or rt.store.load_readers is not None or rt.pending
            # That switch finds the matches without validating the other events.
            or os.environ.get("SQUASH_GEN2_FINALS_DIRECT_EVENTS") == "1"):
        return None
    waiting, hinted = _suggested(rt, facts, editions())
    if len(waiting) < archive_workers.MIN_EVENTS:
        return None
    from beta_engine.experiment_gen2 import match_workers
    from beta_engine.experiment_gen2.finals_ahead import give_way

    give_way(rt.store)
    match_workers.release(rt.store)  # they start again at a later slot
    children = _children()
    if children < 1:
        return None
    source = archive_workers._Archive(rt.store.path, rt.run_id, rt.branch_id, rt.store.file_identity)
    return _LoadReaders(source, waiting, hinted, children)


@contextmanager
def load_readers(rt, editions):
    """Validate the archived slots of the Editions ``editions()`` ahead while the block verifies them."""
    readers = None
    try:
        readers = _started(rt, editions)
    except Exception as failure:  # only advance work, the block reads and checks the same history
        logging.getLogger(__name__).warning("Gen II load readers not started: %s", type(failure).__name__)
    if readers is None:
        yield
        return
    rt.store.load_readers = readers
    try:
        yield
    finally:
        rt.store.load_readers = None
        readers.stop()
