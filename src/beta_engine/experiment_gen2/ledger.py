"""EXPERIMENT — DO NOT MERGE. Gen II-L physical store (format ``g2.ledger.v1``).

One SEPARATE SQLite file. Nothing here touches production tables.

Authority is the actual stored bytes. Every digest, link and root below is
recomputed from the bytes it names before anything derived from them is used;
no stored hash, root or "verified" flag is trusted on its own.

* ``g2_entries``   one sporting checkpoint event per row: its exact canonical
  UTF-8 text (the form the checkpoint fingerprint hashes). ``link`` binds the
  Run, the parent link, the position and the body digest, so a link transitively
  authenticates the complete event prefix. Links form a tree: a Restore/fork
  continues from an older link and shares the prefix.
* ``g2_blobs``     content-addressed canonical text of every other component.
* ``g2_revisions`` canonical revision header: identity, parent revision and
  PARENT ROOT, component digests, checkpoint frame digest, ledger link/length and
  checkpoint fingerprint. ``root = sha256(header)``.
* ``g2_branches``  head pointer (revision id + its root).
* ``g2_drafts``    hash-chained Working/Recovery Draft journal of command
  requests and the digests of their results (replayed, never trusted).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from dataclasses import dataclass, field

from beta_engine.domain.canonical_records import scoped_writer

FORMAT = "g2.ledger.v1"
HEADER_FORMAT = "g2.revision.v1"
GENESIS = "0" * 64
CP_KEY = "calendar_player_sporting_checkpoint"
TOUR_KEY = "calendar_tour_authority"
SENTINEL = "\x00g2:events"
SENTINEL_U = json.dumps(SENTINEL, ensure_ascii=False)

SCHEMA = """
CREATE TABLE IF NOT EXISTS g2_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS g2_entries(
  run_id TEXT NOT NULL, link TEXT NOT NULL, parent_link TEXT NOT NULL,
  seq INTEGER NOT NULL CHECK (seq >= 1), entry_digest TEXT NOT NULL, body BLOB NOT NULL,
  PRIMARY KEY (run_id, link));
CREATE TABLE IF NOT EXISTS g2_blobs(
  run_id TEXT NOT NULL, digest TEXT NOT NULL, body BLOB NOT NULL,
  PRIMARY KEY (run_id, digest));
CREATE TABLE IF NOT EXISTS g2_revisions(
  run_id TEXT NOT NULL, revision_id TEXT NOT NULL, branch_id TEXT NOT NULL,
  sequence INTEGER NOT NULL, root TEXT NOT NULL, header BLOB NOT NULL,
  PRIMARY KEY (run_id, revision_id), UNIQUE (run_id, branch_id, sequence));
CREATE TABLE IF NOT EXISTS g2_branches(
  run_id TEXT NOT NULL, branch_id TEXT NOT NULL, head_revision_id TEXT NOT NULL,
  head_root TEXT NOT NULL, PRIMARY KEY (run_id, branch_id));
CREATE TABLE IF NOT EXISTS g2_drafts(
  run_id TEXT NOT NULL, branch_id TEXT NOT NULL, seq INTEGER NOT NULL,
  base_root TEXT NOT NULL, parent_link TEXT NOT NULL, link TEXT NOT NULL, body BLOB NOT NULL,
  PRIMARY KEY (run_id, branch_id, seq));
