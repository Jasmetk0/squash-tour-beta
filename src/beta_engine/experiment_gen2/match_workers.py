"""Opt-in: play the matches of one slot in child processes and in this process.

The matches of a slot are independent. Each is a pure function of its frozen
context, seed, anchor and Health snapshot, so where it is calculated cannot
change its result. Everything else stays with the calling thread: preparation,
effects, order, validation, the journal and Save.

* The children start in the background at the first slot preview. Nothing ever
  waits for their start. Until one is ready this process plays the matches.
* With ready children this process only hands out matches and takes the results.
* A result travels as the exact object graph (``graph_codec``, otherwise pickle)
  over a private pipe of a child this process started itself, with a checksum. If a child fails, hangs or
  sends anything else, it is ended and this process plays the match itself.
* The child also sends the canonical fingerprint of its result, the one that the
  sporting effects of the slot store. It covers the result as it was played, so
  a Replay would also notice a result that changed on its way.
* A Replay never uses a child. It keeps recalculating history on its own.

``SQUASH_GEN2_MATCH_WORKERS=1`` enables it. ``verify`` also plays every match of
a child here and fails if the results are not equal. ``SQUASH_GEN2_MAX_READERS``
and the free memory limit the number of children as for the history readers.
"""

import atexit
import hashlib
import logging
import multiprocessing
import multiprocessing.connection
import os
import pickle
import signal
import threading
import time
import weakref
from collections import deque
from contextlib import contextmanager
from types import SimpleNamespace

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchResult
from beta_engine.domain.players.calendar_match_state import _result_fingerprint, played_fingerprints
from beta_engine.experiment_gen2.compact_history import CompactHistory
from beta_engine.experiment_gen2.graph_codec import GraphCodec, graph_codec
from beta_engine.experiment_gen2.inspection_budget import (
    end_process,
    held_mib,
    other_helpers,
    reader_limit,
    register_helper,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.match_rng import FLAG as RNG_FLAG, active_match_rng
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer

FLAG = "SQUASH_GEN2_MATCH_WORKERS"
MAX_CHILDREN = 4
CHILD_MIB = 192  # such a child used up to 60 MiB
PARENT_MIB = 1536  # what the simulating process may still grow
TREE_MIB = 8192
MATCH_SECONDS = 60.0  # a match takes about a tenth of a second
_READY = b"ready"
_GRAPH, _PICKLE = b"g", b"p"  # the form of an answer, after the fingerprint of its result


def _play(context, seed, anchor, health):
    return MatchEngine(DeterministicRng(seed)).simulate(
        context, log_anchor_hash=anchor, effective_match_health=health)


def _packed(codec: GraphCodec | None, result):
    fingerprint = bytes.fromhex(_result_fingerprint(result, None))
    data = codec.encode(result) if codec is not None else None
    if data is not None:
        return fingerprint + _GRAPH + data
    return fingerprint + _PICKLE + pickle.dumps(result, pickle.HIGHEST_PROTOCOL)


def _signature(codec):
    return codec.signature if codec is not None else b""


def _serve(connection):
    """The child. It ends when its parent closes the pipe or is gone."""
    try:  # Ctrl+C in a terminal belongs to the parent
        signal.signal(signal.SIGINT, signal.SIG_IGN)
    except (ValueError, OSError):
        pass
    writer = configured_writer(SimpleNamespace(serial_encoding_stats={}))
    codec = graph_codec(MatchResult)
    with active_writer(writer), active_match_rng():
        try:
            connection.send_bytes(_READY + _signature(codec))
            while True:
                task = pickle.loads(connection.recv_bytes())
                reply = _packed(codec, _play(*task))
                connection.send_bytes(hashlib.sha256(reply).digest())
                connection.send_bytes(reply)
                del task, reply
        except (EOFError, OSError):
            return


class _Child:
    def __init__(self):
        context = multiprocessing.get_context("spawn")
        self.connection, theirs = context.Pipe()
        try:
            self.process = context.Process(target=_serve, args=(theirs,), daemon=True)
            self.process.start()
            register_helper(self.process, CHILD_MIB)
        except BaseException:
            self.connection.close()
            raise
        finally:
            theirs.close()  # only the child may hold it, so that its end is noticed
        self.ready = False
        self.playing = None  # (index, time of the request)

    def request(self, index, task):
        # One small message to a child that is waiting for it, so this cannot block.
        self.connection.send_bytes(pickle.dumps(task, pickle.HIGHEST_PROTOCOL))
        self.playing = index, time.monotonic()

    def reply(self):
        """The bytes of the requested match, or None for the greeting of a new child."""
        if not self.ready:
            if self.connection.recv_bytes() != _READY + _signature(graph_codec(MatchResult)):
                raise OSError("Unexpected greeting")
            self.ready = True
            return None
        digest, reply = self.connection.recv_bytes(), self.connection.recv_bytes()
        if hashlib.sha256(reply).digest() != digest:
            raise OSError("Damaged answer")
        return reply

    def late(self):
        return self.playing is not None and time.monotonic() - self.playing[1] > MATCH_SECONDS

    def stop(self):
        end_process(self.process)  # it holds nothing but its own memory
        self.connection.close()


class MatchWorkers:
    """The children of this process. One step plays at a time (see ``_STEP_LOCK``)."""

    def __init__(self, count, settings):
        self.settings = settings
        self.played = 0  # matches taken over from children
        self.children = []
        try:
            for _ in range(count):
                self.children.append(_Child())
        except BaseException:
            self.close()
            raise

    def results(self, tasks, *, verify=False, history=None, fingerprints=None):
        """The results of ``tasks`` in their order, or None without a child.

        ``fingerprints`` receives those of the results from children, by identity.
        """
        if not self.children:
            return None
        # Equal numbers and texts become one object within this slot only.
        codec, finished = graph_codec(MatchResult, history), []
        results, waiting = [None] * len(tasks), deque(range(len(tasks)))
        try:
            while waiting or self._busy():
                self._request(tasks, waiting)
                for child in self._answering(wait=self._busy()):
                    index, reply = self._take(child, tasks, waiting)
                    if reply is not None:
                        results[index] = result = self._result(tasks[index], reply, verify, codec, finished)
                        if fingerprints is not None:
                            fingerprints[id(result)] = result, reply[:32].hex()
                if waiting and not self._busy():  # no child is ready yet, or none is left
                    index = waiting.popleft()
                    results[index] = _play(*tasks[index])
        except BaseException:
            self.close()  # a child may still be busy with this slot
            raise
        if isinstance(history, CompactHistory):
            history.finished(finished)
        return results

    def _busy(self):
        return any(child.playing for child in self.children)

    def _request(self, tasks, waiting):
        """Give every idle child a match."""
        for child in tuple(self.children):
            if waiting and child.ready and child.playing is None:
                index = waiting.popleft()
                try:
                    child.request(index, tasks[index])
                except (OSError, ValueError) as failure:
                    waiting.appendleft(index)
                    self._failed(child, failure)

    def _answering(self, *, wait):
        """The children with something to read."""
        connections = {child.connection: child for child in self.children}
        answering = multiprocessing.connection.wait(list(connections), 1.0 if wait else 0) if connections else ()
        return [connections[connection] for connection in answering] or [
            child for child in self.children if child.late()]

    def _take(self, child, tasks, waiting):
        """Read one answer and keep the child busy before anything else happens."""
        index = child.playing[0] if child.playing else None
        try:
            if child.late():
                raise TimeoutError("No answer")
            reply = child.reply()
        except (EOFError, OSError) as failure:
            if index is not None:
                waiting.appendleft(index)
            self._failed(child, failure)
            return None, None
        child.playing = None
        self._request(tasks, waiting)
        return index, reply

    def _result(self, task, reply, verify, codec, finished):
        if reply[32:33] == _GRAPH:
            result = codec.decode(reply[33:])
            finished.append(result)
        else:
            result = pickle.loads(reply[33:])
        if type(result) is not MatchResult:
            raise G2IntegrityError("A match worker returned something else than a match")
        if verify and (_play(*task) != result or _result_fingerprint(result, None) != reply[:32].hex()):
            raise G2IntegrityError("A match worker calculated another match")
        self.played += 1
        return result

    def _failed(self, child, failure):
        logging.getLogger(__name__).warning(
            "Gen II match worker stopped, continuing in this process: %s", type(failure).__name__)
        self.children.remove(child)
        child.stop()

    def close(self):
        while self.children:
            self.children.pop().stop()


_LOCK = threading.Lock()
_WORKERS = None
_OWNER = None  # the store that used them last


def _mode():
    mode = os.environ.get(FLAG)
    return mode if mode in {"1", "verify"} else None


def _settings():
    """A child keeps the switches of its start."""
    return os.environ.get("G2_CPP_CANONICAL"), os.environ.get(RNG_FLAG)


def _count():
    held = held_mib()
    if held is None:
        return 0
    room = (TREE_MIB - PARENT_MIB - held) // CHILD_MIB
    count = min(MAX_CHILDREN, room, reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB))
    return count if count >= 2 else 0  # one child would only take turns with this process


