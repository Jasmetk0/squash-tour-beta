"""Opt-in: while a career is loaded, child processes decode the open part of its history.

The events since the last closing stay in memory as complete models, so every
load decodes each of them. In the middle of a season that is most of the time.

``SQUASH_GEN2_WINDOW_READERS=1`` lets a few read-only processes do it:

* The child reads the row, authenticates its text and builds the same strict
  model as the loading process would. It returns the finished model, each match
  result as an exact object graph (``graph_codec``) and the small rest as a pickle.
* The loading process reads and authenticates the text as well. It accepts a
  model only if it encodes to exactly these bytes. The checkpoint fingerprint
  then covers it like any other event.
* While the next event is still with a child, the loading process decodes one
  that no child has.
* A failure is no answer. The loading process then decodes the event itself and
  reports the failure at the same place as without children. The same happens to
  all other events after a lost or stuck child.

A Replay never uses any of this.
"""

import io
import logging
import os
import pickle
from collections import deque
from concurrent.futures import wait
from contextlib import contextmanager

from beta_engine.domain.matches.models import MatchResult
from beta_engine.experiment_gen2 import archive_workers, history_lookup, load_readers
from beta_engine.experiment_gen2.compact_history import CompactHistory
from beta_engine.experiment_gen2.graph_codec import graph_codec
from beta_engine.experiment_gen2.inspection_budget import (
    STALL_SECONDS,
    held_mib,
    helpers_stalled,
    other_helpers,
    reader_limit,
)
from beta_engine.experiment_gen2.l5store import L5Store

FLAG = "SQUASH_GEN2_WINDOW_READERS"
MIN_STORED_BYTES = 6 * 2**20  # a child pays for its imports first
PARENT_MIB = 512
MODELS_PER_STORED = 18  # up to 16 MiB of compacted models, but 52 without COMPACT_HISTORY
SPARE = 2  # events beyond one for each child that wait for it, or finished for the loading process
MAX_CHILDREN = 2  # a third one only waits for the loading process
CHILD_MIB = 1280  # 860 MiB for an event of 96 matches, 69 MiB of text


class _Packer(pickle.Pickler):
    def __init__(self, file, codec, graphs):
        super().__init__(file, pickle.HIGHEST_PROTOCOL)
        self._codec, self._graphs = codec, graphs

    def persistent_id(self, value):
        if type(value) is not MatchResult:
            return None
        graph = self._codec.encode(value)
        if graph is None:
            return None  # an unusual result travels as an ordinary pickle
        self._graphs.append(graph)
        return len(self._graphs) - 1


class _Unpacker(pickle.Unpickler):
    def __init__(self, file, codec, graphs):
        super().__init__(file)
        self._codec, self._graphs = codec, graphs
        self.results = []  # in the form the receiver's history keeps

    def persistent_load(self, index):
        self.results.append(self._codec.decode(self._graphs[index]))
        return self.results[-1]


def packed(codec, event):
    file, graphs = io.BytesIO(), []
    _Packer(file, codec, graphs).dump(event)
    return codec.signature, file.getvalue(), graphs


def unpacked(codec, answer):
    signature, rest, graphs = answer
    if signature != codec.signature:
        raise TypeError("A child knows other model classes")
    unpacker = _Unpacker(io.BytesIO(rest), codec, graphs)
    return unpacker.load(), unpacker.results


def _decoded(digest):
    """In a child: one packed event, or None if anything is wrong with it."""
    from beta_engine.experiment_gen2.runtime_l5 import _event_model
    from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

    try:
        store = load_readers._store
        with paused_cyclic_gc():
            event = history_lookup.decode_checkpoint_event(store.get_utf8_bytes(digest), _event_model)
            answer = packed(graph_codec(MatchResult), event)
        store.assert_same_file()
        return answer
    except Exception:  # the loading process repeats this event and reports its failure
        return None


