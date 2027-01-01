"""Reduced synthetic volume ladder. Does not simulate seasons or produce L5."""

import hashlib
import json
import resource
import sqlite3
import sys
import tempfile
import zlib
from contextlib import closing
from pathlib import Path

import account
import capsule as c
import variants

STEPS = (1, 5, 10, 25, 50, 100)
LIMIT = 64 << 20


def samples(source):
    """Retain seven complete generated match documents as byte templates."""
    c.validate(source)
    with closing(c.connect(source)) as db:
        for k in c.keys(db, "l5_blobs"):
            raw = account.decode(k, c.body(db, "l5_blobs", k))
            if raw.startswith(b'{"accepted":['):
                obj = json.loads(raw)
                c.check(account.stock.u_text(obj).encode() == raw, "template roundtrip")
                for match in obj["accepted"]:
                    yield account.stock.u_text(match).encode()


def original(pool, index):
    return (
        b'{"match":'
        + pool[(index - 1) % len(pool)]
        + b',"synthetic_season":'
        + str(index).encode()
        + b"}"
    )


def encode(mode, raw):
    stock = zlib.compress(raw, 6)
    if mode == "stock":
        return stock
    proposed = variants.encode(mode, raw)
    return proposed if len(proposed) < len(stock) else stock


def verify(db, pool, mode, i):
    digest, body = db.execute(
        "SELECT digest,body FROM sample WHERE season=?", (i,)
    ).fetchone()
    expected = original(pool, i)
    actual = (
        variants.decode(mode, body, len(expected))
        if body.startswith(b"U")
        else account.decode(digest, body)
    )
    c.check(
        actual == expected and hashlib.sha256(actual).hexdigest() == digest,
        "ladder bytes",
    )


def ladder(path, pool, mode):
    rows = []
    previous = total = stored = 0
    for end in STEPS:
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA page_size=4096")
            db.execute(f"PRAGMA max_page_count={LIMIT // 4096}")
            db.execute(
                "CREATE TABLE IF NOT EXISTS sample(season INTEGER PRIMARY KEY,digest TEXT UNIQUE,body BLOB NOT NULL)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS manifest(version TEXT,mode TEXT)")
            if not previous:
                db.execute("INSERT INTO manifest VALUES('u.synthetic.1',?)", (mode,))
            for i in range(previous + 1, end + 1):
                raw = original(pool, i)
                frame = encode(mode, raw)
                db.execute(
                    "INSERT INTO sample VALUES(?,?,?)",
                    (i, hashlib.sha256(raw).hexdigest(), frame),
                )
                total += len(raw)
                stored += len(frame)
                verify(db, pool, mode, i)
            db.commit()
        c.check(path.stat().st_size <= LIMIT, "disk budget")
        with closing(c.connect(path)) as db:
            verify(db, pool, mode, 1)
            verify(db, pool, mode, end)
            c.check(
                db.execute("SELECT count(*) FROM sample").fetchone()[0] == end,
                "row count",
            )
            index = db.execute(
                "SELECT sum(pgsize) FROM dbstat WHERE name LIKE 'sqlite_autoindex%'"
            ).fetchone()[0]
        rows.append(
            {
                "synthetic_seasons": end,
                "closed_bytes": path.stat().st_size,
                "index_bytes": index,
                "body_bytes": stored,
                "raw_bytes": total,
            }
        )
        previous = end
    return rows


def scale(source):
    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(
        resource.RLIMIT_AS, (min(1 << 30, hard) if hard > 0 else 1 << 30, hard)
    )
    pool = list(samples(source))
    c.check(len(pool) == 7 and sum(map(len, pool)) < 8 << 20, "W61 only")
    output = {}
    for mode in ("stock", "columns", "token"):
        with tempfile.TemporaryDirectory() as temp:
            output[mode] = ladder(Path(temp) / "scale.db", pool, mode)
    return {
        "schema": "u.scale.v1",
        "source_sha256": c.checksum(source),
        "templates": len(pool),
        "rss_peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "modes": output,
    }


if __name__ == "__main__":
    print(json.dumps(scale(Path(sys.argv[1])), indent=2))
