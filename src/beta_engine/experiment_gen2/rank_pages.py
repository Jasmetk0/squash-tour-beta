"""Opt-in L5 input digest over globally sorted, immutable per-Edition fragments.

This only encodes the ranking input. Every player and every historical result,
including expired ones, still enters the SHA-256 stream. A fragment cache
belongs to one runtime and one closed sequence, and never authorizes a result.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import heapq
import itertools
import json
import os
from types import MappingProxyType

from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported


@dataclass(frozen=True)
class _Fragment:
    edition: str
    body_hash: bytes | None
    encoded: bytes


@dataclass(frozen=True)
class _Archive:
    sequence: object
    root: str
    version: tuple
    calendar: bytes
    entries: MappingProxyType
    pages: tuple
    ids: frozenset
    durable: bool


class _DirectoryReader:
    def __init__(self, sink):
        self.sink = sink

    def get_json(self, digest):
        part = json.loads(_verified_text(self.sink, digest))
        if part.get("seq") != "tour.results" or part.get("kind") not in {"g2.l5.page.v1", "g2.l5.segment.v1"}:
            raise G2IntegrityError("Foreign ranking segment or page")
        return part


def _verified_text(sink, digest):
    value = sink.get_blob(digest)
    if digest in sink.pending and digest_text(value) != digest:
        raise G2IntegrityError("Ranking fragment differs from pending digest")
    return value


def _build(text, body_hash, meta, encode):
    entry = json.loads(text)
    if entry["calendar"] != meta:
        raise G2Unsupported("Run calendar changed after an Edition closed")
    eid, rows = entry["edition_id"], entry["results"]
    if not rows or any(row["edition_id"] != eid for row in rows):
        raise G2IntegrityError("Empty or foreign Edition ranking result")
    ordered = sorted(rows, key=lambda row: row["player_id"])
    if len({r["player_id"] for r in ordered}) != len(rows):
        raise G2IntegrityError("Duplicated player in closed Edition")
    # One official JSON call per Edition. Keep the inner bytes exactly as they
    # occur in the canonical results array, including escaped Unicode.
    return _Fragment(eid, body_hash, encode(ordered)[1:-1])


def _load(runtime, digest, old, meta, encode):
    if digest in runtime.sink.pending:
        return _build(_verified_text(runtime.sink, digest), None, meta, encode)
    store = runtime.store
    row = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
    if row is None:
        raise G2IntegrityError("Missing closed ranking fragment")
    body_hash = hashlib.sha256(row[0]).digest()
    if old is not None and old.body_hash == body_hash:
        return old
    return _build(store._inflate(digest, row[0]), body_hash, meta, encode)


def _wal_identity(path):
    try:
        wal = os.stat(path + "-wal")
    except FileNotFoundError:
        return None
    return wal.st_dev, wal.st_ino, wal.st_mtime_ns, wal.st_ctime_ns, wal.st_size


def _version(store):
    store.assert_same_file()
    stat = os.stat(store.path)
    return (store.db.execute("PRAGMA data_version").fetchone()[0], store.db.total_changes,
            stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, _wal_identity(store.path))


def _refresh(runtime, seq, old, meta, encode, version):
    digests = seq.element_digests(_DirectoryReader(runtime.sink))
    prior = old.entries if old else {}
    entries = {d: _load(runtime, d, prior.get(d), meta, encode) for d in digests}
    ids = frozenset(page.edition for page in entries.values())
    if len(ids) != len(digests):
        raise G2IntegrityError("Repeated closed ranking Edition")
    ordered = tuple(sorted((page.edition, page.encoded) for page in entries.values()))
    runtime.store.counters.segments_loaded += 1
    return _Archive(seq, seq.root, version, encode(meta), MappingProxyType(entries), ordered, ids,
                    not runtime.sink.pending)


def _pages(runtime, meta, encode):
    seq = runtime.closed["tour.results"]
    version = _version(runtime.store)
    old = getattr(runtime, "_rank_fragments", None)
    if old and (seq is not old.sequence or version[0] != old.version[0]):
        old = None  # Restore, newly decoded directory or an external SQLite write.
    if old and old.calendar != encode(meta):
        raise G2Unsupported("Run calendar changed after an Edition closed")
    if old and old.durable and not runtime.sink.pending and old.root == seq.root and version == old.version:
        return old
    return _refresh(runtime, seq, old, meta, encode, version)


def _window(results, excluded, encode):
    items = sorted((row for row in results if row.edition_id not in excluded),
                   key=lambda row: (row.edition_id, row.player_id))
    for eid, group in itertools.groupby(items, key=lambda row: row.edition_id):
        rows = [row.model_dump(mode="json") for row in group]
        yield eid, encode(rows)[1:-1]


def ranking_digest(runtime, kwargs, encode):
    meta = kwargs["run_calendar"].to_metadata()
    archive = _pages(runtime, meta, encode)
    window = _window(kwargs["results"], archive.ids, encode)
    players = [p.model_dump(mode="json") for p in sorted(kwargs["players"], key=lambda p: p.player_id)]
    digest = hashlib.sha256(b'{"players":' + encode(players) + b',"results":[')
    for index, (_, chunk) in enumerate(heapq.merge(archive.pages, window)):
        if index:
            digest.update(b",")
        digest.update(chunk)
    digest.update(b'],"run_calendar":' + encode(meta) + b"}")
    sequence = runtime.closed["tour.results"]
    if (archive.version != _version(runtime.store) or sequence is not archive.sequence
            or sequence.root != archive.root):
        raise G2ConflictError("Ranking history changed while computing its fingerprint")
    runtime._rank_fragments = archive
    return digest.hexdigest()