"""


class G2IntegrityError(ValueError):
    """Stored bytes do not authenticate (corrupt, forged, foreign or missing)."""


class G2ConflictError(ValueError):
    """The branch moved underneath an optimistic operation."""


# ----------------------------------------------------------------- canonical text

def u_text(value) -> str:
    """Canonical JSON exactly as ``run_packages.canonical_hash`` hashes it."""
    writer = scoped_writer.get()
    try:
        data = writer(value) if writer is not None else None
    except UnicodeEncodeError:  # a text with a lone surrogate has no bytes
        data = None
    if data is not None:
        return data.decode()
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


_NON_ASCII = re.compile("[\x7f-\U0010ffff]")


def _escape(match):
    n = ord(match.group())
    if n < 0x10000:
        return "\\u%04x" % n
    n -= 0x10000
    return "\\u%04x\\u%04x" % (0xD800 | (n >> 10), 0xDC00 | (n & 0x3FF))


def a_text(u: str) -> str:
    """The ``ensure_ascii=True`` form of canonical text ``u`` (Saved v2 bytes).

    In canonical ``ensure_ascii=False`` JSON every code point >= U+007F is raw
    and only occurs inside strings; ``ensure_ascii=True`` writes each one as a
    lowercase ``\\uXXXX`` escape (surrogate pair above the BMP). Everything else
    is already identical. Migration checks the result byte for byte.
    """
    return u if u.isascii() else _NON_ASCII.sub(_escape, u)


_ascii = a_text


def sha(text: str | bytes) -> str:
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()


def link_of(run_id: str, parent_link: str, seq: int, entry_digest: str) -> str:
    return sha(f"g2.link.v1\x00{run_id}\x00{parent_link}\x00{seq}\x00{entry_digest}")


def draft_link_of(run_id, branch_id, base_root, parent_link, seq, body_digest):
    return sha(f"g2.draft.v1\x00{run_id}\x00{branch_id}\x00{base_root}\x00{parent_link}\x00{seq}\x00{body_digest}")


# ----------------------------------------------------------------- counters

@dataclass
class Counters:
    bytes_read: int = 0
    bytes_hashed: int = 0
    entries_verified: int = 0
    blobs_verified: int = 0
    headers_verified: int = 0
    queries: int = 0
    full_reverifications: int = 0

    def as_dict(self):
        return dict(self.__dict__)


# ----------------------------------------------------------------- store

@dataclass
class VerifiedLineage:
    """Everything one cold open authenticated from actual bytes."""

    run_id: str
    branch_id: str
    headers: list  # head first: (revision_id, root, header dict)
    blobs: dict  # digest -> text, every blob referenced by the lineage
    chain: dict = field(default_factory=dict)  # link -> (seq, parent_link) verified
    head_events: list = field(default_factory=list)  # bodies of HEAD's ledger, in order


class G2Store:
    def __init__(self, path, *, create=False):
        if not create and not os.path.exists(path):
            raise FileNotFoundError(path)
        self.path = str(Path(path).resolve())
        self.db = sqlite3.connect(self.path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.counters = Counters()
        if create:
            self.db.executescript(SCHEMA)
            self.db.execute("INSERT OR IGNORE INTO g2_meta VALUES ('format', ?)", (FORMAT,))
        fmt = self.db.execute("SELECT value FROM g2_meta WHERE key='format'").fetchone()
        if fmt is None or fmt[0] != FORMAT:
            raise G2IntegrityError("Not a g2.ledger.v1 store")

    def close(self):
        self.db.close()

    # Stored-body codec. Gen II-L stores the canonical bytes themselves
    # (identity); a subclass may store an encoding of them. Every digest is
    # always computed over the DECODED canonical bytes.
    def _store_body(self, raw: bytes):
        return raw

    def _load_body(self, stored) -> bytes:
        return stored.encode() if isinstance(stored, str) else stored

    def data_version(self) -> int:
        return self.db.execute("PRAGMA data_version").fetchone()[0]

    # ------------------------------------------------------------- reads

    def _row(self, sql, args):
        self.counters.queries += 1
        return self.db.execute(sql, args).fetchone()

    def verify_entry(self, run_id, link, *, expected_seq=None):
        """Re-hash ONE stored entry and recompute its link. Returns (seq, parent, body)."""
        row = self._row(
            "SELECT parent_link, seq, entry_digest, body FROM g2_entries WHERE run_id=? AND link=?",
            (run_id, link),
        )
        if row is None:
            raise G2IntegrityError(f"Ledger entry {link[:12]} is missing for this Run")
        parent, seq, digest, stored = row
        self.counters.bytes_read += len(stored)
        body = self._load_body(stored)
        self.counters.bytes_hashed += len(body)
        if sha(body) != digest or link_of(run_id, parent, seq, digest) != link:
            raise G2IntegrityError(f"Ledger entry {link[:12]} does not authenticate")
        if expected_seq is not None and seq != expected_seq:
            raise G2IntegrityError("Ledger entry position differs from its binding")
        self.counters.entries_verified += 1
        return seq, parent, body.decode()

    def verify_chain(self, run_id, link, length, chain, *, collect=False):
        """Authenticate the complete prefix ending at ``link`` (each entry once)."""
        bodies = []
        current, expected = link, length
        while current != GENESIS:
            known = chain.get(current)
            if known is not None and not collect:
                if known[0] != expected:
                    raise G2IntegrityError("Ledger link reused at another position")
                return bodies
            if expected < 1:
                raise G2IntegrityError("Ledger chain is longer than its declared length")
            seq, parent, body = self.verify_entry(run_id, current, expected_seq=expected)
            chain[current] = (seq, parent)
            if collect:
                bodies.append(body)
            current, expected = parent, expected - 1
        if expected != 0:
            raise G2IntegrityError("Ledger chain is shorter than its declared length")
        bodies.reverse()
        return bodies

    def fetch_blobs(self, run_id, digests, into):
        missing = [d for d in digests if d not in into]
        for start in range(0, len(missing), 400):
            part = missing[start:start + 400]
            self.counters.queries += 1
            rows = self.db.execute(
                "SELECT digest, body FROM g2_blobs WHERE run_id=? AND digest IN (%s)"
                % ",".join("?" * len(part)),
                (run_id, *part),
            ).fetchall()
            found = {}
            for digest, stored in rows:
                self.counters.bytes_read += len(stored)
                body = self._load_body(stored)
                self.counters.bytes_hashed += len(body)
                if sha(body) != digest:
                    raise G2IntegrityError(f"Component {digest[:12]} does not authenticate")
                self.counters.blobs_verified += 1
                found[digest] = body.decode()
            for digest in part:
                if digest not in found:
                    raise G2IntegrityError(f"Component {digest[:12]} is missing for this Run")
            into.update(found)
        return into

    def read_header(self, run_id, revision_id, expected_root):
        row = self._row(
            "SELECT branch_id, sequence, root, header FROM g2_revisions WHERE run_id=? AND revision_id=?",
            (run_id, revision_id),
        )
        if row is None:
            raise G2IntegrityError(f"Revision {revision_id} is missing for this Run")
        branch_id, sequence, root, raw = row
        if isinstance(raw, str):
            raw = raw.encode()
        self.counters.bytes_read += len(raw)
        self.counters.bytes_hashed += len(raw)
        if sha(raw) != root or root != expected_root:
            raise G2IntegrityError(f"Revision {revision_id} header does not match its bound root")
        header = json.loads(raw)
        if (
            header.get("format") != HEADER_FORMAT
            or header.get("run_id") != run_id
            or header.get("revision_id") != revision_id
            or header.get("branch_id") != branch_id
            or header.get("sequence") != sequence
            or u_text(header).encode() != raw
        ):
            raise G2IntegrityError(f"Revision {revision_id} header identity is invalid")
        self.counters.headers_verified += 1
        return header

    def branch_head(self, run_id, branch_id):
        row = self._row(
            "SELECT head_revision_id, head_root FROM g2_branches WHERE run_id=? AND branch_id=?",
            (run_id, branch_id),
        )
        if row is None:
            raise G2IntegrityError("Branch does not exist in this Run")
        return row

    def verify_lineage(self, run_id, branch_id, *, head=None, collect_head_events=True):
        """Cold open: authenticate everything reachable from the branch pointer.

        Each distinct header, component and ledger entry is hashed exactly once
        (O(distinct stored content)), never once per revision that shares it.
        """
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
        digests = set()
        for _, _, header in headers:
            digests.update(_component_digests(header))
        blobs = self.fetch_blobs(run_id, sorted(digests), {})
        lineage = VerifiedLineage(run_id, branch_id, headers, blobs)
        head_cp = headers[0][2].get("checkpoint")
        if head_cp is not None:
            lineage.head_events = self.verify_chain(
                run_id, head_cp["ledger"]["link"], head_cp["ledger"]["length"],
                lineage.chain, collect=collect_head_events,
            )
        for _, _, header in headers[1:]:
            cp = header.get("checkpoint")
            if cp is not None:
                self.verify_chain(run_id, cp["ledger"]["link"], cp["ledger"]["length"], lineage.chain)
        return lineage

    # ------------------------------------------------------------- writes (caller owns the transaction)

    def put_entry(self, run_id, parent_link, seq, body: str) -> str:
        raw = body.encode()
        digest = sha(raw)
        link = link_of(run_id, parent_link, seq, digest)
        cur = self.db.execute(
            "INSERT OR IGNORE INTO g2_entries VALUES (?,?,?,?,?,?)",
            (run_id, link, parent_link, seq, digest, self._store_body(raw)),
        )
        if cur.rowcount == 0:
            # An existing row must hold exactly these bytes (fork/restore reuse).
            if self.verify_entry(run_id, link, expected_seq=seq)[2] != body:
                raise G2IntegrityError("Existing ledger entry differs")
        return link

    def put_blob(self, run_id, text: str) -> str:
        raw = text.encode()
        digest = sha(raw)
        cur = self.db.execute("INSERT OR IGNORE INTO g2_blobs VALUES (?,?,?)", (run_id, digest, self._store_body(raw)))
        if cur.rowcount == 0:
            existing = self.fetch_blobs(run_id, [digest], {})[digest]
            if existing != text:
                raise G2IntegrityError("Existing component differs")
        return digest

    def put_revision(self, header: dict) -> str:
        raw = u_text(header).encode()
        root = sha(raw)
        self.db.execute(
            "INSERT INTO g2_revisions VALUES (?,?,?,?,?,?)",
            (header["run_id"], header["revision_id"], header["branch_id"], header["sequence"], root, raw),
        )
        return root

    def move_branch(self, run_id, branch_id, revision_id, root, *, expected=None):
        if expected is None:
            self.db.execute("INSERT INTO g2_branches VALUES (?,?,?,?)", (run_id, branch_id, revision_id, root))
            return
        cur = self.db.execute(
            "UPDATE g2_branches SET head_revision_id=?, head_root=? "
            "WHERE run_id=? AND branch_id=? AND head_revision_id=? AND head_root=?",
            (revision_id, root, run_id, branch_id, *expected),
        )
        if cur.rowcount != 1:
            raise G2ConflictError("Branch HEAD changed; reopen and review again")


def _component_digests(header):
    out = [d for d in header["components"]["top"].values() if d is not None]
    out.extend(header["components"]["content"].values())
    if header.get("checkpoint") is not None:
        out.append(header["checkpoint"]["frame"])
    return out


# ----------------------------------------------------------------- payload assembly

def checkpoint_state_text(frame: str, events: list[str]) -> str:
    if frame.count(SENTINEL_U) != 1:
        raise G2IntegrityError("Checkpoint frame lacks exactly one event slot")
    return frame.replace(SENTINEL_U, "[" + ",".join(events) + "]")


def checkpoint_frame_split(frame: str):
    if frame.count(SENTINEL_U) != 1:
        raise G2IntegrityError("Checkpoint frame lacks exactly one event slot")
    before, after = frame.split(SENTINEL_U)
    return before + "[", "]" + after


def payload_pieces(header, blobs, events, *, enc=None):
    """Yield the exact Saved v2 payload text (``ensure_ascii`` canonical) in pieces.

    ``enc=str`` yields the ``ensure_ascii=False`` canonical text instead (the
    form ``run_packages.canonical_hash`` hashes)."""
    a_text = enc or _ascii
    top = header["components"]["top"]
    content = header["components"]["content"]
    cp = header.get("checkpoint")
    yield "{"
    first = True
    for key in sorted(top):
        yield ("" if first else ",") + a_text(u_text(key)) + ":"
        first = False
        if key != "content":
            yield a_text(blobs[top[key]])
            continue
        yield "{"
        if cp is not None and CP_KEY in content:
            raise G2IntegrityError("Checkpoint is bound both as a ledger and a component")
        keys = sorted([*content, *([CP_KEY] if cp is not None else [])])
        for i, name in enumerate(keys):
            yield ("," if i else "") + a_text(u_text(name)) + ":"
            if name in content:
                yield a_text(blobs[content[name]])
                continue
            before, after = checkpoint_frame_split(blobs[cp["frame"]])
            yield '{"fingerprint":' + u_text(cp["fingerprint"]) + ',"state":' + a_text(before)
            for j, body in enumerate(events):
                yield ("," if j else "") + a_text(body)
            yield a_text(after) + "}"
        yield "}"
    yield "}"


def compat_content_hash(header, blobs, events) -> str:
    """The ORIGINAL production Saved content hash, streamed (audit/migration only)."""
    h = hashlib.sha256()
    h.update(
        (
            '{"branch_id":%s,"change_summary":%s,"kind":%s,"parent_revision_id":%s,"payload":'
            % (
                a_text(u_text(header["branch_id"])),
                a_text(u_text(header["change_summary"])),
                a_text(u_text(header["kind"])),
                a_text(u_text(header["parent_revision_id"])),
            )
        ).encode()
    )
    for piece in payload_pieces(header, blobs, events):
        h.update(piece.encode())
    h.update(
        (
            ',"payload_schema_version":%s,"revision_id":%s,"run_id":%s,"sequence":%d}'
            % (
                a_text(u_text(header["payload_schema_version"])),
                a_text(u_text(header["revision_id"])),
                a_text(u_text(header["run_id"])),
                header["sequence"],
            )
        ).encode()
    )
    return h.hexdigest()


def decompose_payload(payload: dict):
    """Split one decoded Saved payload into (top texts, content texts, checkpoint parts)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("content"), dict):
        raise G2IntegrityError("Saved payload lacks a content object")
    top = {k: (None if k == "content" else u_text(v)) for k, v in payload.items()}
    content, cp = {}, None
    for key, value in payload["content"].items():
        if (
            key == CP_KEY
            and isinstance(value, dict)
            and set(value) == {"fingerprint", "state"}
            and isinstance(value["state"], dict)
            and isinstance(value["state"].get("events"), list)
        ):
            state = value["state"]
            cp = {
                "fingerprint": value["fingerprint"],
                "frame": u_text({**state, "events": SENTINEL}),
                "events": [u_text(e) for e in state["events"]],
            }
        else:
            content[key] = u_text(value)
    return top, content, cp
