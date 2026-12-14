"""Diagnostic only. Reversible grouping of immutable L5 rows, no SQL rewrite.

Input: two trusted frozen dedicated L5 databases. Never read a live SQLite.
Extract full l5_blobs leaf records along their overflow chains in rowid order.
Store all remaining bytes verbatim, including unused space and page pointers.
The experiment charges the inverse map and a second scratch file to recovery.
No migration, schema change, install, upload or long-term archive format.

SQLite table b-tree and overflow layout per https://sqlite.org/fileformat2.html
sections 1.6 and 1.7. Only the current rowid table with UTF-8 digests is tested.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
import mmap
import multiprocessing
import os
from pathlib import Path
import sqlite3
import struct
import tempfile

from tools import phase8_bench as b


SPAN = struct.Struct(">QI")  # original byte position, number of bytes
END = struct.Struct(">8sQQ32s")
MAGIC = b"p8-l5-v1"
LIMIT = 256 * b.K


def _check(ok):
    if not ok:
        raise ValueError("Unsupported L5 layout or failed byte verification")


def _varint(data, pos):
    value = 0
    for _ in range(8):
        byte = data[pos]
        pos += 1
        value = (value << 7) + (byte & 127)
        if byte < 128:
            return value, pos
    return (value << 8) + data[pos], pos + 1


def _cells(data, root, page_size):
    """Walk only the l5_blobs table. Guard against cycles including overflow."""
    used = set()
    todo = [root]
    usable = page_size - data[20]
    _check(usable >= 480 and len(data) % page_size == 0)
    minimum = (usable - 12) * 32 // 255 - 23

    def page(number):
        _check(1 < number <= len(data) // page_size and number not in used)
        used.add(number)
        return (number - 1) * page_size

    def pointer(pos):
        return struct.unpack_from(">I", data, pos)[0]

    while todo:
        head = page(todo.pop())
        table = data[head]
        _check(table in (5, 13))
        count = struct.unpack_from(">H", data, head + 3)[0]
        header = 12 if table == 5 else 8
        _check(header + 2 * count <= usable)
        cells = struct.unpack_from(f">{count}H", data, head + header)
        _check(all(header + 2 * count <= x < usable for x in cells))
        if table == 5:
            todo.append(pointer(head + 8))
            todo.extend(pointer(head + x) for x in reversed(cells))
            continue
        for offset in cells:
            size, start = _varint(data, head + offset)
            _, start = _varint(data, start)
            _check(0 < size <= min(len(data), 256 * b.M))
            local = size
            if size > usable - 35:
                local = minimum + (size - minimum) % (usable - 4)
                if local > usable - 35:
                    local = minimum
            _check(start + local + (4 if local < size else 0) <= head + usable)
            spans = [(start, local)]
            remaining = size - local
            if remaining:
                nxt = pointer(start + local)
                while remaining:
                    addr = page(nxt)
                    n = min(remaining, usable - 4)
                    spans.append((addr + 4, n))
                    remaining -= n
                    nxt = pointer(addr)
                _check(nxt == 0)
            yield spans


def _records(db, data):
    page_size, = db.execute("PRAGMA page_size").fetchone()
    root, = db.execute(
        "SELECT rootpage FROM sqlite_schema WHERE name='l5_blobs' AND type='table'"
    ).fetchone()
    rows = db.execute("SELECT digest, body FROM l5_blobs ORDER BY rowid")
    for spans, (digest, body) in zip(_cells(data, root, page_size), rows, strict=True):
        record = b"".join(data[start:start + size] for start, size in spans)
        header, _ = _varint(record, 0)
        _check(record[header:] == digest.encode("ascii") + body)
        yield spans, record


def _residual(data, locations):
    pos = 0
    for start, size in sorted(locations):
        _check(pos <= start and start + size <= len(data))
        while pos < start:
            yield data[pos:min(pos + LIMIT, start)]
            pos += min(LIMIT, start - pos)
        pos = start + size
    for offset in range(pos, len(data), LIMIT):
        yield data[offset:offset + LIMIT]


def _batch(parts, minimum):
    buf = bytearray()
    for part in parts:
        if buf and len(buf) + len(part) > LIMIT:
            yield bytes(buf)
            buf.clear()
        for start in range(0, len(part), LIMIT):
            buf.extend(part[start:start + LIMIT])
            if len(buf) >= minimum:
                yield bytes(buf)
                buf.clear()
    if buf:
        yield bytes(buf)


def _split(stream, minimum_kib):
    url = Path(stream.name).resolve().as_uri() + "?mode=ro&immutable=1"
    with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data, closing(
        sqlite3.connect(url, uri=True)
    ) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        locations = []

        def records():
            for spans, record in _records(db, data):
                locations.extend(spans)
                yield record

        yield from _batch(records(), minimum_kib * b.K)
        _check(locations)
        yield from _batch(_residual(data, locations), 64 * b.K)
        yield from _batch((SPAN.pack(*pair) for pair in locations), 64 * b.K)
        yield END.pack(MAGIC, len(data), len(locations), hashlib.sha256(data).digest())


def _invert(data, target, expected):
    _check(hashlib.sha256(data).hexdigest() == expected)
    magic, original, count, digest = END.unpack(data[-END.size:])
    _check(magic == MAGIC and original + count * SPAN.size + END.size == len(data))
    body = 0
    ranges = []
    for pos in range(original, len(data) - END.size, SPAN.size):
        start, n = SPAN.unpack_from(data, pos)
        _check(0 < n <= 65536 and start + n <= original)
        ranges.append((start, n, body))
        body += n
    residual = body
    with target.open("xb") as out:
        for start, n, source in sorted(ranges):
            gap = start - out.tell()
            _check(gap >= 0)
            for i in range(0, gap, LIMIT):
                out.write(data[residual + i:residual + min(i + LIMIT, gap)])
            residual += gap
            out.write(data[source:source + n])
        for i in range(residual, original, LIMIT):
            out.write(data[i:min(i + LIMIT, original)])
        _check(out.tell() == original)
        out.flush()
        os.fsync(out.fileno())
    return digest.hex()


def compare(paths, case, base):
    costs = []

    def recover(index, pin, config, target, decode):
        intermediate = base / "transposed"
        sha = b.rebuild(index, pin, config, intermediate, decode)
        with intermediate.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            expected = _invert(data, target, sha)
        costs.append((intermediate.stat().st_size, *b._disk(base.iterdir())))
        intermediate.unlink()
        return expected

    result = b.pair(paths, case, base, split=_split, recover=recover)
    for step, (transposed, peak, allocated) in zip(result["steps"], costs, strict=True):
        step["map_raw"] = transposed - step["raw"]
        result["peak_scratch"] = max(result["peak_scratch"], peak)
        if allocated is not None:
            result["peak_allocated"] = max(result["peak_allocated"], allocated)
    return result


def _run(label, paths, codec, level, layout):
    with tempfile.TemporaryDirectory(prefix="p8-l5-") as work:
        case = b.Case(codec, level, layout, 1024)
        operation = b.pair if layout == 4 else compare
        result = operation(paths, case, Path(work))
        name = {4: "grouped_4KiB", 0: "l5_record", 64: "l5_batch_64KiB"}[layout]
        # Here case[2] denotes the min batch KiB for L5 (0 = individual).
        print("P8PAYLOAD", json.dumps(dict(label=label, layout=name, **result),
                                     separators=(",", ":")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=2, type=Path)
    parser.add_argument("--label", choices=("l5", "small", "controlled", "early", "mid", "late"), default="l5")
    args = parser.parse_args()
    paths = [b._frozen(path) for path in args.paths]
    codec, level = "zstd", 1
    try:
        b.codec(b.Case(codec, level))
    except (OSError, AttributeError):
        codec, level = "zlib", 6
    for layout in (4, 0, 64):
        child = multiprocessing.get_context("spawn").Process(
            target=_run, args=(args.label, paths, codec, level, layout)
        )
        child.start()
        child.join()
        if child.exitcode != 0:
            raise SystemExit("Payload comparison incomplete")


if __name__ == "__main__":
    main()
