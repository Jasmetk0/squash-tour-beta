"""Opt-in: what one process already knows about texts of the closed history.

Opening a career and every Restore strictly validate the same archived slots and
receipts again, although only a few of them hold what the check looks for. This
memo keeps the small answer of a completed strict validation: which matches an
event holds and which Editions it is about, which Editions a receipt completes,
and the week and fingerprint of a published ranking. It never keeps a model, a result or an award.

* The key is the model that decoded the text and the SHA-256 digest of the text.
  Every use still reads the row and proves its digest again, so a fact only ever
  describes exactly these bytes. A row whose stored, compressed bytes are equal
  to those that were inflated and compared before needs no second inflation.
* A fact is learned only after the ordinary strict decoder accepted the text,
  except for the events of the second switch below.
  A failure is never remembered, so a damaged text fails every time.
* A fact can only show that a text does not hold what is wanted. Whatever is
  wanted is always decoded, validated and compared again. When a Saved Finals
  decision is repeated, only the *other* matches of its event are left out.
* Facts live as long as the open store object, never on disk. A new process
  validates everything itself. A Replay neither uses nor creates them.

For single-command lookups a separate bounded index remembers only a
literal prefix of previously authenticated UTF-8. It accelerates the
same startswith test the reader already makes before validation. A
prefix is never a fact about a parsed receipt. Even an invalid receipt
can have a prefix, and requesting it still runs the original decoder.

What it gives up: a Reopen or Restore on the same open store no longer decodes
an unwanted text a second time. That second decoding could only differ after a
fault of the running process itself, because the bytes are proven to be equal.

``SQUASH_GEN2_ARCHIVE_FACTS=1`` enables it. ``verify`` decodes everything as
without the memo and fails if an answer differs from the remembered one.

``SQUASH_GEN2_CLOSING_FACTS=1`` adds, outside the profile, the events that a
transition of this process moves to the closed history. The process holds their
validated models and has just made the text and its digest from them. Which matches
they hold is then known without decoding the text again before Finals admission.
Such a fact only shows that an event holds nothing wanted. An event with a wanted
match is still decoded completely, also when a Saved decision is repeated.
What it gives up beyond the above: a text that differs from its own model would not
be noticed by an admission, Restore or Reopen on the same open store, but by the
next process that validates this part of the history.
"""

import os
from typing import NamedTuple

from beta_engine.experiment_gen2.l5store import _authenticated_bytes, packed_digest
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_ARCHIVE_FACTS"
CLOSING_FLAG = "SQUASH_GEN2_CLOSING_FACTS"
_PACKED_LIMIT = 50_000  # rows whose encoding one open store remembers


class _Event(NamedTuple):
    owner: tuple
    match_ids: frozenset


class _Receipt(NamedTuple):
    command_id: str
    completed: frozenset


class _Ranking(NamedTuple):
    owner: tuple
    ordinal: int
    week: tuple
    fingerprint: str


