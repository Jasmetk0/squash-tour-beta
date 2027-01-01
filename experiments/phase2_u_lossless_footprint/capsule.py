"""Private, closed, generated fixtures only. Never open a .ulab as a career."""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import zlib
from contextlib import closing, contextmanager
from pathlib import Path

import account
import variants

VERSION = "u.l5.1"
MODES = ("stock", *variants.MODES, "hybrid")
MAX_FILE = 256 << 20
MAX_ROWS = 100000


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def checksum(path):
    check(0 < path.stat().st_size <= MAX_FILE, "fixture budget")
    for suffix in ("-wal", "-journal", "-shm"):
        check(not os.path.lexists(str(path) + suffix), "closed fixtures only")
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def connect(path, writable=False):
    mode = "rw" if writable else "ro&immutable=1"
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=" + mode, uri=True)
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, variants.MAX_FRAME + 4096)
    db.execute("PRAGMA trusted_schema=OFF")
    if writable:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute(
            f"PRAGMA max_page_count={MAX_FILE // db.execute('PRAGMA page_size').fetchone()[0]}"
        )
    return db


@contextmanager
def stage(source, dest, expected):
    check(not os.path.lexists(dest), "destination exists")
    for suffix in ("-wal", "-journal", "-shm"):
        check(not os.path.lexists(str(dest) + suffix), "destination sidecar")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path = Path(tmp) / "staging"
        shutil.copyfile(source, path)
        check(checksum(path) == expected, "source checksum")
        yield path
        check(checksum(source) == expected, "source changed")
        with path.open("rb") as file:
            os.fsync(file.fileno())
        os.link(path, dest)  # Atomic no-clobber publication on this filesystem.


def schema(db, *, packed):
    def ddl(connection):
        return connection.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name"
        ).fetchall()

    with closing(sqlite3.connect(":memory:")) as reference:
        reference.executescript(account.stock.SCHEMA_L5)
        if packed:
            reference.execute("ALTER TABLE l5_blobs RENAME TO u_bodies")
        check(ddl(db) == ddl(reference), "unexpected schema")


def inventory(db):
    """Bind all six stock tables, including the original envelope and locator cache."""
    digest = hashlib.sha256()
    for table in sorted(account.REQUIRED_TABLES):
        digest.update(table.encode() + b"\0")
        # No implicit rowids. Order by declared primary key.
        columns = db.execute(f"PRAGMA table_info({table})").fetchall()
        order = ",".join(r[1] for r in sorted(columns, key=lambda x: x[5]) if r[5])
        for row in db.execute(f"SELECT * FROM {table} ORDER BY {order}"):
            digest.update(b"R")
            for value in row:
                check(type(value) in (str, bytes, int), "stock type")
                data = value if type(value) is bytes else str(value).encode()
                digest.update(
                    type(value).__name__.encode() + len(data).to_bytes(8, "big")
                )
                digest.update(data)
        digest.update(b"E")
    return digest.hexdigest()


def keys(db, table):
    rows = db.execute(
        f"SELECT digest FROM {table} ORDER BY rowid LIMIT ?", (MAX_ROWS + 1,)
    ).fetchall()
    check(0 < len(rows) <= MAX_ROWS, "blob count")
    return [k for (k,) in rows]


def body(db, table, key):
    row = db.execute(f"SELECT body FROM {table} WHERE digest=?", (key,)).fetchone()
    check(row is not None and type(row[0]) is bytes, "missing or invalid body")
    return row[0]


def validate(path):
    report = account.report(path)
    check(
        report["complete"] and not report["logical"]["drafts"],
        "invalid or pending fixture",
    )
    return report["main_sha256"]


