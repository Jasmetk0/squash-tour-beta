"""Opt-in: play the matches of one slot in child processes and in this process.

The matches of a slot are independent. Each is a pure function of its frozen
context, seed, anchor and Health snapshot, so where it is calculated cannot
change its result. Everything else stays with the calling thread: preparation,
effects, order, validation, the journal and Save.

* The children start in the background at the first slot preview. Nothing ever
  waits for their start. Until one is ready this process plays the matches.
* With ready children this process only hands out matches and takes the results.
  They start with the first matches of a slot as soon as its Preview is known.
* A result travels as the exact object graph (``graph_codec``, otherwise pickle)
  over a private pipe of a child this process started itself, with a checksum. If
  a child fails, does not answer or sends anything else, it is ended and this
  process plays the match itself.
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
import queue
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
CHILD_MIB = 192  # such a child held up to 65 MiB, shared pages included, before large slots of long careers
PARENT_MIB = 1536  # what the simulating process may still grow
TREE_MIB = 8192
MATCH_SECONDS = 60.0  # a match takes about a tenth of a second
QUEUE = 2  # matches of one child: the one it plays and the next
QUEUE_AHEAD = 4  # the same while nobody takes the answers yet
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
    tasks = queue.SimpleQueue()
    answers = queue.SimpleQueue()
    # Always reading, so that the parent never waits for a match to hand out the next.
    threading.Thread(target=_receive, args=(connection, tasks), daemon=True).start()
    # Playing goes on while the parent does not take the answers. It hands out few at a time.
    sender = threading.Thread(target=_answer, args=(connection, answers), daemon=True)
    sender.start()
    with active_writer(writer), active_match_rng():
        answers.put(_READY + _signature(codec))
        while (task := tasks.get()) is not None:
            reply = _packed(codec, _play(*pickle.loads(task)))
            answers.put(hashlib.sha256(reply).digest() + reply)
            del task, reply


def _receive(connection, tasks):
    try:
        while True:
            tasks.put(connection.recv_bytes())
    except (EOFError, OSError):
        tasks.put(None)


def _answer(connection, answers):
    try:
        while True:
            connection.send_bytes(answers.get())
    except OSError:
        return  # the parent is gone, ``_receive`` ends the child


class _Turn:
    """The matches of one slot on their way through the children."""

    def __init__(self, tasks):
        self.tasks = tasks
        self.waiting = deque(range(len(tasks)))  # not handed out
        self.missing = set(self.waiting)  # without a result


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
        self.queue = deque()  # (turn, index), answered in this order
        self.since = 0.0  # when the first of them could start

    def request(self, turn, index):
        self.connection.send_bytes(pickle.dumps(turn.tasks[index], pickle.HIGHEST_PROTOCOL))
        if not self.queue:
            self.since = time.monotonic()
        self.queue.append((turn, index))

    def reply(self):
        """The bytes of the first requested match, or None for the greeting of a new child."""
        if not self.ready:
            if self.connection.recv_bytes() != _READY + _signature(graph_codec(MatchResult)):
                raise OSError("Unexpected greeting")
            self.ready = True
            return None
        message = self.connection.recv_bytes()
        digest, reply = message[:32], message[32:]
        if hashlib.sha256(reply).digest() != digest:
            raise OSError("Damaged answer")
        return reply

    def late(self):
        return bool(self.queue) and time.monotonic() - self.since > MATCH_SECONDS

    def stop(self):
        end_process(self.process)  # it holds nothing but its own memory
        self.connection.close()


class MatchWorkers:
    """The children of this process. One step plays at a time (see ``_STEP_LOCK``)."""

    def __init__(self, count, settings):
        self.settings = settings
        self.played = 0  # matches taken over from children
        self.children = []
        self._begun = None  # (slot, its matches, their prepared inputs, turn)
        try:
            for _ in range(count):
                self.children.append(_Child())
        except BaseException:
            self.close()
            raise

    def results(self, tasks, **options):
        """The results of ``tasks`` in their order, or None without a child."""
        if not self.children:
            return None
        results = dict(self._run(_Turn(tasks), **options))
        return [results[index] for index in range(len(tasks))]

    def begin(self, slot, items, prepare):
        """Let the children start with a frozen slot. ``play`` takes over exactly this slot."""
        begun, self._begun = self._begun, None
        if begun is None or begun[0] is not slot:
            prepared = [prepare(slot, item) for item in items]
            begun = slot, items, prepared, _Turn(_tasks(items, prepared))
        try:
            self._greet()
            self._request(begun[3], QUEUE_AHEAD)
        except BaseException:
            self.close()  # a request may be half written
            raise
        self._begun = begun

    def play(self, slot, items, prepare, **options):
        """``(index, prepared inputs, result)`` of every match as it arrives, or None without a child."""
        begun, self._begun = self._begun, None
        if not self.children:
            return None
        if (begun is not None and begun[0] is slot and len(begun[1]) == len(items)
                and all(known is item for known, item in zip(begun[1], items, strict=True))):
            _, _, prepared, turn = begun
        else:
            prepared = [prepare(slot, item) for item in items]
            turn = _Turn(_tasks(items, prepared))
        return ((index, prepared[index], result) for index, result in self._run(turn, **options))

    def _run(self, turn, *, verify=False, history=None, fingerprints=None):
        """``(index, result)`` as the matches end. ``fingerprints`` receives those from children.

        A caller may stop early: what the children still play is dropped later.
        """
        # Equal numbers and texts become one object within this slot only.
        codec, finished = graph_codec(MatchResult, history), []
        for child in self.children:
            child.since = time.monotonic()  # nobody listened between Preview and Execute
        try:
            while turn.missing:
                self._request(turn)
                for child in self._answering():
                    index, reply = self._take(child, turn)
                    if reply is not None and index in turn.missing:
                        result = self._result(turn.tasks[index], reply, verify, codec, finished)
                        if fingerprints is not None:
                            fingerprints[id(result)] = result, reply[:32].hex()
                        turn.missing.discard(index)
                        yield index, result
                if turn.missing and not any(child.queue for child in self.children):
                    # No child is ready yet, or none is left.
                    index = turn.waiting.popleft() if turn.waiting else min(turn.missing)
                    result = _play(*turn.tasks[index])
                    turn.missing.discard(index)
                    yield index, result
        except GeneratorExit:
            raise
        except BaseException:
            self.close()  # an answer may be half read
            raise
        if isinstance(history, CompactHistory):
            history.finished(finished)

    def _greet(self):
        """Take the greetings of new children, never an answer."""
        for child in tuple(self.children):
            if not child.ready and child.connection.poll():
                self._take(child, None)

    def _request(self, turn, limit=QUEUE):
        """Keep every child busy: one match to play and the next one behind it."""
        for depth in range(limit):
            for child in tuple(self.children):
                if turn.waiting and child.ready and len(child.queue) <= depth:
                    index = turn.waiting.popleft()
                    try:
                        child.request(turn, index)
                    except (OSError, ValueError) as failure:
                        turn.waiting.appendleft(index)
                        self._failed(child, turn, failure)

    def _answering(self):
        """The children with something to read."""
        connections = {child.connection: child for child in self.children}
        busy = any(child.queue for child in self.children)
        answering = multiprocessing.connection.wait(list(connections), 1.0 if busy else 0) if connections else ()
        return [connections[connection] for connection in answering] or [
            child for child in self.children if child.late()]

    def _take(self, child, turn):
        """Read one answer and keep the child busy before anything else happens."""
        try:
            if child.late():
                raise TimeoutError("No answer")
            reply = child.reply()
        except (EOFError, OSError) as failure:
            self._failed(child, turn, failure)
            return None, None
        answered = index = None
        if reply is not None:
            answered, index = child.queue.popleft()
            child.since = time.monotonic()
        if turn is not None:
            self._request(turn)
        return (index, reply) if turn is not None and answered is turn else (None, None)  # else of an abandoned Preview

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

    def _failed(self, child, turn, failure):
        logging.getLogger(__name__).warning(
            "Gen II match worker stopped, continuing in this process: %s", type(failure).__name__)
        if child in self.children:
            self.children.remove(child)
        for lost, index in reversed(child.queue):
            lost.waiting.appendleft(index)
        child.queue.clear()
        child.stop()

    def close(self):
        self._begun = None
        while self.children:
            self.children.pop().stop()


def _tasks(items, prepared):
    return [(context, item.seed, anchor, item.health)
            for item, (context, _inputs, anchor) in zip(items, prepared, strict=True)]


_LOCK = threading.Lock()
_WORKERS = None
_OWNER = None  # the store that used them last


def _mode():
    mode = os.environ.get(FLAG)
    if os.environ.get("SQUASH_GEN2_SLOT_WORKERS", "1") not in {"", "0", "1"}:
        return None  # the older fork pool plays the slots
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


def _own(store):
    global _OWNER
    with _LOCK:
        _OWNER = weakref.ref(store)


def prepare(rt):
    """Start children for the coming matches of this runtime. Never fails the caller."""
    global _WORKERS, _OWNER
    if _mode() is None or rt._replay:
        return
    with _LOCK:
        try:
            _OWNER = weakref.ref(rt.store)
            if _WORKERS is not None and _WORKERS.settings == _settings():
                return  # also when they have failed: do not start them again and again
            if other_helpers():
                return  # their memory is not known, a later slot asks again
            if _WORKERS is not None:
                _WORKERS.close()
            _WORKERS = MatchWorkers(_count(), _settings())
        except Exception as failure:
            _WORKERS = None
            logging.getLogger(__name__).warning(
                "Gen II match workers not started: %s", type(failure).__name__)


def ready(rt):
    """Whether children of the current switches wait for the matches of this runtime."""
    workers = _WORKERS
    return (_mode() is not None and not rt._replay and workers is not None
            and bool(workers.children) and workers.settings == _settings())


def begin(rt, slot):
    """Let ready children start with the slot of this Preview. Never fails the caller.

    A match is a pure function of its frozen inputs, so nothing depends on
    whether the slot is executed. An unused result is dropped.
    """
    from beta_engine.domain.tournaments.calendar_global_slots import _prepare_match_inputs

    workers = _WORKERS
    if _mode() is None or rt._replay or workers is None or workers.settings != _settings():
        return
    _own(rt.store)
    if len(slot.remaining) < 2 or any(
            profile.numeric_calibration_required for item in slot.remaining for profile in item.health.player_profiles):
        return
    try:
        workers.begin(slot, slot.remaining, _prepare_match_inputs)
    except Exception as failure:  # Execute prepares and plays the slot itself
        logging.getLogger(__name__).warning(
            "Gen II matches not started ahead: %s", type(failure).__name__)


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
    """Use the children for the slot that this thread executes. Yields whether there are any."""
    from beta_engine.domain.tournaments.calendar_global_slots import slot_match_source

    mode, workers = _mode(), _WORKERS
    if (mode is None or rt._replay or workers is None or not workers.children
            or workers.settings != _settings()):
        yield False
        return
    _own(rt.store)  # another career may close meanwhile
    fingerprints = {}
    token = slot_match_source.set(lambda slot, items, prepare: workers.play(
        slot, items, prepare, verify=mode == "verify", history=rt._field_sets, fingerprints=fingerprints))
    known = played_fingerprints.set(fingerprints)
    try:
        yield True
    finally:
        played_fingerprints.reset(known)
        slot_match_source.reset(token)
