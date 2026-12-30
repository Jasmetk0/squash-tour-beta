"""Shadow storage. A trusted caller supplies the physical receipt independently.

The receipt commits to every new blob layout in insertion order. Its parent
commits to all earlier layouts. It is separate from L5 revision roots.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from . import frames


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def check(ok, message):
    if not ok:
        raise ValueError(message)


class Conflict(ValueError):
    """CAS failed or an existing command carries a different request."""


EMPTY = sha(b"phase2-X/v1")
HEX = re.compile("[0-9a-f]{64}")
MAX_META = 8 << 20
SCHEMA = """
CREATE TABLE IF NOT EXISTS frames(id TEXT PRIMARY KEY, body BLOB NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS manifests(id TEXT PRIMARY KEY, layout BLOB NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS commits(
 seq INTEGER PRIMARY KEY, cmd TEXT UNIQUE NOT NULL, parent TEXT NOT NULL,
 request TEXT NOT NULL, root TEXT UNIQUE NOT NULL, delta BLOB NOT NULL);
"""


class PackWriter:
    """One writer holds BEGIN IMMEDIATE. No operation appends to an old segment."""
    def __init__(self, directory, limit, hook):
        self.directory, self.limit, self.hook = directory, limit, hook
        self.file = None
        self.pending = []

    def add(self, body, ref):
        check(len(body) <= self.limit, "single frame exceeds segment capacity")
        if self.file and self.file.tell() + len(body) > self.limit:
            self.publish()
        if self.file is None:
            self.file = tempfile.NamedTemporaryFile(dir=self.directory, suffix=".part", delete=False)
            self.hash = hashlib.sha256()
            self.hook("segment_create")
        ref.extend([None, self.file.tell()])
        self.pending.append(ref)
        mid = max(1, len(body) // 2)
        self.file.write(body[:mid])
        self.file.flush()
        self.hook("partial")
        self.file.write(body[mid:])
        self.hash.update(body)

    def publish(self):
        if self.file is None:
            return
        f = self.file
        f.flush()
        self.hook("flush")
        os.fsync(f.fileno())
        self.hook("fsync")
        f.close()
        key = self.hash.hexdigest()
        target = self.directory / (key + ".pack")
        if target.exists():
            # A crash can leave complete but unreferenced immutable segments.
            check(not target.is_symlink() and file_hash(target) == key, "segment collision")
            Path(f.name).unlink()
        else:
            os.rename(f.name, target)
        self.hook("published")
        for ref in self.pending:
            ref[-2] = key
        self.pending.clear()
        self.file = None


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def receipt(command, parent, request, delta):
    return sha(encode([command, parent, request, sha(delta)]))


class Store:
    def __init__(self, directory, *, width=1, codec="zlib", segment_mib=0, hook=lambda stage: None):
        check(segment_mib in (0, 16, 64, 256), "segment size")
        check(width in (0, 1, 2, 4, 8), "width")
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.width, self.codec = width, codec
        self.limit, self.hook = segment_mib << 20, hook
        self.decoded = self.read_bytes = 0
        self.pins = {}
        self.db = sqlite3.connect(self.dir / "index.sqlite", isolation_level=None, timeout=10)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, frames.MAX_PACKED + 4096)
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        if self.db.execute("PRAGMA user_version").fetchone()[0] == 0:
            self.db.executescript(SCHEMA + "PRAGMA user_version=1;")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def head(self):
        row = self.db.execute("SELECT root FROM commits ORDER BY seq DESC LIMIT 1").fetchone()
        return row[0] if row else EMPTY

    def bind(self, expected):
        """Check all command links against the independent receipt, never HEAD alone."""
        self.pins = {}
        pins = {}
        prev = EMPTY
        for n, row in enumerate(self.db.execute("SELECT * FROM commits ORDER BY seq"), 1):
            seq, command, parent, request, root, delta = row
            check(seq == n and parent == prev and len(delta) <= MAX_META, "ledger gap")
            check(root == receipt(command, parent, request, delta), "receipt mismatch")
            for key, layout in json.loads(delta):
                check(key not in pins and HEX.fullmatch(key) and HEX.fullmatch(layout), "duplicate blob")
                pins[key] = layout
            prev = root
        check(prev == expected, "untrusted head")
        self.pins = pins

    def _frame(self, raw, writer):
        body = frames.pack(raw, self.codec)
        ref = [sha(raw), len(raw), sha(body), len(body)]
        if writer:
            writer.add(body, ref)
        else:
            self.db.execute("INSERT OR IGNORE INTO frames VALUES (?,?)", (ref[2], body))
        return ref

    def _write(self, blobs):
        writer = PackWriter(self.dir, self.limit, self.hook) if self.limit else None
        layouts = {}
        try:
            for key, raw in sorted(blobs.items()):
                if key in self.pins:
                    check(self.get(key) == raw, "reuse mismatch")
                    continue
                groups = [[self._frame(data, writer), entries]
                          for data, entries in frames.split(raw, self.width)]
                layouts[key] = [key, len(raw), self.codec, self.width, groups]
            if writer:
                writer.publish()
        finally:
            if writer and writer.file:
                writer.file.close()
        self.hook("before_manifest")
        delta = []
        for key, layout in layouts.items():
            raw = encode(layout)
            check(len(raw) <= MAX_META, "oversize manifest")
            self.db.execute("INSERT INTO manifests VALUES (?,?)", (key, raw))
            delta.append([key, sha(raw)])
        self.hook("manifest")
        return delta

    def _retry(self, command, parent, request, blobs, row):
        if row[:2] != (parent, request):
            raise Conflict("command reuse")
        # A self-consistent file can still combine two requests into a single
        # forged receipt. Reconstruct the exact delta independently of this DB.
        trusted = self.pins
        prior = set()
        previous = EMPTY
        for cmd, root, delta in self.db.execute("SELECT cmd,root,delta FROM commits ORDER BY seq"):
            if cmd == command:
                break
            prior.update(key for key, _ in json.loads(delta))
            previous = root
        check(previous == parent, "retry parent")
        pending = {key: value for key, value in blobs.items() if key not in prior}
        with tempfile.TemporaryDirectory(prefix="x-retry-") as work:
            with Store(work, width=self.width, codec=self.codec, segment_mib=self.limit >> 20) as ref:
                expected = encode(ref._write(pending))
        check(expected == row[3] and row[2] == receipt(command, parent, request, expected),
              "retry request differs from stored delta")
        # Inspect consistency, but do not grant trust to any subsequent commands.
        self.verify(self.head())
        for key in blobs:
            check(self.get(key) == blobs[key], "retry bytes")
        self.pins = trusted
        self.db.rollback()
        return row[2]

    def put(self, command, parent, blobs):
        check(type(command) is str and 0 < len(command) <= 256, "command")
        check(blobs and all(sha(value) == key for key, value in blobs.items()), "bad input digest")
        request = sha(encode([self.width, self.codec, self.limit, sorted(blobs)]))
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.hook("begin")
            row = self.db.execute("SELECT parent,request,root,delta FROM commits WHERE cmd=?",
                                  (command,)).fetchone()
            if row:
                return self._retry(command, parent, request, blobs, row)
            if self.head() != parent:
                raise Conflict("stale parent")
            self.verify(parent)
            delta = self._write(blobs)
            packed = encode(delta)
            check(len(packed) <= MAX_META, "oversize transaction")
            root = receipt(command, parent, request, packed)
            self.hook("before_catalog")
            self.db.execute("INSERT INTO commits(cmd,parent,request,root,delta) VALUES (?,?,?,?,?)",
                            (command, parent, request, root, packed))
            self.hook("catalog")
            self.pins.update(delta)
            for key, _ in delta:
                check(self.get(key) == blobs[key], "failed readback")
            self.hook("before_commit")
            self.db.commit()
            self.hook("commit")
            self.hook("ack")
            return root
        except BaseException:
            self.db.rollback()
            self.pins.clear()
            raise

    def _layout(self, key):
        row = self.db.execute("SELECT layout FROM manifests WHERE id=? AND length(layout)<=?",
                              (key, MAX_META)).fetchone()
        check(row and sha(row[0]) == self.pins.get(key), "missing or detached manifest")
        source, size, codec, width, groups = json.loads(row[0])
        check(source == key and width in (0, 1, 2, 4, 8) and groups, "wrong manifest")
        seen, total = set(), 0
        limit = frames.MAX_FRAME if width else frames.MAX_WHOLE
        for ref, entries in groups:
            check(len(ref) in (4, 6) and HEX.fullmatch(ref[0]) and HEX.fullmatch(ref[2]),
                  "invalid frame")
            check(0 <= ref[1] <= limit and 0 < ref[3] <= frames.MAX_PACKED, "frame size")
            total += ref[1]
            end = 0
            for mid, start, length, digest in entries:
                check(mid not in seen and start >= end and length > 0 and
                      start + length <= ref[1] and HEX.fullmatch(digest), "entry bounds or identity")
                end = start + length
                seen.add(mid)
        check(total == size, "layout coverage")
        return size, codec, limit, groups

    def _read(self, ref, codec, limit):
        raw_id, size, packed_id, length, *external = ref
        if external:
            segment, offset = external
            check(HEX.fullmatch(segment) and 0 <= offset <= (256 << 20), "segment address")
            path = self.dir / (segment + ".pack")
            check(not path.is_symlink(), "linked segment")
            with path.open("rb") as f:
                check(offset + length <= os.fstat(f.fileno()).st_size, "segment bounds")
                f.seek(offset)
                body = f.read(length)
        else:
            row = self.db.execute("SELECT body FROM frames WHERE id=? AND length(body)=?",
                                  (packed_id, length)).fetchone()
            check(row, "missing frame")
            body = row[0]
        check(len(body) == length and sha(body) == packed_id, "packed checksum")
        data = frames.unpack(body, codec, size, raw_id, limit=limit)
        self.decoded += len(data)
        self.read_bytes += len(body)
        return data

    def get(self, key):
        size, codec, limit, groups = self._layout(key)
        raw = b"".join(self._read(ref, codec, limit) for ref, _ in groups)
        check(len(raw) == size and sha(raw) == key, "original digest")
        return raw

    def read_range(self, key, start, count):
        size, codec, limit, groups = self._layout(key)
        check(0 <= start <= start + count <= size, "range bounds")
        output = bytearray()
        pos = 0
        for ref, _ in groups:
            lo, hi = max(0, start - pos), min(ref[1], start + count - pos)
            if lo < hi:
                output.extend(self._read(ref, codec, limit)[lo:hi])
            pos += ref[1]
        check(len(output) == count, "short range")
        return bytes(output)

    def detail(self, key, mid):
        _, codec, limit, groups = self._layout(key)
        for ref, entries in groups:
            for name, pos, size, digest in entries:
                if name == mid:
                    raw = self._read(ref, codec, limit)[pos:pos+size]
                    check(sha(raw) == digest, "detached record")
                    return raw
        raise KeyError(mid)

    def __iter__(self):
        return iter(self.pins)

    def verify(self, expected):
        self.bind(expected)
        try:
            return self._verify_all()
        except BaseException:
            self.pins.clear()
            raise

    def _verify_all(self):
        actual = {r[0] for r in self.db.execute("SELECT id FROM manifests")}
        check(actual == self.pins.keys(), "manifest set")
        inline, segments = set(), {}
        for key in self:
            raw = self.get(key)
            _, _, _, groups = self._layout(key)
            width = json.loads(self.db.execute("SELECT layout FROM manifests WHERE id=?",
                                               (key,)).fetchone()[0])[3]
            parts = frames.split(raw, width)
            check(len(parts) == len(groups), "group count")
            for (data, entries), (ref, stored) in zip(parts, groups, strict=True):
                check(sha(data) == ref[0] and encode(entries) == encode(stored), "map mismatch")
                if len(ref) == 6:
                    segments[ref[4]] = self.dir / (ref[4] + ".pack")
                else:
                    inline.add(ref[2])
        check(inline == {r[0] for r in self.db.execute("SELECT id FROM frames")}, "inline frame set")
        for segment, path in segments.items():
            check(file_hash(path) == segment, "segment digest")
        return len(actual)

    def orphans(self):
        # Report only. Never remove a file based on catalogue hints.
        active = {ref[4] + ".pack" for (layout,) in self.db.execute("SELECT layout FROM manifests")
                  for ref, _ in json.loads(layout)[4] if len(ref) == 6}
        return sorted(p.name for p in self.dir.iterdir()
                      if p.suffix in {".part", ".pack"} and p.name not in active)