def _transform(db, mode, *, remaining=False):
    if mode == "hybrid":
        wide = _transform(db, "wide")
        small = _transform(db, variants.BASE_MODE, remaining=True)
        return {name: wide[name] + small[name] for name in wide} | {
            "dependent": small["transformed"]
        }
    anchors = {}
    changed = saved = 0
    for key in keys(db, "l5_blobs"):
        original = body(db, "l5_blobs", key)
        if remaining and original.startswith(b"U"):
            continue
        raw = account.decode(key, original, variants.MAX_RAW)
        if remaining and len(raw) > 65536:
            continue
        if mode == "stock" or len(raw) < 256:
            continue
        # Same lexical prefix, first independent exemplar. No decoded cache.
        prefix = raw[:12]
        ref = None
        base = b""
        if mode == variants.BASE_MODE:
            ref = anchors.setdefault(prefix, key)
            if ref == key:
                continue
            base = account.decode(ref, body(db, "l5_blobs", ref), variants.MAX_RAW)
        frame = variants.encode(mode, raw, base)
        if len(frame) + 1 >= len(original) or zlib.compress(raw, 6) != original:
            continue
        check(variants.decode(mode, frame, len(raw), base) == raw, "lossy encoder")
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"U" + frame, key))
        saved += len(original) - len(frame) - 1
        changed += 1
    return {"transformed": changed, "saved_body_bytes": saved}


def pack(source, dest, mode, *, verified=None):
    check(mode in MODES and dest.suffix == ".ulab", "bad mode or extension")
    origin = verified or validate(source)
    with stage(source, dest, origin) as path:
        with closing(connect(path, True)) as db:
            schema(db, packed=False)
            manifest = inventory(db)
            stats = _transform(db, mode)
            db.execute("INSERT INTO l5_meta VALUES ('u.inventory', ?)", (manifest,))
            db.execute("ALTER TABLE l5_blobs RENAME TO u_bodies")
            db.execute(
                "INSERT INTO l5_meta VALUES ('u.version', ?)", (VERSION + "/" + mode,)
            )
            db.commit()
            db.execute("VACUUM")
        digest = checksum(path)
    return dict(mode=mode, sha256=digest, bytes=dest.stat().st_size, **stats)


def info(db):
    row = db.execute("SELECT value FROM l5_meta WHERE key='u.version'").fetchone()
    check(row and row[0] in {VERSION + "/" + m for m in MODES}, "unknown capsule")
    return row[0].split("/")[1]


def read(db, key, mode):
    """Indexed, authenticated canonical bytes. At most one extra lookup."""
    frame = body(db, "u_bodies", key)
    if not frame.startswith(b"U"):
        return account.decode(key, frame, variants.MAX_RAW)
    if mode == "hybrid":
        mode = variants.BASE_MODE if frame[1:4] == b"UB1" else "wide"
    check(mode in variants.MODES, "unexpected frame")
    frame = frame[1:]
    base = b""
    if mode == variants.BASE_MODE:
        ref = frame[7:39].hex()
        original = body(db, "u_bodies", ref)
        check(not original.startswith(b"U"), "dependent base")
        base = account.decode(ref, original, variants.MAX_RAW)
    raw = variants.decode(mode, frame, int.from_bytes(frame[3:7], "big"), base)
    check(hashlib.sha256(raw).hexdigest() == key, "wrong canonical digest")
    raw.decode("utf8")
    return raw


def unpack(source, dest, expected):
    check(source.suffix == ".ulab" and checksum(source) == expected, "capsule identity")
    with stage(source, dest, expected) as path:
        with closing(connect(source)) as src, closing(connect(path, True)) as db:
            schema(src, packed=True)
            mode = info(src)
            manifest = src.execute(
                "SELECT value FROM l5_meta WHERE key='u.inventory'"
            ).fetchone()
            check(manifest is not None, "missing manifest")
            for key in keys(src, "u_bodies"):
                raw = read(src, key, mode)
                if body(src, "u_bodies", key).startswith(b"U"):
                    db.execute(
                        "UPDATE u_bodies SET body=? WHERE digest=?",
                        (zlib.compress(raw, 6), key),
                    )
            db.executescript(account.stock.SCHEMA_L5)
            db.execute("INSERT INTO l5_blobs SELECT * FROM u_bodies ORDER BY rowid")
            db.execute("DROP TABLE u_bodies")
            db.execute("DELETE FROM l5_meta WHERE key IN ('u.version','u.inventory')")
            schema(db, packed=False)
            check(inventory(db) == manifest[0], "stock inventory mismatch")
            db.commit()
            db.execute("VACUUM")
        validate(path)
    return {"mode": mode, "bytes": dest.stat().st_size}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["pack", "unpack"])
    cli.add_argument("source", type=Path)
    cli.add_argument("dest", type=Path)
    cli.add_argument("mode_or_sha256")
    args = cli.parse_args()
    action = pack if args.action == "pack" else unpack
    print(json.dumps(action(args.source, args.dest, args.mode_or_sha256)))