class _WindowReaders(load_readers.ReaderPool):
    def __init__(self, store, source, digests, children, codec, field_sets, decode, encode):
        self.store = store
        self.codec, self.field_sets, self.decode, self.encode = codec, field_sets, decode, encode
        self.waiting, self.own = deque(digests), {}
        self.ahead = children + SPARE
        super().__init__(source, children)
        try:
            self._fill()
        except BaseException:
            self.stop()
            raise

    def _fill(self):
        try:
            while self.pool is not None and self.waiting and len(self.futures) < self.ahead:
                digest = self.waiting.popleft()
                self.futures[digest] = self.pool.submit(_decoded, digest)
        except Exception as failure:  # resource limits can prevent a process or its thread
            self.lost(failure)

    def event(self, digest, raw):
        """``(event, its encoded bytes or None, compacted)``, or None: then the caller decodes ``raw`` itself.

        The caller shares the equal values of an event that is not compacted
        next, before it asks for another one.
        """
        if digest in self.own:
            return self.own.pop(digest), None, True
        future = self.futures.get(digest)
        if future is None:
            if digest in self.waiting:
                self.waiting.remove(digest)
            return None
        try:
            while not future.done():
                if self._help():
                    continue
                if not wait((future,), timeout=STALL_SECONDS).done:
                    helpers_stalled()
                    raise TimeoutError("No answer")
            answer = future.result()
            del self.futures[digest], future
            self._fill()
            if answer is None:
                return None
            event, results = unpacked(self.codec, answer)
            encoded = self.encode(event)
            if encoded != raw:
                raise ValueError("A child returned another event")
            if isinstance(self.field_sets, CompactHistory):
                self.field_sets.finished(results)
            return event, encoded, False
        except Exception as failure:
            self.lost(failure)
            return None

    def _help(self):
        """Decode one event that no child has, the last one first. It would stay in memory anyway."""
        if not self.waiting:
            return False
        digest = self.waiting.pop()
        try:
            event = self.decode(self.store.get_utf8_bytes(digest))
            if self.field_sets is not None:
                self.field_sets.share(event)
            self.own[digest] = event
        except Exception:  # raised where the caller needs this event
            pass
        return True


def _stored_bytes(store, digests):
    return sum(store.db.execute("SELECT length(body) FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]
               for digest in digests)


def _children(parent_mib):
    """How many children fit beside a loading process that may still grow by ``parent_mib``."""
    held = None if other_helpers() else held_mib()
    if held is None:
        return 0
    # ``reader_limit`` counts this process as well, for its processor. Its memory is in ``parent_mib``.
    readers = reader_limit(worker_mib=CHILD_MIB, reserve_mib=parent_mib - CHILD_MIB)
    return min(MAX_CHILDREN, (load_readers.TREE_MIB - parent_mib - held) // CHILD_MIB, readers - 1)


def _started(rt, digests, field_sets, decode):
    if (os.environ.get(FLAG) != "1" or rt._replay or rt._native_writer is None or type(rt.store) is not L5Store
            or rt.store.read_trace is not None or rt.store.load_readers is not None
            # Otherwise the models of the loading process leave no room for a child.
            or not isinstance(field_sets, CompactHistory)):
        return None
    codec = graph_codec(MatchResult, field_sets)
    stored = _stored_bytes(rt.store, digests)
    if codec is None or stored < MIN_STORED_BYTES:
        return None
    from beta_engine.experiment_gen2 import match_workers
    from beta_engine.experiment_gen2.finals_ahead import give_way

    give_way(rt.store)
    match_workers.release(rt.store)  # they start again at a later slot
    children = _children(PARENT_MIB + stored * MODELS_PER_STORED // 2**20)
    if children < 1:
        return None
    source = archive_workers.archive_of(rt)
    return _WindowReaders(rt.store, source, digests, children, codec, field_sets, decode, rt._decoded_event_bytes)


@contextmanager
def window_readers(rt, digests, field_sets, decode):
    """Yield ``event(digest, raw)`` for the events of the window, which must be asked for in this order."""
    readers = None
    try:
        readers = _started(rt, digests, field_sets, decode)
    except Exception as failure:  # only advance work, the block decodes the same events
        logging.getLogger(__name__).warning("Gen II window readers not started: %s", type(failure).__name__)
    if readers is None:
        yield lambda digest, raw: None
        return
    try:
        yield readers.event
    finally:
        readers.stop()
