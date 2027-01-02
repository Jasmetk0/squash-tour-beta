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
kept, and the Admin drops it before a command. When moving to another older
revision of the same unchanged position and owner, the reader may lend its
strictly decoded events to the replacement. Commands do not take this loan.

Two pages of one Edition need the same evidence, for example its results and its
matches. ``shown`` keeps a few such values under the same binding.
"""

import os
from contextlib import contextmanager

from beta_engine.experiment_gen2 import strict_events
from beta_engine.experiment_gen2.archive_facts import prove_reads, record_reads
from beta_engine.experiment_gen2.ledger import G2ConflictError

FLAG = "SQUASH_GEN2_SAVED_READER"
MAX_SHOWN = 8
MAX_PROVEN = 64
_proven = {}  # exact Saved revisions whose complete load succeeded in this process
_public_facts = {}  # the newest Viewer revisions: exact key -> shown facts
MAX_PUBLIC = 2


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


def shown_verified(probe, key, build):
    """Keep the projection, checking the same archived rows on every page."""
    store = getattr(probe, "store", None)
    if store is None or probe.shown_facts is None:
        return shown(probe, key, build)

    def project():
        with record_reads(store) as reads:
            return build(), reads

    known = key in probe.shown_facts
    value, reads = shown(probe, key, project)
    if known:
        prove_reads(store, reads)
    return value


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


def _replaced(runtime, key):
    """Collect a local decode loan, then close the preceding reader before loading."""
    kept = runtime.kept_reader
    try:
        # A change in the file position or owner ends the previous reader's loan.
        previous = kept[1] if kept is not None and kept[0][:3] == key[:3] else None
        return strict_events.events_beside(runtime, previous)
    finally:
        del kept
        drop(runtime)


def _close(probe):
    probe.close()
    probe.cp_hash = probe.receipt_ids = None  # free the history now, without a cyclic collection


def _revision_key(runtime, head):
    return (str(runtime.store.path), runtime.store.file_identity,
            runtime.run_id, runtime.pointer_id, runtime.branch_id, *head)


def _prove(key):
    _proven[key] = None
    while len(_proven) > MAX_PROVEN:
        _proven.pop(next(iter(_proven)))


def vouch(runtime, opened_version):
    """The Saved HEAD of the open career needs no second proof for the Viewer.

    The career proved all its past Draws and Finals when it was opened, and
    every later Save came from its own strict commands. A write by anyone else
    since then (``opened_version`` is its ``data_version``) ends that promise.
    Returns whether it holds, so that the career may also answer the page itself.
    """
    if (enabled() and runtime._semantic and not (runtime.display_only or runtime._half_adopted or runtime._replay)
            and runtime.store.db.execute("PRAGMA data_version").fetchone()[0] == opened_version):
        _prove(_revision_key(runtime, (runtime.head_id, runtime.head_root)))
        return True
    return False


def load_shown(runtime, head, *, ancestor=False):
    """Load one Saved revision for a public page, in a reader that ends with the page.

    Whether its Draws and Finals follow from their receipts depends only on the
    content of this exact root, so one process proves a HEAD once. Every later
    load still authenticates and strictly decodes the revision. An ``ancestor``
    comes from the authenticated lineage of a HEAD loaded just before, and is
    shown under the same terms as an older revision in the Admin.
    """
    if not enabled():
        runtime._load_head(semantic=True, head=head)
        return
    key = _revision_key(runtime, head)
    runtime.display_only = ancestor or key in _proven
    runtime._load_head(semantic=True, head=head)
    if not runtime.display_only:
        _prove(key)
    # The newest key last. A page of an older revision loads its HEAD first, so two keep both.
    facts = _public_facts[key] = _public_facts.pop(key, {})
    while len(_public_facts) > MAX_PUBLIC:
        _public_facts.pop(next(iter(_public_facts)))
    runtime.shown_facts = facts


def _open(runtime, sporting, pointer, saved, decoded):
    probe = type(runtime)(runtime.store, runtime.run_id, sporting, pointer=pointer)
    probe.borrows_heap = probe.display_only = True
    probe.shown_facts = {}
    probe.decoded_before = decoded
    del decoded  # release the unused events when the target window is narrowed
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
        del kept  # no local reference may keep the previous full reader alive
        kept = runtime.kept_reader = key, _open(runtime, sporting, pointer, saved, _replaced(runtime, key))
    try:
        yield kept[1]
        if _position(runtime) != key[0]:
            raise G2ConflictError("Saved history changed while reading an older revision")
    except BaseException as exc:
        # A plain ValueError refuses the request (an unknown player, a page past the end).
        if type(exc) is not ValueError:
            drop(runtime)
        raise
