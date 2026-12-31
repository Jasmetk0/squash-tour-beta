"""Opt-in: while an older position is verified, child processes check its closed player weeks.

A Restore or a Fork checks the complete history of Lifecycle and Health states up
to its target. The first time that is a strict parse of two states for each week,
one week after the other in one process, while it also waits behind the check of
all past Finals. After ten seasons it was 21 of 52 seconds.

``SQUASH_GEN2_ARCHIVE_READERS=load``, where head proofs belong to one process
(``verified_heads.only_in_process``), hands these weeks to a few read-only
processes as soon as the verification starts:

* A child checks some weeks in a row with ``k27.check_weeks``, the same function
  and the same rules as this process: canonical bytes, owner, links to the week
  before, roster and natural Health carry. It returns only who was born when.
* ``k27.audit_history`` compares every digest a child was given with those of the
  position it audits, and uses an answer only for exactly these. It reads and
  authenticates every body again, so later damage is found as before, parses the
  last two weeks itself and does every final comparison itself.
* Weeks no child has begun are checked by this process, so it never waits for
  work that it could do itself.
* A failure is no answer. This process then checks the same weeks itself, in the
  order of the history, and reports what it finds. The same happens after a lost
  or stuck child.

A Replay and ``internal audit`` never use any of this.
"""

from __future__ import annotations

import logging
import os
from concurrent.futures import FIRST_COMPLETED, wait
from contextlib import contextmanager
from contextvars import ContextVar
from types import SimpleNamespace

from beta_engine.experiment_gen2 import archive_workers, k27, load_readers, verified_heads
from beta_engine.experiment_gen2.inspection_budget import (
    STALL_SECONDS,
    held_mib,
    helpers_stalled,
    other_helpers,
    reader_limit,
    register_helper,
)
from beta_engine.experiment_gen2.l5store import L5Store

WEEKS = 16  # one answer
MIN_WEEKS = 96  # a child pays for its imports first
MAX_CHILDREN = 3
CHILD_MIB = 256
_active = ContextVar("history_readers", default=None)
_writers = {}  # of a child


def _around(pairs, first, stop):
    """The digests ``check_weeks`` looks at for these weeks: both weeks before them as well."""
    return pairs[max(first - 2, 0):stop]


def _ids(around, first):
    """``around`` at the places of its weeks."""
    missing = [None] * max(first - 2, 0)
    return [missing + [pair[side] for pair in around] for side in (0, 1)]


def _checked(key, around, first, stop, opening):
    """In a child: the births of each of these weeks, or None if anything is wrong with them."""
    from beta_engine.experiment_gen2.native_encoding import configured_writer

    try:
        store = load_readers._store
        if store not in _writers:
            _writers[store] = configured_writer(store)
        run_id, branch_id, world = key
        owner = SimpleNamespace(run_id=run_id, branch_id=branch_id, _native_writer=_writers[store],
                                payload={"content": {"initial_world": {"fingerprint": world}}})
        births = k27.check_weeks(owner, store, _ids(around, first), first, stop, opening)
        store.assert_same_file()
        return births
    except Exception:  # the asking process repeats these weeks and reports their failure
        return None


