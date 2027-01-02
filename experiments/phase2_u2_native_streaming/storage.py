"""Closed generated I1 copies only. Never open an experimental file as a career."""
import hashlib
import io
import os
import re
import sqlite3
import sys
import zlib
from contextlib import closing, contextmanager
from itertools import zip_longest

from codec import Codec, U, require

sys.path.insert(0, str(U))
import account
import capsule

MIB = 1 << 20
FILE = 512 * MIB
ITEM = 16 * MIB
FRAME = 17 * MIB
RAW_TOTAL = 1024 * MIB
BLOBS = 120000
ROWS = 200000
REV = 2048
META = 16 * MIB
VISITS = 2_000_000
GRAPH_BYTES = 128 * MIB
# Admission proxy for body and revision work. Repeated graph visits have
# separate counters, CPU, wall and address-space limits.
WORK = 64 * 1024 * MIB
ORDER = {
    "l5_blobs": "digest", "l5_branches": "branch_id", "l5_drafts": "branch_id,seq",
    "l5_index": "kind,key,segment", "l5_meta": "key", "l5_revisions": "revision_id",
}
PROFILE = "u2.i1.v1/"
MODES = ("stock", "wide", "adaptive")
EXTRA = ("u2.profile", "u2.inventory", "u2.source")
HEX = re.compile("[0-9a-f]{64}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hex64(value):
    return type(value) is str and HEX.fullmatch(value) is not None


def closed(path):
    require(not path.is_symlink() and path.is_file() and 0 < path.stat().st_size <= FILE,
            "regular file/size")
    sidecars(path)


def sidecars(path):
    for suffix in ("-wal", "-journal", "-shm"):
        require(not os.path.lexists(str(path) + suffix), "sidecar present")


def checksum(path):
    closed(path)
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def identity(path, expected):
    require(hex64(expected) and checksum(path) == expected, "wrong file receipt")


def schema(packed):
    sql = account.stock.SCHEMA_L5
    return sql.replace("l5_blobs", "u2_bodies") if packed else sql


def layout(db, packed):
    def ddl(conn):
        return conn.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name LIMIT 32"
        ).fetchall()

    with closing(sqlite3.connect(":memory:")) as ref:
        ref.executescript(schema(packed))
        require(ddl(db) == ddl(ref), "unsupported I1 schema")
    require(db.execute("PRAGMA encoding").fetchone()[0] == "UTF-8", "encoding")


def physical(name, packed):
    return "u2_bodies" if packed and name == "l5_blobs" else name


def statement(table, packed):
    # Fixed allowlist. Preserve all original metadata, including unknown non-U2 keys.
    where = (" WHERE key NOT IN ('u2.profile','u2.inventory','u2.source')"
             if packed and table == "l5_meta" else "")
    return f"SELECT * FROM {physical(table, packed)}{where} ORDER BY {ORDER[table]}"


def meta(db, packed):
    # A SQLite TEXT PRIMARY KEY may be NULL on ordinary rowid tables. A
    # NOT IN filter would otherwise hide that row during stock reconstruction.
    require(db.execute("SELECT 1 FROM l5_meta WHERE key IS NULL LIMIT 1").fetchone()
            is None, "null metadata key")
    rows = dict(db.execute("SELECT key,value FROM l5_meta WHERE key GLOB 'u2.*' LIMIT 4"))
    if not packed:
        require(not rows, "reserved metadata")
        return {}
    require(set(rows) == set(EXTRA) and hex64(rows["u2.source"])
            and hex64(rows["u2.inventory"]) and
            rows["u2.profile"] in {PROFILE + mode for mode in MODES}, "unknown U2 profile")
    return rows


