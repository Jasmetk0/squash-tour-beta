"""Opt-in: validate the slots that Finals admission needs while the season is played.

Admission must find the final match of every direct-entry Edition. For that it
strictly validates each archived event of the closed segments that hold these
Editions, more than a gigabyte of text in one command. The segments never change
once a transition closed them, so one child process can do the same work earlier:

* After a Save, the events of newly closed segments with a direct-entry Edition
  go to one read-only child (see archive_workers.py). It authenticates the text,
  validates it with the same strict models and checks its owner. It returns only match IDs
  and the digest of the stored bytes.
* Admission learns these answers as archive facts (see archive_facts.py). It
  still reads every row, proves again that it holds this text and decodes each event with
  a wanted match itself. Whatever has no answer is validated as before.
* A failed or invalid event gives no answer, so admission meets it itself and
  fails at the same place. Admission never waits for the child. A Replay never
  uses any of this.
* Readers that someone waits for come first. The child ends before they start,
  so their memory never adds up. The rest of its work goes on after a later Save.

This is only advance work. A problem here never fails a Save, which is already
committed, and is never reported as a sporting result.

``SQUASH_GEN2_FINALS_AHEAD=1`` enables it, together with
``SQUASH_GEN2_ARCHIVE_FACTS=1|verify``. ``verify`` lets admission validate every
event itself and fails if a child gave another answer. Without a cheap way to
know the free memory, as on macOS, nothing is validated ahead.
"""

import logging
import multiprocessing
import os
import threading
from contextlib import closing, suppress

from beta_engine.experiment_gen2 import archive_workers, held_weeks
from beta_engine.experiment_gen2.archive_facts import CLOSING_FLAG, archive_facts
from beta_engine.experiment_gen2.inspection_budget import (
    end_process,
    held_mib,
    other_helpers,
    reader_limit,
    register_helper,
)

FLAG = "SQUASH_GEN2_FINALS_AHEAD"
CHILD_MIB = archive_workers.CHILD_MIB
FREE_MIB = 768  # to leave free beside the child. After a season in one session the simulating process holds
#                 3 GiB and hardly grows any more, but on a computer with 8 GiB little more than 2 GiB are free then
PARENT_MIB = 1536  # what the simulating process may still grow meanwhile, against the limit of the whole tree
TREE_MIB = 8192


def _room():
    held = None if other_helpers() else held_mib()
    return (held is not None and held + PARENT_MIB + CHILD_MIB <= TREE_MIB
            # reader_limit() never answers less than 1, so ask it for two: one of them is part of what stays free
            and reader_limit(worker_mib=CHILD_MIB, reserve_mib=FREE_MIB - CHILD_MIB) >= 2)


def _validate(source, answers):
    """The child. It ends after its last event, or when nobody reads its answers any more."""
    with closing(answers):
        for digest in answers.recv():
            row = archive_workers.validated_row(source, digest)
            try:
                answers.send((digest, row))
            except OSError:
                return


def _hand_over(connection, digests):
    """In a thread: a child that is stuck in its start never reads them, and a Save must not wait for it."""
    with suppress(OSError):  # the child was ended
        connection.send(digests)


def _editions(rt):
    """The direct-entry Editions of the Finals that this season is still playing for."""
    week = rt.signed.week
    return sorted({eid for spec in getattr(rt.native_qmain, "all_finals", ())
                   if spec.cutoff_week.season_index == week.season_index and week.ordinal < spec.cutoff_week.ordinal
                   for eid in spec.direct_entry_event_ids})


def _segments(rt, seq, editions):
    """Closed segments with a match of these Editions, in history order.

    The index is only a hint about what is worth validating ahead.
    """
    hinted = set()
    for eid in editions:
        hinted.update(segment for segment, in rt.store.db.execute(
            "SELECT DISTINCT segment FROM l5_index WHERE kind='match' AND key>? AND key<?", (eid + ":", eid + ";")))
    return [segment for segment in seq.segments(rt.store) if segment in hinted] if hinted else []


def _unknown(rt, digests):
    """Without the events whose matches this process already knows, see SQUASH_GEN2_CLOSING_FACTS."""
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    facts = archive_facts(rt) if os.environ.get(CLOSING_FLAG) == "1" else None
    return digests if facts is None else [
        digest for digest in digests if facts.wanted_in_event(rt, _event_model, digest, ()) is None]