class _HistoryReaders(load_readers.ReaderPool):
    def __init__(self, source, key, pairs, first, stop, opening, children):
        self.key, self.opening = key, opening
        self.chunks = {(start, min(start + WEEKS, stop)): _around(pairs, start, min(start + WEEKS, stop))
                       for start in range(first, stop, WEEKS)}
        self.order, self.own = list(self.chunks), {}
        super().__init__(source, children)
        try:
            for chunk, around in self.chunks.items():
                self.futures[chunk] = self.pool.submit(_checked, key, around, *chunk, opening)
            for child in (self.pool._processes or {}).values():
                register_helper(child, CHILD_MIB)
        except Exception as failure:  # resource limits can prevent a process or its thread
            self.lost(failure)
        except BaseException:
            self.stop()
            raise

    def births(self, rt, key, pairs, count, stop, opening):
        """Yield the births of week ``count`` and those after it, as far as these digests were handed out."""
        if (key, opening) != (self.key, self.opening):
            return
        for chunk, around in self.chunks.items():
            first, end = chunk
            if first != count or end > stop or _around(pairs, *chunk) != around:
                return

            def check(chunk):
                return k27.check_weeks(rt, rt.store, _ids(self.chunks[chunk], chunk[0]), *chunk, opening)

            answer = self._answer(chunk, check)
            yield from check(chunk) if answer is None else answer
            count = end

    def _answer(self, chunk, check):
        if chunk in self.own:
            return self.own.pop(chunk)
        future = self.futures.pop(chunk, None)
        if future is None or future.cancel():
            return None  # no child has begun, and none will
        try:
            while not future.done():
                if self._help(check):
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
        weeks = range(*chunk)
        if (type(answer) is not tuple or len(answer) != len(weeks)
                or any(type(births) is not dict or births.keys() - {str(week)}
                       for week, births in zip(weeks, answer, strict=True))):
            return None
        return answer

    def _help(self, check):
        """Check some weeks that no child has begun, the last ones first."""
        while self.order:
            chunk = self.order.pop()
            future = self.futures.get(chunk)
            if future is not None and future.cancel():
                del self.futures[chunk]
                try:
                    self.own[chunk] = check(chunk)
                except Exception:  # raised when it is the turn of these weeks
                    self.own[chunk] = None
                return True
        return False

    def stop(self):
        self.order.clear()
        super().stop()


def _children():
    held = None if other_helpers() else held_mib()
    if held is None:
        return 0
    room = max(load_readers.TREE_MIB - load_readers.PARENT_MIB - held, 0)
    # The readers of past Finals start a moment later and save more, so they keep their memory.
    room -= min(load_readers.MAX_CHILDREN, room // load_readers.CHILD_MIB) * load_readers.CHILD_MIB
    by_tree = room // CHILD_MIB
    # The verifying process works as well, so one processor stays free for it.
    return min(MAX_CHILDREN, by_tree,
               reader_limit(worker_mib=CHILD_MIB, reserve_mib=load_readers.PARENT_MIB) - 1)


def _started(rt, found):
    if (os.environ.get("SQUASH_GEN2_ARCHIVE_READERS") != "load" or not verified_heads.only_in_process()
            or rt._replay or rt.pending or type(rt.store) is not L5Store or rt.store.db.in_transaction
            or rt.store.load_readers is not None or rt.store.read_trace is not None or "k27" not in rt.summary):
        return None
    # The target is an ancestor, so its history begins like the one of this position.
    # Its own audit compares the digests, a wrong guess here only costs time.
    target = rt.store.read_header(rt.run_id, *found)
    closed = rt.store.get_json(target["summary"])["k27"]["health"]["closed"]
    key, pairs = k27.stored_pairs(rt)
    first, stop = k27.known_weeks(key, pairs[:closed]), min(closed, len(pairs))
    if stop - first < MIN_WEEKS:
        return None
    children = _children()
    if children < 1:
        return None
    return _HistoryReaders(archive_workers.archive_of(rt), key, pairs, first, stop,
                           rt.summary["k27"]["first_week"], children)


@contextmanager
def history_readers(rt, found):
    """Check the closed weeks of the ancestor ``found`` ahead while the block verifies it."""
    readers = None
    try:
        readers = _started(rt, found)
    except Exception as failure:  # only advance work, the block reads and checks the same history
        logging.getLogger(__name__).warning("Gen II history readers not started: %s", type(failure).__name__)
    if readers is None:
        yield
        return
    token = _active.set(readers)
    try:
        yield
    finally:
        _active.reset(token)
        readers.stop()


def checked_births(rt, key, pairs, count, stop, opening):
    """The births of weeks from ``count`` on that children have checked for this block."""
    readers = _active.get()
    return () if readers is None else readers.births(rt, key, pairs, count, stop, opening)
