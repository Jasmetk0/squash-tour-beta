"""Offline packing and transaction experiment. No production writer or imports.

Default input is synthetic. Optional input is one trusted private, uncompressed
canonical GlobalSlot JSON file and its expected SHA-256 from the source store.
This measures splitting accepted records, not semantics, RSS or L5 acceptance.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import zipfile
import zlib

LIMIT = 128 << 20
PREFIX = '{"accepted":['


def digest(body):
    return hashlib.sha256(body).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def synthetic():
    rows = [
        {"match_id": f"m{i}", "result": {"rally_log": [
            {"time": j * 15, "marker": 'č],"authorities":[', "score": [i, j]}
            for j in range(40 + i % 37)
        ]}}
        for i in range(80)
    ]
    return json.dumps({"accepted": rows, "authorities": []},
                      ensure_ascii=False, separators=(",", ":")).encode()


def split(raw):
    """Return byte-exact pieces. No reserialization of numbers, Unicode or keys."""
    value = raw.decode("utf-8")
    require(value.startswith(PREFIX), "unknown slot shape")
    decoder = json.JSONDecoder()
    pos = len(PREFIX)
    require(not value.startswith("]", pos), "empty accepted list needs no split")
    ids, records = set(), []
    while True:
        row, stop = decoder.raw_decode(value, pos)
        mid = row["match_id"]
        require(type(mid) is str and mid and mid not in ids, "invalid or duplicate match")
        ids.add(mid)
        records.append(value[pos:stop].encode())
        if value.startswith('],"authorities":[', stop):
            break
        require(value[stop:stop + 1] == ",", "bad record separator")
        pos = stop + 1
    return records, value[stop:].encode()


def unpack(body, expected, length):
    require(0 < length <= LIMIT, "invalid block length")
    z = zlib.decompressobj()
    raw = z.decompress(body, length + 1)
    require(z.eof and not z.unused_data and not z.unconsumed_tail, "invalid stream")
    require(len(raw) == length and digest(raw) == expected, "block mismatch")
    return raw


def trial(records, tail, width, expected):
    h = hashlib.sha256(PREFIX.encode())
    packed = decoded = largest = 0
    selected = len(records) // 2
    for start in range(0, len(records), width):
        raw = b",".join(records[start:start + width])
        body = zlib.compress(raw, 6)
        packed += len(body)
        largest = max(largest, len(raw))
        if start <= selected < start + width:
            decoded = len(raw)
        if start:
            h.update(b",")
        h.update(unpack(body, digest(raw), len(raw)))
    h.update(unpack(zlib.compress(tail), digest(tail), len(tail)))
    require(h.hexdigest() == expected, "logical event mismatch")
    return dict(width=width, accepted_packed=packed, largest_block_raw=largest,
                single_detail_raw=decoded, tail_packed=len(zlib.compress(tail)))


class Injected(Exception):
    pass


def transaction_probe():
    """Two connections across a WAL commit. All writes are to a new disposable DB."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lab.db"
        w = sqlite3.connect(path, isolation_level=None)
        r = sqlite3.connect(path, isolation_level=None)
        try:
            require(w.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal", "WAL required")
            w.executescript("""
                CREATE TABLE cold(id TEXT PRIMARY KEY, body BLOB);
                CREATE TABLE hot(id TEXT PRIMARY KEY, source TEXT REFERENCES cold(id));
                CREATE TABLE heads(id TEXT PRIMARY KEY, epoch INTEGER);
                INSERT INTO heads VALUES ('a',0),('b',0);
                CREATE TABLE receipt(id TEXT PRIMARY KEY, epoch INTEGER);
                PRAGMA foreign_keys=ON;
            """)
            raw = b"sample"
            key = digest(raw)
            changes = [
                ("INSERT INTO cold VALUES (?,?)", (key, zlib.compress(raw))),
                ("INSERT INTO hot VALUES ('m',?)", (key,)),
                ("UPDATE heads SET epoch=1 WHERE id='a' AND epoch=0", ()),
                ("UPDATE heads SET epoch=1 WHERE id='b' AND epoch=0", ()),
                ("INSERT INTO receipt VALUES ('extend',1)", ()),
            ]

            def view():
                return r.execute("""
                    SELECT (SELECT count(*) FROM cold), (SELECT count(*) FROM hot),
                           (SELECT sum(epoch) FROM heads), (SELECT count(*) FROM receipt)
                """).fetchone()

            before = (0, 0, 0, 0)
            for fault in range(1, len(changes) + 2):
                r.execute("BEGIN")
                require(view() == before, "old state")
                w.execute("BEGIN IMMEDIATE")
                try:
                    for n, (sql, args) in enumerate(changes, 1):
                        require(w.execute(sql, args).rowcount == 1, "conflict")
                        if n == fault:
                            raise Injected
                    w.commit()
                except Injected:
                    w.rollback()
                require(view() == before, "reader saw partial batch")
                r.commit()
                if fault <= len(changes):
                    require(view() == before, "rollback")
            require(view() == (1, 1, 2, 1), "publication")
            body, = r.execute("SELECT body FROM cold JOIN hot ON cold.id=hot.source").fetchone()
            require(unpack(body, key, len(raw)) == raw, "body")
            for bad in (body[:-1], body + b"x", zlib.compress(b"forged")):
                try:
                    unpack(bad, key, len(raw))
                except (ValueError, zlib.error):
                    continue
                raise AssertionError("invalid body accepted")
            return {"rollback_points": len(changes), "bad_bodies": 3}
        finally:
            r.close()
            w.close()


class OffsetStream(io.BytesIO):
    """Simulate a non-archive prefix. The ZIP reader must not read that prefix."""

    base = (1 << 32) + 17

    def tell(self):
        return self.base + super().tell()

    def seek(self, offset, whence=0):
        if whence == 0:
            offset -= self.base
        return self.base + super().seek(offset, whence)


def zip64_probe():
    stream = OffsetStream()
    with zipfile.ZipFile(stream, "w", allowZip64=True) as archive:
        archive.writestr("segment", b"sample", compress_type=zipfile.ZIP_STORED)
    with zipfile.ZipFile(stream) as archive:
        info = archive.getinfo("segment")
        require(info.header_offset == stream.base, "truncated ZIP64 offset")
        require(archive.read(info) == b"sample", "ZIP64 round trip")
    return {"virtual_offset": stream.base, "actual_bytes": len(stream.getvalue())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slot", type=Path)
    parser.add_argument("--sha256")
    args = parser.parse_args()
    require(bool(args.slot) == bool(args.sha256), "supply both slot and digest")
    if args.slot:
        require(args.slot.is_file(), "regular file required")
        with args.slot.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        require(len(raw) <= LIMIT and digest(raw) == args.sha256, "input size or digest")
    else:
        raw = synthetic()
    records, tail = split(raw)
    widths = sorted({min(n, len(records)) for n in (1, 4, 8, 16, len(records))})
    report = {"synthetic": not args.slot, "bytes": len(raw), "records": len(records),
              "original_packed": len(zlib.compress(raw, 6)), "zlib": zlib.ZLIB_RUNTIME_VERSION,
              "variants": [trial(records, tail, n, digest(raw)) for n in widths],
              "sqlite": transaction_probe(), "zip64": zip64_probe()}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