@contextmanager
def reader(path, packed, *, single=False):
    require(path.suffix == (".u2" if packed else ".sqlite"), "unsupported extension")
    closed(path)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1",
                                 uri=True)) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, FRAME + 4096)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA cache_size=-4096")
        layout(db, packed)
        if not single:
            require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "integrity")
            total = -len(EXTRA) if packed else 0
            for name in ORDER:
                table = physical(name, packed)
                count, = db.execute(f"SELECT count(*) FROM {table}").fetchone()
                total += count
                require(total <= ROWS, "row budget")
                if name == "l5_blobs":
                    require(0 < count <= BLOBS, "blob budget")
                if name == "l5_drafts":
                    require(count == 0, "pending drafts")
                if name == "l5_revisions":
                    require(0 < count <= REV, "history budget")
            require(0 < db.execute("SELECT count(*) FROM l5_branches").fetchone()[0] <= REV,
                    "branch count")
            for table in ("l5_revisions", "l5_branches", "l5_meta"):
                fields = [r[1] for r in db.execute(f"PRAGMA table_info({table})")]
                lengths = "+".join(f"coalesce(length(cast({f} AS blob)),0)" for f in fields)
                query = f"SELECT coalesce(sum({lengths}),0) FROM {table}"
                size, = db.execute(query).fetchone()
                require(size <= META + (1024 if packed and table == "l5_meta" else 0),
                        "aggregate metadata budget")
        meta(db, packed)
        yield db


def unpack_body(codec, key, body, mode):
    """Return canonical bytes and exact stock envelope candidate or fail."""
    require(hex64(key) and type(body) is bytes and 0 < len(body) <= FRAME, "body bounds")
    if body[:1] != b"U":
        return account.decode(key, body, ITEM), body
    require(mode in ("wide", "adaptive") and len(body) >= 8, "unexpected transform")
    size = int.from_bytes(body[4:8], "big")
    require(256 <= size <= ITEM, "raw size")
    raw = b"".join(codec.decode_stream(io.BytesIO(body[1:]), size, mode=mode))
    require(digest(raw) == key, "canonical digest")
    raw.decode("utf8")
    original = zlib.compress(raw, 6)
    require(len(original) <= FRAME and len(body) < len(original), "non-saving frame")
    return raw, original


def select(codec, raw, original, mode):
    if mode == "stock" or len(raw) < 256:
        return original, "stock" if mode == "stock" else "small"
    if original.startswith(account.stock.XZ_MAGIC) or zlib.compress(raw, 6) != original:
        return original, "envelope"
    frame = codec.encode_candidate(raw, mode, len(original))
    if frame is None:
        return original, "size"
    require(len(frame) + 1 < len(original), "non-saving candidate")
    require(codec.decode(frame, len(raw)) == raw, "writer round trip")
    return b"U" + frame, "transformed"


class GraphBudget(account.References):
    """Bound the role walk before U repeats it in its unmodified audit."""
    def __init__(self, store):
        super().__init__(store)
        self.visits = self.metadata_bytes = self.segment_links = 0

    def add(self, digest, name):
        self.visits += 1
        require(self.visits <= VISITS, "reference budget")
        super().add(digest, name)

    def metadata(self, digest, name):
        doc = super().metadata(digest, name)
        self.metadata_bytes += len(account.stock.u_text(doc).encode("utf8"))
        require(self.metadata_bytes <= GRAPH_BYTES, "metadata expansion")
        if name == "page":
            self.segment_links += len(doc["segments"])
            require(self.segment_links <= VISITS, "segment budget")
        return doc


def roles(path, db):
    """The input is already preflighted for raw lengths and stock typed values."""
    run_id, = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
    stat = path.stat()
    with closing(account.stock.L5Store.inspection_reader(
            str(path.resolve()), run_id, (stat.st_dev, stat.st_ino), immutable=True)) as store:
        store.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, FRAME + 4096)
        store.db.execute("PRAGMA trusted_schema=OFF")
        store.db.execute("PRAGMA query_only=ON")
        refs = GraphBudget(store)
        for rid, root in store.db.execute("SELECT revision_id,root FROM l5_revisions"):
            refs.revision(store.read_header(run_id, rid, root))
            require(len(refs.names) <= BLOBS, "role budget")
        return refs.names


