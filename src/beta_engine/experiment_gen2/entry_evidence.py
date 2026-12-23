"""Small facts of authenticated decision receipts, reused by later live Draws.

Every Draw of a week proves each applicant's original decision slot. That
decodes and validates the same complete Saved receipts, often about a megabyte
each, once per Draw, and again in the following weeks. What a Draw needs from
one receipt is small and is a pure function of its exact content.

This memo belongs to one open runtime and never replaces a source check:

* The receipt is located in the authenticated directory again and every row up
  to it is read and compared with its digest again. A receipt still in the
  working window is compared by its complete current canonical content.
* Only facts built from exactly that content, for the same Portfolio, are
  returned. Any difference decodes and validates the receipt as usual.
* The retained rows are guarded by a digest of their current values.
* A reloaded Saved head starts empty. The number of receipts is bounded, and
  only the newest complete application lists are kept: one holds about 82,600
  applications (97 MiB) in S2 W6, and only the previous slot's is read again.

``SQUASH_GEN2_ENTRY_EVIDENCE_REUSE=1`` enables it; ``verify`` also rebuilds
every reused fact in full and rejects a difference.

A replay audit keeps its own full decodes unless
``SQUASH_GEN2_REPLAY_READ_REUSE`` (same values) is set. Its memo
starts empty, so every fact comes from a receipt that this same replay has
decoded in full, and every rebuilt revision is still compared byte for byte.
"""

import hashlib
import os
from collections import OrderedDict
from typing import NamedTuple

from pydantic import BaseModel

from beta_engine.domain.canonical_records import canonical_bytes, dumped_bytes
from beta_engine.domain.tournaments.entry_portfolio import read_entry_portfolio_result
from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_ENTRY_EVIDENCE_REUSE"
NEWEST = {"applications": 2}  # fact name -> how many of them to keep


def result_format(rt):
    """The Entry result format frozen in this career; None is the v1 result."""
    return getattr(getattr(rt, "world", None), "entry_result_format", None)


def read_result(rt, entry):
    """One decision's portfolio result, in exactly the format its career owns."""
    return read_entry_portfolio_result(canonical_bytes(entry["portfolio_result"]), result_format(rt))


class _Fact(NamedTuple):
    source: str
    portfolio: str
    value: tuple
    guard: str


def _guard(value):
    digest = hashlib.sha256()

    def add(item):
        if isinstance(item, tuple):
            digest.update(b"(")
            for child in item:
                add(child)
            digest.update(b")")
        elif isinstance(item, BaseModel):
            digest.update(dumped_bytes(item))
        else:
            digest.update(canonical_bytes(item))

    add(value)
    return digest.hexdigest()


class EntryEvidence:
    def __init__(self, *, limit=64, verify=False):
        self.limit, self.verify = limit, verify
        self.hits = self.misses = 0
        self._facts = OrderedDict()  # (command, fact name) -> _Fact
        self._rows = {}  # command -> digest of its archived receipt row

    def __len__(self):
        return len(self._facts)

    def _source(self, rt, command_id):
        """Identity of the receipt's exact current content, or None when unknown."""
        for row in rt.signed.receipts:
            if row.command_id == command_id:
                return "window:" + hashlib.sha256(canonical_bytes(row.result)).hexdigest()
        digest = self._rows.get(command_id)
        if digest is not None and history_lookup.reread_receipt(rt, command_id, digest):
            return "archive:" + digest
        return None

    def _entry(self, rt, command_id, bind):
        """The ordinary strict decode, together with the source it came from."""
        for row in rt.signed.receipts:
            if row.command_id == command_id:
                return self._source(rt, command_id), bind(row)
        digest, row = rt.history_receipt_row(command_id)
        entry = bind(row)
        self._rows[command_id] = digest
        return "archive:" + digest, entry

    def fact(self, rt, command_id, name, portfolio, bind, build):
        """``build(bind(receipt))``; ``bind`` checks presence and Portfolio owner."""
        known = self._facts.get((command_id, name))
        if (known is not None and known.portfolio == portfolio
                and known.source == self._source(rt, command_id) and _guard(known.value) == known.guard):
            if self.verify and build(self._entry(rt, command_id, bind)[1]) != known.value:
                raise G2IntegrityError("Reused Entry evidence differs from its Saved receipt")
            self.hits += 1
            self._facts.move_to_end((command_id, name))
            return known.value
        self.misses += 1
        source, entry = self._entry(rt, command_id, bind)
        value = build(entry)
        self._facts[command_id, name] = _Fact(source, portfolio, value, _guard(value))
        self._facts.move_to_end((command_id, name))
        same = [key for key in self._facts if key[1] == name]
        for key in same[:-NEWEST.get(name, self.limit)]:
            self._drop(key)
        while len(self._facts) > self.limit:
            self._drop(next(iter(self._facts)))
        return value

    def _drop(self, key):
        del self._facts[key]
        if not any(command == key[0] for command, _ in self._facts):
            self._rows.pop(key[0], None)


def active(rt):
    """The runtime's memo for one command, or None for the ordinary path."""
    replay = getattr(rt, "_replay", None)
    if replay is None:
        return None
    mode = os.environ.get(history_lookup.REPLAY_FLAG if replay else FLAG)
    if mode not in {"1", "verify"}:
        return None
    memo = getattr(rt, "_entry_evidence", None)
    if memo is None or memo.verify != (mode == "verify"):
        memo = rt._entry_evidence = EntryEvidence(verify=mode == "verify")
    return memo
