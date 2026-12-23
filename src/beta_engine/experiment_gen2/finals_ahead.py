"""Opt-in: validate the slots that Finals admission needs while the season is played.

Admission must find the final match of every direct-entry Edition. For that it
strictly validates each archived event of the closed segments that hold these
Editions, more than a gigabyte of text in one command. The segments never change
once a transition closed them, so one child process can do the same work earlier:

* After a Save, the events of newly closed segments with a direct-entry Edition
  go to a read-only child (see archive_workers.py). It authenticates the text,
  builds the same strict model and checks its owner. It returns only match IDs.
* Admission learns these answers as archive facts (see archive_facts.py). It
  still reads every row, proves every digest again and decodes each event with
  a wanted match itself. Whatever has no answer is validated as before.
* A failed or invalid event gives no answer, so admission meets it itself and
  fails at the same place. A Replay never uses any of this.

This is only advance work. A problem here never fails a Save, which is already
committed, and is never reported as a sporting result.

``SQUASH_GEN2_FINALS_AHEAD=1`` enables it, together with
``SQUASH_GEN2_ARCHIVE_FACTS=1|verify``. ``verify`` lets admission validate every
event itself and fails if a child gave another answer.
"""

import logging
import multiprocessing
import os
import threading
from concurrent.futures import ProcessPoolExecutor

from beta_engine.experiment_gen2 import archive_workers, history_lookup
from beta_engine.experiment_gen2.archive_facts import archive_facts
from beta_engine.experiment_gen2.inspection_budget import reader_limit, resident_mib

FLAG = "SQUASH_GEN2_FINALS_AHEAD"
CHILD_MIB = 1536  # such a child used up to 0.9 GiB
PARENT_MIB = 1536  # what the simulating process may still grow meanwhile
TREE_MIB = 8192


def _end_with_parent():
    """A child of a killed parent would otherwise wait for work forever."""
    parent = multiprocessing.parent_process()

    def watch():
        parent.join()
        os._exit(1)

    threading.Thread(target=watch, daemon=True).start()


def _room():
    held = resident_mib()
    return (held is not None and held + PARENT_MIB + CHILD_MIB <= TREE_MIB
            and reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB) >= 2)


def _editions(rt):
    """The direct-entry Editions of the Finals this season still has to admit."""
    specs = getattr(rt.native_qmain, "all_finals", ())
    week = rt.signed.week
    return {eid for spec in specs if spec.cutoff_week.season_index == week.season_index
            and week.ordinal <= spec.cutoff_week.ordinal for eid in spec.direct_entry_event_ids}


class FinalsAhead:
    """The advance work of one open store."""

    def __init__(self):
        self._position = None
        self._segments = set()
        self._answers = {}  # (run, branch, digest) -> Future
        self._waiting = []  # keys without a child, for example while memory is short
        self._children = []

    def saved(self, rt):
        """Hand over the events of segments that became part of the Saved history."""
        seq, editions = rt.closed["cp.events"], _editions(rt)
        position = rt.run_id, rt.branch_id, seq.base, frozenset(editions)
        if position != self._position:
            prefixes = tuple(f"match:{eid}:" for eid in editions)
            for segment in history_lookup._segments(rt.sink, seq) if prefixes else ():
                if (*position[:2], segment) in self._segments:
                    continue
                body = rt.store.get_json(segment)
                if any(key.startswith(prefixes) for key in body["keys"]):
                    self._segments.add((*position[:2], segment))
                    self._waiting += [(*position[:2], digest) for digest in body["elements"]]
            self._position = position
        if self._waiting and _room():
            self._submit(rt)

    def _submit(self, rt):
        source = archive_workers._Archive(rt.store.path, rt.run_id, rt.branch_id, rt.store.file_identity)
        waiting, self._waiting = self._waiting, []
        pool = ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn"),
                                   initializer=_end_with_parent)
        try:
            for key in waiting:
                if key[:2] == (rt.run_id, rt.branch_id) and key not in self._answers:
                    self._answers[key] = pool.submit(archive_workers._match_ids, source, key[2])
        finally:
            self._children = [child for child in self._children if child.is_alive()]
            self._children += (getattr(pool, "_processes", None) or {}).values()
            pool.shutdown(wait=False)  # the child ends after its last event

    def learn(self, rt, facts, select_model, digests):
        """Take over the answers about these events. The caller validates all others itself."""
        from beta_engine.experiment_gen2.runtime_l5 import _event_model

        if select_model is not _event_model:
            return
        for digest in digests:
            future = self._answers.pop((rt.run_id, rt.branch_id, digest), None)
            if future is None or future.cancel():
                continue
            try:
                match_ids = future.result()  # at most the event being validated right now
            except Exception as failure:
                logging.getLogger(__name__).warning(
                    "Gen II Finals advance work stopped, continuing in this process: %s", type(failure).__name__)
                continue
            if type(match_ids) is tuple:
                facts.learn_event(rt, select_model, digest, match_ids)

    def close(self):
        """Leave no child behind that still reads the file."""
        for future in self._answers.values():
            future.cancel()
        children, self._children = self._children, []
        self._answers, self._waiting = {}, []
        for child in children:
            child.terminate()  # it only reads
        for child in children:
            child.join()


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


def learn_answers(rt, facts, select_model, digests):
    if facts is not None and rt.store.finals_ahead is not None:
        rt.store.finals_ahead.learn(rt, facts, select_model, digests)