def audit_stock(path, *, traversed=False):
    if not traversed:
        with reader(path, False) as db:
            roles(path, db)
    result = account.report(path)
    require(result["complete"] and result["unchanged"] and not result["logical"]["drafts"],
            "I1 graph/sequence/accounting")
    logical = result["logical"]
    return {k: logical[k] for k in ("blobs", "branches", "revisions", "locator_rows",
                                    "matches", "rallies", "slots", "raw_bytes")}


class Budget:
    def __init__(self, revisions, raw_limit=RAW_TOTAL, work_limit=WORK):
        self.raw = self.work = self.items = 0
        self.revisions = revisions
        self.raw_limit = raw_limit
        self.work_limit = work_limit

    def charge(self, n):
        self.items += 1
        self.raw += n
        self.work += n * (16 + 2 * self.revisions)
        require(n <= ITEM and self.items <= BLOBS and self.raw <= self.raw_limit
                and self.work <= self.work_limit, "expanded bytes/work budget")


def budget(db):
    return Budget(db.execute("SELECT count(*) FROM l5_revisions").fetchone()[0])


def scan(db, packed, codec, emit=None):
    """Reconstruct U's typed receipt in a streaming cursor, even for compressed rows."""
    info = meta(db, packed)
    mode = info["u2.profile"][len(PROFILE):] if packed else "stock"
    h = hashlib.sha256()
    meter = budget(db)
    for name in sorted(ORDER):
        h.update(name.encode("ascii") + b"\0")
        for row in db.execute(statement(name, packed)):
            h.update(b"R")
            if name == "l5_blobs":
                key, frame = row
                raw, original = unpack_body(codec, key, frame, mode)
                meter.charge(len(raw))
                if emit:
                    emit(key, len(raw), digest(original), len(original), digest(frame),
                         len(frame), int(frame.startswith(b"U")))
                row = key, original
            for value in row:
                require(type(value) in (str, bytes, int), "unsupported stock type")
                data = value if type(value) is bytes else str(value).encode("utf8")
                h.update(type(value).__name__.encode("ascii") + len(data).to_bytes(8, "big"))
                h.update(data)
        h.update(b"E")
    inventory = h.hexdigest()
    if packed:
        require(inventory == info["u2.inventory"], "original inventory")
    else:
        require(inventory == capsule.inventory(db), "CP-005 receipt parity")
    return dict(inventory=inventory, mode=mode, raw=meter.raw, work=meter.work,
                items=meter.items)


def compare(stock, packed, expected, *, original_sha=None):
    """Independent stock-first equality, Python reader only. No digest-only acceptance."""
    codec = Codec()
    with reader(stock, False) as left, reader(packed, True) as right:
        info = meta(right, True)
        if original_sha is not None:
            require(info["u2.source"] == original_sha, "origin changed")
        require(capsule.inventory(left) == expected == info["u2.inventory"], "typed receipt")
        mode = info["u2.profile"][len(PROFILE):]
        meter = budget(left)
        for name in ORDER:
            a = left.execute(statement(name, False))
            b = right.execute(statement(name, True))
            for x, y in zip_longest(a, b):
                require(x is not None and y is not None and tuple(map(type, x)) ==
                        tuple(map(type, y)), "missing row or changed type")
                if name == "l5_blobs":
                    key, original = x
                    require(key == y[0], "blob key")
                    canonical = account.decode(key, original, ITEM)
                    meter.charge(len(canonical))
                    restored, envelope = unpack_body(codec, key, y[1], mode)
                    require(canonical == restored and original == envelope, "byte mismatch")
                else:
                    require(x == y, "table value mismatch")
        return dict(verified=meter.items, canonical_bytes=meter.raw, mode=mode)
