"""Part of ``SQUASH_GEN2_HELD_WEEKS``: child processes decode held weeks strictly, see ``held_weeks.verify``.

One process needs about 50 seconds for the held weeks of a large career in the middle of a
season. Where ``SQUASH_GEN2_ARCHIVE_READERS=load`` allows helpers, a few read-only children
decode them, one event each. A child returns what its strict event says to the closing rule,
and only if the canonical text of that event is the stored one. This process compares it with
what it has read itself. It decodes every event that no child has begun, so it never waits for
work it could do. A failure is no answer: the event is then decoded here, which reports it.
"""

import logging
import os
from contextlib import contextmanager

from beta_engine.experiment_gen2 import archive_workers, load_readers
from beta_engine.experiment_gen2.inspection_budget import held_mib, other_helpers, reader_limit
from beta_engine.experiment_gen2.l5store import L5Store

MIN_EVENTS = 12  # a child pays for its imports first
MAX_CHILDREN = 3
CHILD_MIB = 896  # the largest slot of a FAX season as strict models, and its text twice
PARENT_MIB = 1024  # this process decodes one such slot at a time as well


def canonical_row(raw, writer):
    """``row_of`` the strict event, or ``ValueError`` if it is invalid or stored in another form."""
    from beta_engine.experiment_gen2.held_weeks import row_of
    from beta_engine.experiment_gen2.history_lookup import _own_memos, decode_checkpoint_event
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.runtime_l5 import _event_model
    from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

    with paused_cyclic_gc(), _own_memos():  # those of a step would keep every event until its end
        event = decode_checkpoint_event(raw, _event_model)
        encoded = None if writer is None else writer.model(event)
        if encoded is None:
            encoded = u_text(event.model_dump(mode="json")).encode()
        if encoded != raw:
            raise ValueError("it is not stored as its canonical text")
        return row_of(event)


def _checked(digest):
    """In a child: the row in the form of an answer of ``load_readers``, otherwise None."""
    from beta_engine.experiment_gen2.native_encoding import configured_writer

    try:
        store = load_readers._store
        [raw] = [raw for _, raw in store.iter_utf8_bytes([digest])]
        row = canonical_row(raw, configured_writer(store))
        store.assert_same_file()
        return tuple(row), digest.encode(), None
    except Exception:  # the asking process repeats this event and reports its failure
        return None


class _HeldReaders(load_readers._LoadReaders):
    def __init__(self, source, digests, children):
        super().__init__(source, {}, {}, children)
        self.order = list(digests)
        try:
            for digest in digests:
                self.futures[digest] = self.pool.submit(_checked, digest)
        except Exception as failure:  # resource limits can prevent a process or its thread
            self.lost(failure)
        except BaseException:
            self.stop()
            raise


def _started(rt, digests):
    if (os.environ.get("SQUASH_GEN2_ARCHIVE_READERS") != "load" or len(digests) < MIN_EVENTS
            or type(rt.store) is not L5Store or rt.store.load_readers is not None or rt.store.db.in_transaction):
        return None
    from beta_engine.experiment_gen2 import match_workers
    from beta_engine.experiment_gen2.finals_ahead import give_way

    give_way(rt.store)
    match_workers.release(rt.store)  # they start again at a later slot
    held = None if other_helpers() else held_mib()
    if held is None:
        return None
    children = min(MAX_CHILDREN, (load_readers.TREE_MIB - PARENT_MIB - held) // CHILD_MIB,
                   reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB) - 1)
    return None if children < 1 else _HeldReaders(archive_workers.archive_of(rt), digests, children)


@contextmanager
def held_readers(rt, digests):
    """``answer(digest, check)`` of children for the block, or of nobody."""
    readers = None
    try:
        readers = _started(rt, digests)
    except Exception as failure:  # only help, this process decodes the same events
        logging.getLogger(__name__).warning("Gen II held readers not started: %s", type(failure).__name__)
    try:
        yield (lambda digest, check: None) if readers is None else readers.answer
    finally:
        if readers is not None:
            readers.stop()