class FinalsAhead:
    """The advance work of one open store."""

    def __init__(self):
        self._position = None
        self._known = set()  # segments that were handed over
        self._waiting = {}  # digest -> owner, without a child yet
        self._asked = {}  # digest -> owner, of the running child
        self._answers = {}  # digest -> (owner, match IDs and digest of the stored bytes)
        self._child = self._reader = self._sender = None

    def saved(self, rt):
        """Hand over the events of segments that became part of the Saved history."""
        self._receive()
        owner, seq, editions = (rt.run_id, rt.branch_id), held_weeks.stored_events(rt), _editions(rt)
        position = owner, seq.root, tuple(editions)
        if position != self._position:
            for segment in _segments(rt, seq, editions):
                if (owner, segment) not in self._known:
                    self._waiting.update(dict.fromkeys(_unknown(rt, rt.store.get_json(segment)["elements"]), owner))
                    self._known.add((owner, segment))
            self._position = position
        if not editions:
            self._waiting = {}  # too late: these Finals are decided or about to be
        if self._waiting and self._child is None and _room():
            self._start(rt, owner)

    def _start(self, rt, owner):
        digests = [digest for digest, asked in self._waiting.items() if asked == owner]
        if not digests:
            return
        source = archive_workers.archive_of(rt, *owner)
        context = multiprocessing.get_context("spawn")
        reader, theirs = context.Pipe()
        child = context.Process(target=_validate, args=(source, theirs), daemon=True)
        sender = threading.Thread(target=_hand_over, args=(reader, digests), daemon=True)
        sender.start()
        try:
            child.start()
            register_helper(child, CHILD_MIB)
        except BaseException:
            theirs.close()
            sender.join(5)
            reader.close()
            raise
        finally:
            theirs.close()  # only the child may hold it, so that its end is noticed
        self._child, self._reader, self._sender = child, reader, sender
        for digest in digests:
            self._asked[digest] = self._waiting.pop(digest)

    def _receive(self):
        """Take what the child has finished, without waiting for more."""
        if self._child is None:
            return
        try:
            while self._reader.poll():
                digest, row = self._reader.recv()
                self._answers[digest] = self._asked.pop(digest), row
        except (EOFError, OSError):
            if self._asked:
                logging.getLogger(__name__).warning("Gen II Finals advance work ended early")
            self._stop()

    def _stop(self):
        child, reader, self._child, self._reader = self._child, self._reader, None, None
        self._asked = {}
        if child is not None:
            end_process(child)  # it only reads
            self._sender.join(5)  # without the child nothing holds it
            reader.close()

    def pause(self):
        """Free the memory of the child now. Its finished answers and open work are kept."""
        self._receive()
        if self._child is not None:
            self._waiting = {**self._asked, **self._waiting}
            self._stop()

    def learn(self, rt, facts, select_model, digests):
        """Take over the answers about these events. The caller validates all others itself."""
        from beta_engine.experiment_gen2.runtime_l5 import _event_model

        if select_model is not _event_model:
            return
        self._receive()
        owner = rt.run_id, rt.branch_id
        if any(digest in self._asked for digest in digests):
            self.pause()  # the caller does this work now, the rest may go on later
        for digest in digests:
            self._waiting.pop(digest, None)
            asked, row = self._answers.pop(digest, (None, None))
            if asked == owner and type(row) is tuple:
                match_ids, packed = row
                facts.learn_event(rt, select_model, digest, match_ids)
                facts.learn_packed(digest, packed)

    def close(self):
        """Leave no child behind that still reads the file."""
        self._waiting, self._answers = {}, {}
        self._stop()


def after_save(rt):
    """Start advance work for the committed Save. Never fails it."""
    if os.environ.get(FLAG) != "1" or archive_facts(rt) is None:
        return
    try:
        if rt.store.finals_ahead is None:
            rt.store.finals_ahead = FinalsAhead()
        rt.store.finals_ahead.saved(rt)
    except Exception as failure:  # admission reads and checks the same history itself
        logging.getLogger(__name__).warning(
            "Gen II Finals advance work not started: %s", type(failure).__name__)


def give_way(store):
    """Call before other helper processes start for the same store."""
    ahead = getattr(store, "finals_ahead", None)
    if ahead is not None:
        try:
            ahead.pause()
        except Exception as failure:  # the caller's own work must not depend on it
            logging.getLogger(__name__).warning(
                "Gen II Finals advance work not paused: %s", type(failure).__name__)


def learn_answers(rt, facts, select_model, digests):
    if facts is not None and rt.store.finals_ahead is not None:
        rt.store.finals_ahead.learn(rt, facts, select_model, digests)
