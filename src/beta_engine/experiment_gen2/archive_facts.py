"""Opt-in: what one process already knows about texts of the closed history.

Opening a career and every Restore strictly validate the same archived slots and
receipts again, although only a few of them hold what the check looks for. This
memo keeps the small answer of a completed strict validation: which matches an
event holds and which Editions a receipt completes. It never keeps a model, a
result or an award.

* The key is the model that decoded the text and the SHA-256 digest of the text.
  Every use still reads the row and proves its digest again, so a fact only ever
  describes exactly these bytes.
* A fact is learned only after the ordinary strict decoder accepted the text.
  A failure is never remembered, so a damaged text fails every time.
* A fact can only show that a text does not hold what is wanted. Whatever is
  wanted is always decoded, validated and compared again.
* Facts live as long as the open store object, never on disk. A new process
  validates everything itself. A Replay neither uses nor creates them.

The same switch lets one runtime remember, until it loads a HEAD again, which past
Finals have their archived admission and Draw receipts. Otherwise every
transition reads and decodes them for each finished season again.

What it gives up: a Reopen or Restore on the same open store no longer decodes
an unwanted text a second time. That second decoding could only differ after a
fault of the running process itself, because the bytes are proven to be equal.

``SQUASH_GEN2_ARCHIVE_FACTS=1`` enables it. ``verify`` decodes everything as
without the memo and fails if an answer differs from the remembered one.
"""

import os
from typing import NamedTuple

from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_ARCHIVE_FACTS"


class _Event(NamedTuple):
    owner: tuple
    match_ids: frozenset


class _Receipt(NamedTuple):
    command_id: str
    completed: frozenset


class ArchiveFacts:
    def __init__(self):
        self.verify = False
        self._facts = {}

    def _learn(self, model, digest, fact):
        if self._facts.setdefault((model, digest), fact) != fact:
            raise G2IntegrityError("Closed history gives another answer than its earlier validation")

    def _known(self, model, digest):
        return None if self.verify else self._facts.get((model, digest))

    def learn_event(self, rt, model, digest, match_ids):
        """Record an event that was decoded and checked to belong to this Run and Branch."""
        self._learn(model, digest, _Event((rt.run_id, rt.branch_id), frozenset(match_ids)))

    def _match_ids(self, rt, model, digest):
        fact = self._known(model, digest)
        return fact.match_ids if fact is not None and fact.owner == (rt.run_id, rt.branch_id) else None

    def event_without(self, rt, model, digest, wanted):
        """True when this exact text is a valid event of this owner without a wanted match."""
        match_ids = self._match_ids(rt, model, digest)
        return match_ids is not None and match_ids.isdisjoint(wanted)

    def unproven_events(self, rt, model, digests, wanted):
        """The events still worth validating ahead: none once known events hold everything wanted."""
        known = {digest: self._match_ids(rt, model, digest) for digest in digests}
        if wanted <= frozenset().union(*(ids for ids in known.values() if ids is not None)):
            return frozenset()
        return frozenset(digest for digest, ids in known.items() if ids is None)

    def learn_receipt(self, model, digest, receipt):
        completed = receipt.result.get("completed_editions", {})
        if type(completed) is dict:
            self._learn(model, digest, _Receipt(receipt.command_id, frozenset(completed)))

    def command_id(self, model, digest):
        """The command of a receipt with exactly this text, or None while it is unknown."""
        fact = self._known(model, digest)
        return None if fact is None else fact.command_id

    def receipt_without(self, model, digest, editions):
        """True when this exact text is a valid receipt that completes none of the Editions."""
        fact = self._known(model, digest)
        return fact is not None and fact.completed.isdisjoint(editions)


def archive_facts(rt):
    """The memo of the runtime's open store, or None where every text is decoded again."""
    mode = os.environ.get(FLAG)
    if mode not in {"1", "verify"} or rt._replay or rt.sink.pending:
        return None
    store = rt.store
    if store.archive_facts is None:
        store.archive_facts = ArchiveFacts()
    store.archive_facts.verify = mode == "verify"
    return store.archive_facts