class ArchiveFacts:
    def __init__(self):
        self.verify = False
        self._facts = {}
        self._undecoded = set()  # digests of facts from a model of this process, not from its text
        self._receipt_prefixes = {}
        self._packed = {}  # digest -> digest of the stored bytes that were inflated and proven
        self._editions = {}  # digest -> the Editions of its text, see history_lookup.named_editions

    def _learn(self, model, digest, fact):
        if self._facts.setdefault((model, digest), fact) != fact:
            raise G2IntegrityError("Closed history gives another answer than its earlier validation")

    def _known(self, model, digest):
        return None if self.verify else self._facts.get((model, digest))

    def learn_event(self, rt, model, digest, match_ids):
        """Record an event that was decoded and checked to belong to this Run and Branch."""
        self._learn(model, digest, _Event((rt.run_id, rt.branch_id), frozenset(match_ids)))
        self._undecoded.discard(digest)

    def learn_closed_event(self, rt, model, digest, match_ids):
        """Record an event of this Run and Branch from the model that made exactly this text."""
        known = (model, digest) in self._facts
        self._learn(model, digest, _Event((rt.run_id, rt.branch_id), frozenset(match_ids)))
        if not known:
            self._undecoded.add(digest)

    def learn_editions(self, digest, editions):
        """Record what an authenticated text is about. It says nothing about the validity of this text."""
        if editions is not None and self._editions.setdefault(digest, editions) != editions:
            raise G2IntegrityError("Closed history gives another answer than its earlier reading")

    def editions(self, digest):
        """The Editions of exactly this text, none for the boundary between two weeks, None while unknown."""
        return None if self.verify else self._editions.get(digest)

    def learn_packed(self, digest, packed):
        if len(self._packed) >= _PACKED_LIMIT:
            self._packed.clear()
        self._packed[digest] = packed

    def prove_row(self, store, digest):
        """Read the row again and prove that it still holds exactly this text."""
        body = store._read_blob_body(digest)
        packed = packed_digest(body)
        if self._packed.get(digest) != packed:
            _authenticated_bytes(digest, body)
            store.counters.blobs_read += 1
        else:
            store.counters.blob_exact_reuses += 1
        store._note_proof(digest, packed)

    def _match_ids(self, rt, model, digest):
        fact = self._known(model, digest)
        return fact.match_ids if fact is not None and fact.owner == (rt.run_id, rt.branch_id) else None

    def event_without(self, rt, model, digest, wanted):
        """True when this exact text is a valid event of this owner without a wanted match."""
        match_ids = self._match_ids(rt, model, digest)
        return match_ids is not None and match_ids.isdisjoint(wanted)

    def wanted_in_event(self, rt, model, digest, wanted):
        """Which wanted matches this exact text holds, None while that is unknown.

        An event with a wanted match also counts as unknown until its text was decoded.
        """
        match_ids = self._match_ids(rt, model, digest)
        found = None if match_ids is None else match_ids.intersection(wanted)
        return None if found and digest in self._undecoded else found

    def unproven_events(self, rt, model, digests, wanted):
        """The events still worth validating ahead: none once known events hold everything wanted."""
        known = {digest: self._match_ids(rt, model, digest) for digest in digests}
        if wanted <= frozenset().union(*(ids for ids in known.values() if ids is not None)):
            return frozenset()
        return frozenset(digest for digest, ids in known.items() if ids is None)

    def note_receipt_prefix(self, digest, text):
        """Cache only the command discriminator, never a parsed receipt."""
        member = '{"command_id":"'
        if not text.startswith(member):
            return
        end = text.find('",', len(member), 256)
        if end == -1:
            return
        prefix = text[:end + 2]
        if len(self._receipt_prefixes) >= 1024:
            self._receipt_prefixes.clear()
        if self._receipt_prefixes.setdefault(digest, prefix) != prefix:
            raise G2IntegrityError("Closed receipt changed its command prefix")

    def can_skip_receipt_text(self, digest, wanted):
        """A miss is conclusive only when the two literal prefixes disagree.

        An escaped quote may truncate the hint. A partial match never
        rules out a command. None requests authentication alone.
        """
        prefix = self._receipt_prefixes.get(digest)
        if self.verify or prefix is None:
            return False
        return wanted is None or not (prefix.startswith(wanted) or wanted.startswith(prefix))

    def learn_receipt(self, model, digest, receipt):
        self.learn_completions(model, digest, receipt.command_id, receipt.result.get("completed_editions", {}))

    def learn_completions(self, model, digest, command_id, completed):
        """``learn_receipt`` of a receipt that was validated without keeping the rest of it."""
        if type(completed) is dict:
            self._learn(model, digest, _Receipt(command_id, frozenset(completed)))

    def command_id(self, model, digest):
        """The command of a receipt with exactly this text, or None while it is unknown."""
        fact = self._known(model, digest)
        return None if fact is None else fact.command_id

    def learn_ranking(self, rt, model, digest, ordinal, snapshot):
        """Record a publication that was validated and checked to belong to this Run and Branch."""
        self._learn(model, digest, _Ranking(
            (rt.run_id, rt.branch_id), ordinal, (snapshot.week.season_index, snapshot.week.week), snapshot.fingerprint))

    def ranking(self, rt, model, digest):
        """The fact about the publication with exactly this text, or None while unknown."""
        fact = self._known(model, digest)
        return fact if fact is not None and fact.owner == (rt.run_id, rt.branch_id) else None

    def receipt_without(self, model, digest, editions):
        """True when this exact text is a valid receipt that completes none of the Editions."""
        fact = self._known(model, digest)
        return fact is not None and fact.completed.isdisjoint(editions)


def archive_facts(rt):
    """The memo of the runtime's open store, or None where every text is decoded again."""
    facts = _memo(rt)
    return None if facts is None or rt.sink.pending else facts


def _memo(rt):
    mode = os.environ.get(FLAG)
    if mode not in {"1", "verify"} or rt._replay:
        return None
    store = getattr(rt, "store", None)
    if store is None:  # a runtime without a saved career, in tests only
        return None
    if store.archive_facts is None:
        store.archive_facts = ArchiveFacts()
    store.archive_facts.verify = mode == "verify"
    return store.archive_facts


def learn_closed_events(rt, model, events, digests):
    """Remember which matches the events hold that this process closes now.

    The digest is that of the text. If the step is never saved, no row has it
    and nobody can ask for it.
    """
    if os.environ.get(CLOSING_FLAG) != "1" or (facts := _memo(rt)) is None:
        return
    for event, digest in zip(events, digests, strict=True):
        source = getattr(event, "advance", event)
        if (source.run_id, source.branch_id) == (rt.run_id, rt.branch_id):
            facts.learn_closed_event(rt, model, digest,
                                     (match.match_id for match in getattr(event, "accepted", ()) or ()))