def prepare(rt):
    """Start children for the coming matches of this runtime. Never fails the caller."""
    global _WORKERS, _OWNER
    if _mode() is None or rt._replay:
        return
    with _LOCK:
        _OWNER = weakref.ref(rt.store)
        if _WORKERS is not None and _WORKERS.settings == _settings():
            return  # also when they have failed: do not start them again and again
        if other_helpers():
            return  # their memory is not known, a later slot asks again
        try:
            if _WORKERS is not None:
                _WORKERS.close()
            _WORKERS = MatchWorkers(_count(), _settings())
        except Exception as failure:
            _WORKERS = None
            logging.getLogger(__name__).warning(
                "Gen II match workers not started: %s", type(failure).__name__)


def release(store):
    """Leave no child behind when the store that used them closes."""
    global _WORKERS, _OWNER
    with _LOCK:
        if _OWNER is None or _OWNER() not in (store, None):
            return
        workers, _WORKERS, _OWNER = _WORKERS, None, None
        if workers is not None:
            workers.close()


@atexit.register
def _release_all():
    global _WORKERS
    workers, _WORKERS = _WORKERS, None
    if workers is not None:
        workers.close()


@contextmanager
def active_match_workers(rt):
    """Use the ready children for the slot that this thread executes."""
    from beta_engine.domain.tournaments.calendar_global_slots import slot_match_source

    mode, workers = _mode(), _WORKERS
    if mode is None or rt._replay or workers is None or workers.settings != _settings():
        yield
        return
    fingerprints = {}
    token = slot_match_source.set(lambda tasks: workers.results(
        tasks, verify=mode == "verify", history=rt._field_sets, fingerprints=fingerprints))
    known = played_fingerprints.set(fingerprints)
    try:
        yield
    finally:
        played_fingerprints.reset(known)
        slot_match_source.reset(token)
