"""EXPERIMENT — DO NOT MERGE. Gen II-L2: segmented components over the Gen II-L ledger.

Gen II-L stored every component except the checkpoint events as one whole blob,
so every Week Transition re-stored the growing ``player_lifecycle`` /
``player_health_state`` lists and every command re-stored the whole Tour
(receipts, rankings, transitions, editions). L2 splits a component into

* a small **frame**: the component's canonical text with a sentinel string in
  place of each split part, and
* **parts**: either ``seq`` (a JSON list stored as a hash-linked chain of
  element entries; prefixes are shared between revisions) or ``sub`` (one
  value stored as its own content-addressed blob).

Header reference of a split component::

    {"frame": <digest>, "parts": [{"kind": "seq", "length": n, "link": l}
                                  | {"kind": "sub", "digest": d} | None, ...]}

aligned with ``SPLITS[name]`` (``None`` = the path was absent; the frame then
holds the original value). Any other component stays one blob digest.

The logical Saved payload is reassembled byte for byte; the ORIGINAL production
``content_hash`` is recomputed only by migration/audit (contract K-1).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
import zlib
import time

from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    G2IntegrityError,
    G2Store,
    VerifiedLineage,
    _ascii,
    sha,
    u_text,
)

FORMAT_L2 = "g2.ledger.l2.v1"
# Same tables and digests; every stored body is zlib(level 6) of the canonical
# bytes. Opt-in (``compress=True`` at creation); the plain L2 format is unchanged.
FORMAT_L2Z = "g2.ledger.l2z.v1"
MAX_BODY_BYTES = 256 * 1024 * 1024
HEADER_FORMAT_L2 = "g2.revision.l2.v1"
CP_KEY = "calendar_player_sporting_checkpoint"
TOUR_KEY = "calendar_tour_authority"
LIFECYCLE_KEY = "player_lifecycle"
HEALTH_KEY = "player_health_state"

SPLITS = {
    CP_KEY: (("seq", ("state", "events")), ("sub", ("state", "competition_root"))),
    TOUR_KEY: (
        ("seq", ("state", "editions")),
        ("seq", ("state", "rankings")),
        ("seq", ("state", "receipts")),
        ("seq", ("state", "transitions")),
    ),
    LIFECYCLE_KEY: (("seq", ("states",)),),
    HEALTH_KEY: (("seq", ("states",)),),
}


def sentinel(index: int) -> str:
    return "\x00g2:part:%d" % index


def sentinel_u(index: int) -> str:
    return json.dumps(sentinel(index), ensure_ascii=False)


# ----------------------------------------------------------------- split / render

def _get(value, path):
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return None, False
        value = value[key]
    return value, True


def _set(value, path, new):
    """Copy of ``value`` with ``path`` replaced (only the dicts on the path are copied)."""
    if not path:
        return new
    out = dict(value)
    out[path[0]] = _set(value[path[0]], path[1:], new)
    return out


def split_value(name, value):
    """(frame_value, [part or None]) where part = ("seq", [texts]) | ("sub", text)."""
    parts = []
    frame = value
    for index, (kind, path) in enumerate(SPLITS.get(name, ())):
        found, ok = _get(value, path)
        if not ok or (kind == "seq" and not isinstance(found, list)):
            parts.append(None)
            continue
        if kind == "seq":
            parts.append(("seq", [u_text(e) for e in found]))
        else:
            parts.append(("sub", u_text(found)))
        frame = _set(frame, path, sentinel(index))
    return frame, parts


def frame_segments(frame_text, present):
    """Split ``frame_text`` at each present sentinel; return [(text, index), ...] + tail.

    The sentinels occur in key order, which need not be ``SPLITS`` order.
    """
    found = []
    for index in present:
        token = sentinel_u(index)
        if frame_text.count(token) != 1:
            raise G2IntegrityError("Component frame lacks exactly one slot for a split part")
        found.append((frame_text.index(token), index, token))
    found.sort()
    segments, cursor = [], 0
    for position, index, token in found:
        segments.append((frame_text[cursor:position], index))
        cursor = position + len(token)
    return segments, frame_text[cursor:]


def render_pieces(frame_text, parts, enc=_ascii):
    """Yield the component's canonical text: frame with each part substituted.

    ``parts[i]`` is None, ("seq", [element texts]) or ("sub", text) (U-form).
    """
    present = [i for i, p in enumerate(parts) if p is not None]
    segments, tail = frame_segments(frame_text, present)
    for text, index in segments:
        yield enc(text)
        kind, body = parts[index]
        if kind == "sub":
            yield enc(body)
            continue
        yield "["
        for j, element in enumerate(body):
            yield ("," if j else "") + enc(element)
        yield "]"
    yield enc(tail)


def render_text(frame_text, parts, enc=str):
    return "".join(render_pieces(frame_text, parts, enc))


def ref_digests(ref):
    """Blob digests referenced by one component reference."""
    if isinstance(ref, str):
        return [ref]
    out = [ref["frame"]]
    out.extend(p["digest"] for p in ref["parts"] if p is not None and p["kind"] == "sub")
    return out


def ref_seqs(ref):
    if isinstance(ref, str):
        return []
    return [(i, p) for i, p in enumerate(ref["parts"]) if p is not None and p["kind"] == "seq"]


# ----------------------------------------------------------------- store

class L2Store(G2Store):
    """Same tables as Gen II-L, own format marker and header format."""

    def __init__(self, path, *, create=False, compress=False):
        import os

        if not create and not os.path.exists(path):
            raise FileNotFoundError(path)
        self.path = str(Path(path).resolve())
        self.db = sqlite3.connect(self.path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        from beta_engine.experiment_gen2.ledger import SCHEMA, Counters

        self.counters = Counters()
        if create:
            self.db.executescript(SCHEMA)
            self.db.execute("INSERT OR IGNORE INTO g2_meta VALUES ('format', ?)",
                            (FORMAT_L2Z if compress else FORMAT_L2,))
        fmt = self.db.execute("SELECT value FROM g2_meta WHERE key='format'").fetchone()
        if fmt is None or fmt[0] not in (FORMAT_L2, FORMAT_L2Z):
            raise G2IntegrityError("Not a Gen II-L2 store")
        self.compressed = fmt[0] == FORMAT_L2Z
        stat = os.stat(self.path)
        self.file_identity = (stat.st_dev, stat.st_ino)

    def fresh_reader(self):
        """A new read-only connection to the same file (empty SQLite page cache)."""
        reader = object.__new__(type(self))
        reader.path = self.path
        reader.db = sqlite3.connect(Path(self.path).as_uri() + "?mode=ro", uri=True, isolation_level=None)
        reader.counters = self.counters
        reader.compressed = self.compressed
        reader.file_identity = self.file_identity
        return reader

    def assert_same_file(self):
        """The path still names the file this connection opened (#2024 class).

        A file replaced or removed underneath an open connection would make
        every later write land in an orphaned inode: refuse instead.
        """
        import os

        try:
            stat = os.stat(self.path)
        except FileNotFoundError as exc:
            raise G2ConflictError("Gen II-L2 store file was removed underneath this runtime") from exc
        if (stat.st_dev, stat.st_ino) != self.file_identity:
            raise G2ConflictError("Gen II-L2 store file was replaced underneath this runtime; reopen")

    def _store_body(self, raw):
        return zlib.compress(raw, 6) if self.compressed else raw

    def _load_body(self, stored):
        if isinstance(stored, str):
            stored = stored.encode()
        if not self.compressed:
            return stored
        try:
            inflater = zlib.decompressobj()
            raw = inflater.decompress(stored, MAX_BODY_BYTES)
            if inflater.unconsumed_tail or not inflater.eof or inflater.unused_data:
                raise G2IntegrityError("Stored body is truncated, oversized or has trailing bytes")
        except zlib.error as exc:
            raise G2IntegrityError("Stored body does not decode") from exc
        return raw

    def read_header(self, run_id, revision_id, expected_root):
        row = self._row(
            "SELECT branch_id, sequence, root, header FROM g2_revisions WHERE run_id=? AND revision_id=?",
            (run_id, revision_id),
        )
        if row is None:
            raise G2IntegrityError(f"Revision {revision_id} is missing for this Run")
        branch_id, sequence, root, raw = row
        raw = raw.encode() if isinstance(raw, str) else raw
        self.counters.bytes_read += len(raw)
        self.counters.bytes_hashed += len(raw)
        if sha(raw) != root or root != expected_root:
            raise G2IntegrityError(f"Revision {revision_id} header does not match its bound root")
        header = json.loads(raw)
        if (
            header.get("format") != HEADER_FORMAT_L2
            or header.get("run_id") != run_id
            or header.get("revision_id") != revision_id
            or header.get("branch_id") != branch_id
            or header.get("sequence") != sequence
            or u_text(header).encode() != raw
        ):
            raise G2IntegrityError(f"Revision {revision_id} header identity is invalid")
        self.counters.headers_verified += 1
        return header

    def walk_chain(self, run_id, link, length, chain, *, collect):
        """Authenticate a chain; with ``collect`` return (bodies, links) in order."""
        bodies, links = [], []
        current, expected = link, length
        while current != GENESIS:
            known = chain.get(current)
            if known is not None and not collect:
                if known[0] != expected:
                    raise G2IntegrityError("Ledger link reused at another position")
                return bodies, links
            if expected < 1:
                raise G2IntegrityError("Ledger chain is longer than its declared length")
            seq, parent, body = self.verify_entry(run_id, current, expected_seq=expected)
            chain[current] = (seq, parent)
            if collect:
                bodies.append(body)
                links.append(current)
            current, expected = parent, expected - 1
        if expected != 0:
            raise G2IntegrityError("Ledger chain is shorter than its declared length")
        bodies.reverse()
        links.reverse()
        return bodies, links

    def verify_lineage(self, run_id, branch_id, *, head=None, collect_head_events=True):
        """Cold open: authenticate every distinct node reachable from the branch once."""
        headers = self.walk_headers(run_id, branch_id, head=head)
        digests = set()
        for _, _, header in headers:
            for ref in _refs(header):
                digests.update(ref_digests(ref))
        blobs = self.fetch_blobs(run_id, sorted(digests), {})
        lineage = VerifiedLineage(run_id, branch_id, headers, blobs)
        lineage.head_seqs = {}
        for name, ref in _named_refs(headers[0][2]):
            for index, part in ref_seqs(ref):
                lineage.head_seqs[(name, index)] = self.walk_chain(
                    run_id, part["link"], part["length"], lineage.chain, collect=True)
        for _, _, header in headers[1:]:
            for ref in _refs(header):
                for _, part in ref_seqs(ref):
                    self.walk_chain(run_id, part["link"], part["length"], lineage.chain, collect=False)
        return lineage

    def walk_headers(self, run_id, branch_id, *, head=None):
        """Authenticated revision headers from HEAD (first) to the root revision."""
        head_id, head_root = head if head is not None else self.branch_head(run_id, branch_id)
        headers = []
        rid, expected_root, child = head_id, head_root, None
        while rid is not None:
            header = self.read_header(run_id, rid, expected_root)
            if child is not None:
                if child["parent_revision_id"] != rid:
                    raise G2IntegrityError("Revision parent binding differs")
                if child["branch_id"] == header["branch_id"] and child["sequence"] != header["sequence"] + 1:
                    raise G2IntegrityError("Revision sequence is not contiguous")
            headers.append((rid, expected_root, header))
            child = header
            rid, expected_root = header["parent_revision_id"], header["parent_root"]
            if (rid is None) != (expected_root is None):
                raise G2IntegrityError("Revision parent root binding is incomplete")
        if headers[0][2]["branch_id"] != branch_id and head is None:
            raise G2IntegrityError("Branch pointer names a revision of another Branch")
        return headers

    def walk_links(self, run_id, link, length, chain):
        """Gen II-L4: authenticate a chain's STRUCTURE without reading bodies.

        Each row's link must equal ``link_of(run, parent, seq, entry_digest)``
        and positions must be contiguous; the body bytes are NOT checked here.
        The caller must read every returned link with ``verify_entry`` (which
        re-hashes the body against the bound digest) before using it. Returns
        (links, entry digests) in order.
        """
        from beta_engine.experiment_gen2.ledger import link_of

        links, digests, current, expected = [], [], link, length
        while current != GENESIS:
            if expected < 1:
                raise G2IntegrityError("Ledger chain is longer than its declared length")
            row = self._row("SELECT parent_link, seq, entry_digest FROM g2_entries WHERE run_id=? AND link=?",
                            (run_id, current))
            if row is None:
                raise G2IntegrityError(f"Ledger entry {current[:12]} is missing for this Run")
            parent, seq, digest = row
            if seq != expected or link_of(run_id, parent, seq, digest) != current:
                raise G2IntegrityError(f"Ledger entry {current[:12]} does not authenticate")
            chain[current] = (seq, parent)
            links.append(current)
            digests.append(digest)
            current, expected = parent, expected - 1
        if expected != 0:
            raise G2IntegrityError("Ledger chain is shorter than its declared length")
        links.reverse()
        digests.reverse()
        return links, digests

    def put_seq(self, run_id, links, start, texts):
        """Extend the chain whose first ``start`` links are ``links`` with ``texts``."""
        link = links[start - 1] if start else GENESIS
        if start:
            self.verify_entry(run_id, link, expected_seq=start)  # actual stored bytes, now
        out = list(links[:start])
        for seq, body in enumerate(texts, start=start + 1):
            link = self.put_entry(run_id, link, seq, body)
            out.append(link)
        return out


def _named_refs(header):
    for name, ref in header["components"]["content"].items():
        yield name, ref


def _refs(header):
    out = [d for d in header["components"]["top"].values() if d is not None]
    out.extend(header["components"]["content"].values())
    return out


# ----------------------------------------------------------------- assembly

def component_parts(ref, blobs, seqs):
    """(frame text, parts) of one reference; ``seqs[index]`` = element texts."""
    if isinstance(ref, str):
        return blobs[ref], []
    parts = []
    for index, part in enumerate(ref["parts"]):
        if part is None:
            parts.append(None)
        elif part["kind"] == "sub":
            parts.append(("sub", blobs[part["digest"]]))
        else:
            parts.append(("seq", seqs[index]))
    return blobs[ref["frame"]], parts


def payload_pieces_l2(header, blobs, seqs, *, enc=_ascii):
    """Exact Saved v2 payload text. ``seqs[(name, index)]`` = element texts."""
    top = header["components"]["top"]
    content = header["components"]["content"]
    yield "{"
    for i, key in enumerate(sorted(top)):
        yield ("," if i else "") + enc(u_text(key)) + ":"
        if key != "content":
            yield enc(blobs[top[key]])
            continue
        yield "{"
        for j, name in enumerate(sorted(content)):
            yield ("," if j else "") + enc(u_text(name)) + ":"
            ref = content[name]
            if isinstance(ref, str):
                yield enc(blobs[ref])
                continue
            frame, parts = component_parts(ref, blobs, {i: seqs[(name, i)] for i, _ in ref_seqs(ref)})
            yield from render_pieces(frame, parts, enc)
        yield "}"
    yield "}"


def compat_content_hash_l2(header, blobs, seqs) -> str:
    """The ORIGINAL production Saved content hash, streamed (audit/migration only)."""
    h = hashlib.sha256()
    h.update(('{"branch_id":%s,"change_summary":%s,"kind":%s,"parent_revision_id":%s,"payload":' % (
        _ascii(u_text(header["branch_id"])), _ascii(u_text(header["change_summary"])),
        _ascii(u_text(header["kind"])), _ascii(u_text(header["parent_revision_id"])))).encode())
    for piece in payload_pieces_l2(header, blobs, seqs):
        h.update(piece.encode())
    h.update((',"payload_schema_version":%s,"revision_id":%s,"run_id":%s,"sequence":%d}' % (
        _ascii(u_text(header["payload_schema_version"])), _ascii(u_text(header["revision_id"])),
        _ascii(u_text(header["run_id"])), header["sequence"])).encode())
    return h.hexdigest()


def put_component(store, run_id, name, value, prior=None):
    """Store one component value; returns (ref, {index: links}).

    ``prior`` = {index: (texts, links)} of the parent's chains (prefix sharing).
    """
    frame, parts = split_value(name, value)
    if not any(p is not None for p in parts):
        return store.put_blob(run_id, u_text(value)), {}
    ref = {"frame": store.put_blob(run_id, u_text(frame)), "parts": []}
    chains = {}
    for index, part in enumerate(parts):
        if part is None:
            ref["parts"].append(None)
        elif part[0] == "sub":
            ref["parts"].append({"kind": "sub", "digest": store.put_blob(run_id, part[1])})
        else:
            texts = part[1]
            old_texts, old_links = (prior or {}).get(index, ([], []))
            start = 0
            while start < min(len(texts), len(old_texts)) and texts[start] == old_texts[start]:
                start += 1
            links = store.put_seq(run_id, old_links, start, texts[start:])
            chains[index] = (texts, links)
            ref["parts"].append({"kind": "seq", "length": len(texts),
                                 "link": links[-1] if links else GENESIS})
    return ref, chains


# ----------------------------------------------------------------- one-time import

def import_run_l2(source_path, store: L2Store, *, run_id="run", check_production_hash=True, max_sequence=None):
    """Read a production Saved v2 Run READ-ONLY and materialize it as L2.

    Accepts a revision only if the reassembled text equals the production text
    byte for byte and the streamed compat hash equals the stored content hash.
    """
    from beta_engine.domain.run_revisions import saved_revision_content_hash
    from beta_engine.experiment_gen2.migrate import _production_payload_text

    started = time.perf_counter()
    conn = sqlite3.connect(Path(source_path).resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT revision_id, branch_id, sequence, parent_revision_id, kind, payload_schema_version, "
        "content_hash, payload_json, change_summary_json FROM branch_saved_revisions WHERE run_id=? "
        "ORDER BY sequence, revision_id", (run_id,)).fetchall()
    if max_sequence is not None:
        rows = [r for r in rows if r[2] <= max_sequence]
    by_id = {r[0]: r for r in rows}
    order, done = [], set()
    while len(order) < len(rows):
        progressed = False
        for r in rows:
            if r[0] in done or (r[3] is not None and r[3] not in done):
                continue
            if r[3] is not None and r[3] not in by_id:
                raise G2IntegrityError("Saved Revision parent is not in this Run")
            done.add(r[0])
            order.append(r)
            progressed = True
        if not progressed:
            raise G2IntegrityError("Saved Revision parent graph is cyclic")
    roots, chains_of, heads, stats = {}, {}, {}, {"revisions": 0, "logical_chars": 0}
    children = {}
    for r in rows:
        children[r[3]] = children.get(r[3], 0) + 1
    store.db.execute("BEGIN IMMEDIATE")
    try:
        for (rid, branch_id, sequence, parent, kind, schema, content_hash, payload_json, summary_json) in order:
            text = _production_payload_text(conn, run_id, payload_json)
            payload = json.loads(text)
            change_summary = json.loads(summary_json)
            if check_production_hash and saved_revision_content_hash(
                revision_id=rid, run_id=run_id, branch_id=branch_id, sequence=sequence,
                parent_revision_id=parent, kind=kind, payload_schema_version=schema,
                payload=payload, change_summary=change_summary,
            ) != content_hash:
                raise G2IntegrityError(f"Production content hash of {rid} does not authenticate")
            prior = chains_of.get(parent, {})
            top = {k: (None if k == "content" else store.put_blob(run_id, u_text(v))) for k, v in payload.items()}
            content, chains = {}, {}
            for name, value in payload["content"].items():
                ref, own = put_component(store, run_id, name, value, prior.get(name))
                content[name] = ref
                if own:
                    chains[name] = own
            header = {
                "format": HEADER_FORMAT_L2, "run_id": run_id, "revision_id": rid, "branch_id": branch_id,
                "sequence": sequence, "parent_revision_id": parent,
                "parent_root": roots[parent] if parent is not None else None,
                "kind": kind, "payload_schema_version": schema, "change_summary": change_summary,
                "components": {"top": top, "content": content},
            }
            blobs = store.fetch_blobs(run_id, sorted({d for ref in _refs(header) for d in ref_digests(ref)}), {})
            seqs = {(n, i): texts for n, own in chains.items() for i, (texts, _) in own.items()}
            if "".join(payload_pieces_l2(header, blobs, seqs)) != text:
                raise G2IntegrityError(f"Reassembled payload of {rid} differs from production bytes")
            if compat_content_hash_l2(header, blobs, seqs) != content_hash:
                raise G2IntegrityError(f"Compat content hash of {rid} differs")
            roots[rid] = store.put_revision(header)
            if children.get(rid):
                chains_of[rid] = chains
            if parent is not None:
                children[parent] -= 1
                if not children[parent]:
                    chains_of.pop(parent, None)
            stats["revisions"] += 1
            stats["logical_chars"] += len(text)
            heads[branch_id] = max(heads.get(branch_id, (0, None, 0)), (sequence, rid, len(text)))
        for branch_id, (_, rid, _) in sorted(heads.items()):
            store.move_branch(run_id, branch_id, rid, roots[rid])
        store.db.execute("COMMIT")
    except BaseException:
        store.db.execute("ROLLBACK")
        raise
    finally:
        conn.close()
    stats["seconds"] = round(time.perf_counter() - started, 3)
    stats["heads"] = {b: r for b, (_, r, _) in heads.items()}
    stats["head_chars"] = {b: n for b, (_, _, n) in heads.items()}
    stats["entries"] = store.db.execute("SELECT count(*), sum(length(body)) FROM g2_entries").fetchone()
    stats["blobs"] = store.db.execute("SELECT count(*), sum(length(body)) FROM g2_blobs").fetchone()
    return stats
