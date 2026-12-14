"""Read the closed ranking inputs from the authenticated sequence in its original order.

A projection retains only the last ordered digest vector and its immutable output.
An extension may reuse the expensive decoding of that prefix, never its position
alone. A new SQLite view must authenticate every stored body again. Uncommitted
inputs never get a reusable read stamp.
"""

from __future__ import annotations

import heapq
import json
from dataclasses import dataclass

from beta_engine.experiment_gen2 import k27
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported


@dataclass(frozen=True)
class Projection:
    stamp: tuple | None
    context: bytes
    digests: tuple
    value: tuple


def _stamp(rt, seq):
    store = rt.store
    store.assert_same_file()
    db = store.db
    revision = (getattr(rt, "head_id", None), getattr(rt, "head_root", None))
    version = db.execute("PRAGMA data_version").fetchone()[0]
    return (db, version, db.total_changes, db.in_transaction, rt.run_id, rt.pointer_id,
            rt.branch_id, revision, seq.name, seq.base, seq.root)


class _Reader:
    """L5Store authenticates inflated bodies. Verify staged bodies as well."""

    def __init__(self, sink):
        self.sink = sink

    def get_blobs(self, keys):
        bodies = self.sink.get_blobs(keys)
        for key in keys:
            if key in self.sink.pending and digest_text(bodies[key]) != key:
                raise G2IntegrityError("Staged closed ranking input does not match its digest")
        return bodies


def _suffix(reader, keys, skip):
    for start in range(0, len(keys), 500):
        batch = keys[start:start + 500]
        texts = reader.get_blobs(batch)
        for index, key in enumerate(batch, start):
            if index >= skip:
                yield texts[key]


def _projection(rt, name, prior, context, extend):
    seq = rt.closed[name]
    if seq.name != name:
        raise G2IntegrityError("Foreign closed ranking sequence")
    before = _stamp(rt, seq)
    reusable = not rt.store.db.in_transaction and not rt.sink.pending
    if prior and prior.context == context and reusable and before == prior.stamp:
        return prior
    reader = _Reader(rt.sink)
    keys = tuple(k27._directory_digests(seq, reader))
    if prior and (prior.context != context or keys[:len(prior.digests)] != prior.digests):
        prior = None
    skip = len(prior.digests) if prior else 0
    value = extend(prior.value if prior else (), _suffix(reader, keys, skip))
    if before != _stamp(rt, seq) or rt.closed[name] is not seq:
        raise G2ConflictError("Closed ranking inputs changed during projection")
    rt.store.counters.segments_loaded += 1
    return Projection(before if reusable else None, context, keys, value)


def submissions(rt, prior):
    from beta_engine.domain.tournaments.application_submission_authority import (
        TournamentApplicationSubmissionAuthority as Submission,
    )

    def decode(existing, suffix):
        return existing + tuple(Submission.model_validate_json(text) for text in suffix)

    return _projection(rt, "tour.submissions", prior, b"", decode)


def results(rt, prior, meta, encode):
    def decode(existing, suffix):
        items, editions = existing or ((), frozenset())
        additions, ids = [], set()
        for text in suffix:
            entry = json.loads(text)
            if entry["calendar"] != meta:
                raise G2Unsupported("Run calendar changed after an Edition closed (re-derivation not implemented)")
            ids.add(entry["edition_id"])
            additions.extend((r["edition_id"], r["player_id"], encode(r)) for r in entry["results"])
        if not additions:
            return items, editions.union(ids)
        additions.sort(key=lambda row: row[:2])
        return tuple(heapq.merge(items, additions, key=lambda row: row[:2])), editions.union(ids)

    return _projection(rt, "tour.results", prior, encode(meta), decode)
