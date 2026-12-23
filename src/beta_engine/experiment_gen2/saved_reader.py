"""Keep the reader of a Saved revision between two Admin pages.

Every page of a Saved ranking, player, tournament or match opened the whole
revision again, together with a new proof of all past Entry decisions and
Finals. The time of one click therefore grew with the career. This opt-in
module serves such a page

* from the open career itself when the page belongs to its clean Saved HEAD,
* otherwise from one kept reader of the older revision.

An older revision is authenticated and strictly decoded as before, except for
``verify_live_sources``: whether past Draws and Finals still follow from their
archived receipts is proven when the career is opened, by Restore, Fork and the
audit, not again for a page that only shows them. Such a reader never leaves
this module, so nothing can be restored, forked or simulated from it.

A kept reader is bound to the file, the Branch HEAD and both SQLite change
counters. Any write, also one by this process, discards it. At most one is
kept, and the Admin drops it before a command.

Two pages of one Edition need the same evidence, for example its results and its
matches. ``shown`` keeps a few such values under the same binding.
"""

import os
from contextlib import contextmanager

from beta_engine.experiment_gen2.ledger import G2ConflictError

FLAG = "SQUASH_GEN2_SAVED_READER"
MAX_SHOWN = 8
MAX_PROVEN = 64
_proven = {}  # exact Saved revisions whose complete load succeeded in this process


def enabled():
    return os.environ.get(FLAG) == "1"


def _position(runtime):
    store = runtime.store
    store.assert_same_file()
    return (store.db.total_changes, store.db.execute("PRAGMA data_version").fetchone()[0],
            tuple(store.branch_head(runtime.run_id, runtime.pointer_id)))


def shown(probe, key, build):
    """One value that several pages of this reader show. Callers never change it."""
    if probe.shown_facts is None:
        return build()
    facts = probe.shown_facts
    if key not in facts:
        value = build()
        while len(facts) >= MAX_SHOWN:
            facts.pop(next(iter(facts)))
        facts[key] = value
    return facts[key]


def _is_live(runtime, owner, saved):
    """The open career still is exactly this Saved revision, with nothing unsaved."""
    return (saved == (runtime.head_id, runtime.head_root) and owner == (runtime.branch_id, runtime.pointer_id)
            and not runtime.pending and not runtime.sink.pending and runtime.signed is runtime.state
            and runtime.saved is runtime.cp)


def drop(runtime):
    """Free the kept reader. It is only a cache, so this is always safe."""
    runtime.shown_facts = runtime.shown_at = None
    kept, runtime.kept_reader = runtime.kept_reader, None
    if kept is not None:
        _close(kept[1])


def _close(probe):
    probe.close()
    probe.cp_hash = probe.receipt_ids = None  # free the history now, without a cyclic collection


def load_shown(runtime, head):
    """Load one Saved revision for a public page of a store that no Admin has open.

    Whether its Draws and Finals follow from their receipts depends only on the
    content of this exact root, so one process proves each revision once. Every
    later load still authenticates and strictly decodes the revision.
    """
    key = (runtime.run_id, runtime.pointer_id, runtime.branch_id, *head)
    runtime.display_only = enabled() and key in _proven
    runtime._load_head(semantic=True, head=head)
    if enabled():
        _proven[key] = None
        while len(_proven) > MAX_PROVEN:
            _proven.pop(next(iter(_proven)))


def _open(runtime, sporting, pointer, saved):
    probe = type(runtime)(runtime.store, runtime.run_id, sporting, pointer=pointer)
    probe.borrows_heap = probe.display_only = True
    probe.shown_facts = {}
    try:
        probe._load_head(semantic=True, head=saved)
    except BaseException:
        _close(probe)
        raise
    return probe


@contextmanager
def saved_reader(runtime, sporting, pointer, saved):
    """A read-only view of one ancestor that the caller found in the authenticated lineage."""
    if runtime.store.db.in_transaction:
        raise G2ConflictError("Saved history cannot be read inside a transaction")
    if _is_live(runtime, (sporting, pointer), saved):
        runtime._check_head()
        position = _position(runtime)
        if runtime.shown_at != position:
            runtime.shown_facts, runtime.shown_at = {}, position
        yield runtime
        return
    key = (_position(runtime), sporting, pointer, saved)
    kept = runtime.kept_reader
    if kept is None or kept[0] != key:
        drop(runtime)
        kept = runtime.kept_reader = key, _open(runtime, sporting, pointer, saved)
    try:
        yield kept[1]
        if _position(runtime) != key[0]:
            raise G2ConflictError("Saved history changed while reading an older revision")
    except BaseException as exc:
        # A plain ValueError refuses the request (an unknown player, a page past the end).
        if type(exc) is not ValueError:
            drop(runtime)
        raise
