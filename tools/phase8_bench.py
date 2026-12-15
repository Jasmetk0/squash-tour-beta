"""Disposable SQLite pair benchmark. Never run on live data or use as an archive.

Only local, already validated snapshots. Private scratch and aggregate stdout.
No cloud, external commands, engine imports, package installation or format change.
Use Linux for per-process rusage and optional system Zstandard/LZ4 comparisons.
"""

from __future__ import annotations

import argparse
from contextlib import closing
import ctypes as ct
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import lzma
import multiprocessing
import os
from pathlib import Path
import platform
import sqlite3
import struct
import tempfile
import time
import zlib

try:
    import resource
except ImportError:
    resource = None


K = 1024
M = K * K
# pack number, frame offset & length, inflated length, chunk offset & length, raw SHA
ROW = struct.Struct(">6I32s")
SCHEMA = "p8.disposable.bench.1"


@dataclass(frozen=True)
class Case:
    codec: str
    level: int
    kib: int = 64  # 0 selects content-defined splits
    group: int = 0  # KiB of unique bytes per independent compressed frame
    pack: int = 4  # MiB, immutable transport object target

    def key(self):
        return [self.codec, self.level, self.kib, self.group, self.pack]


def cases(quick):
    yield from (
        Case("raw", 0), Case("zlib", 1), Case("zlib", 6), Case("zlib", 6, 256),
        Case("lz4", 0), Case("zstd", 6),
        *(Case("zstd", 1, size) for size in (4, 64, 256, 1024, 0)),
        Case("zstd", 1, 4, 1024), Case("zstd", 1, 64, 1024),
    )
    if not quick:
        yield from (
            Case("zlib", 9), Case("lz4", 9), Case("zstd", 9),
            Case("zlib", 6, 0), Case("zlib", 6, 4, 1024),
            Case("zstd", 1, pack=1), Case("zstd", 1, pack=16),
        )


def _system_library(name):
    """Fixed distro ABI and absolute system paths. Never probe the working tree."""
    _check(name in ("lz4", "zstd"))
    if platform.system() == "Linux" and platform.machine() in ("x86_64", "aarch64"):
        for directory in (f"/usr/lib/{platform.machine()}-linux-gnu", "/usr/lib64"):
            path = Path(directory) / f"lib{name}.so.1"
            if path.is_file():
                return ct.CDLL(str(path))
    raise OSError("Optional system library unavailable")


def _bind(lib, symbol, result, *args):
    fn = getattr(lib, symbol)
    fn.argtypes = args
    fn.restype = result
    return fn


def _check(ok):
    if not ok:
        raise ValueError("Invalid benchmark frame, input or reconstruction")


def _zlib_decode(data, expected):
    obj = zlib.decompressobj()
    raw = obj.decompress(data, expected + 1)
    _check(obj.eof and not obj.unused_data and len(raw) == expected)
    return raw


def codec(case):
    """Return bounded (compress, decompress, runtime version) for local experiment."""
    if case.codec == "raw":
        return bytes, lambda data, n: data if len(data) == n else b"", "identity"
    if case.codec == "zlib":
        return lambda data: zlib.compress(data, case.level), _zlib_decode, zlib.ZLIB_RUNTIME_VERSION

    lib = _system_library(case.codec)
    ptr, integer, size = ct.c_void_p, ct.c_int, ct.c_size_t
    if case.codec == "zstd":
        version = _bind(lib, "ZSTD_versionNumber", ct.c_uint)()
        bound = _bind(lib, "ZSTD_compressBound", size, size)
        enc = _bind(lib, "ZSTD_compress", size, ptr, size, ptr, size, integer)
        dec = _bind(lib, "ZSTD_decompress", size, ptr, size, ptr, size)
    else:
        version = _bind(lib, "LZ4_versionNumber", integer)()
        bound = _bind(lib, "LZ4_compressBound", integer, integer)
        symbol = "LZ4_compress_HC" if case.level else "LZ4_compress_default"
        extra = (integer,) if case.level else ()
        enc = _bind(lib, symbol, integer, ptr, ptr, integer, integer, *extra)
        dec = _bind(lib, "LZ4_decompress_safe", integer, ptr, ptr, integer, integer)

    def compress(raw):
        _check(0 < len(raw) <= M)
        n = bound(len(raw))
        _check(0 < n <= 2 * M)
        dst = ct.create_string_buffer(n)
        if case.codec == "zstd":
            used = enc(dst, n, raw, len(raw), case.level)
        elif case.level:
            used = enc(raw, dst, len(raw), n, case.level)
        else:
            used = enc(raw, dst, len(raw), n)
        _check(0 < used <= n)
        return dst[:used]

    def decompress(data, expected):
        _check(0 < expected <= M and 0 < len(data) <= 2 * M)
        dst = ct.create_string_buffer(expected)
        if case.codec == "zstd":
            used = dec(dst, expected, data, len(data))
        else:
            used = dec(data, dst, len(data), expected)
        _check(used == expected)
        return dst.raw

    return compress, decompress, version


def chunks(stream, kib):
    if kib:
        while data := stream.read(kib * K):
            yield data
        return
    # Page-granular CDC. One boundary predicate per 4 KiB, min 16, cap 256.
    buf = bytearray()
    while page := stream.read(4 * K):
        buf.extend(page)
        if len(buf) >= 256 * K or (len(buf) >= 16 * K and zlib.crc32(page) % 16 == 0):
            yield bytes(buf)
            buf.clear()
    if buf:
        yield bytes(buf)


def _write(path, data):
    with path.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


class Writer:
    """Group only novel blocks. Each index can address older packs directly."""

    def __init__(self, base, case, encode):
        self.base = base
        self.case = case
        self.encode = encode
        self.frames = {}
        self.packs = {}
        self.pending = {}
        self.group = bytearray()
        self.buffer = bytearray()

    def _seal(self):
        if self.buffer:
            number = len(self.packs)
            _write(self.base / f"p{number}", self.buffer)
            self.packs[number] = [len(self.buffer), hashlib.sha256(self.buffer).hexdigest()]
            self.buffer.clear()

    def _flush(self):
        if not self.group:
            return
        data = self.encode(bytes(self.group))
        if len(self.buffer) + len(data) > self.case.pack * M:
            self._seal()
        frame = len(self.packs), len(self.buffer), len(data), len(self.group)
        self.buffer.extend(data)
        for digest, location in self.pending.items():
            self.frames[digest] = ROW.pack(*frame, *location, digest)
        self.pending.clear()
        self.group.clear()

    def add(self, source, index, split=chunks):
        sequence = []
        sha = hashlib.sha256()
        size = 0
        with source.open("rb") as stream:
            for raw in split(stream, self.case.kib):
                sha.update(raw)
                size += len(raw)
                key = hashlib.sha256(raw).digest()
                sequence.append(key)
                if key not in self.frames and key not in self.pending:
                    if len(self.group) + len(raw) > self.case.group * K:
                        self._flush()
                    self.pending[key] = (len(self.group), len(raw))
                    self.group.extend(raw)
        self._flush()
        self._seal()
        rows = [self.frames[key] for key in sequence]
        needed = {struct.unpack_from(">I", row)[0] for row in rows}
        packs = {number: self.packs[number] for number in sorted(needed)}
        header = [SCHEMA, self.case.key(), size, sha.hexdigest(), packs]
        data = json.dumps(header, separators=(",", ":")).encode() + b"\n" + b"".join(rows)
        _write(index, data)
        # Repeated raw chunks encode identically. Shared frames cannot be added per chunk.
        compressed = None if self.case.group else sum(struct.unpack_from(">I", row, 8)[0] for row in rows)
        return hashlib.sha256(data).digest(), dict(
            chunks=len(rows), fetch=len(data) + sum(p[0] for p in packs.values()),
            fetch_objects=len(packs) + 1, compressed_no_dedup=compressed,
        )


def rebuild(index, pin, case, target, decode):
    """New reader, with only one index and its referenced packs. No writer state."""
    data = index.read_bytes()
    _check(hashlib.sha256(data).digest() == pin)
    header, rows = data.split(b"\n", 1)
    schema, config, size, expected, packs = json.loads(header)
    _check(schema == SCHEMA and config == case.key() and size > 0)

    for number, (n, digest) in packs.items():
        _check(number.isdecimal() and 0 < n <= case.pack * M)
        with (index.parent / f"p{number}").open("rb") as stream:
            payload = stream.read(n + 1)
        _check(len(payload) == n and hashlib.sha256(payload).hexdigest() == digest)
        del payload

    @lru_cache(maxsize=4)
    def frame(number, offset, length, total):
        _check(0 < total <= M and length and offset + length <= packs[str(number)][0])
        with (index.parent / f"p{number}").open("rb") as stream:
            stream.seek(offset)
            data = stream.read(length)
        _check(len(data) == length)
        return decode(data, total)

    with target.open("xb") as stream:
        for number, offset, length, total, start, n, key in ROW.iter_unpack(rows):
            _check(n and start + n <= total and stream.tell() + n <= size)
            raw = frame(number, offset, length, total)[start:start + n]
            _check(hashlib.sha256(raw).digest() == key)
            stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
        _check(stream.tell() == size)
    return expected


def _measure(operation, *args):
    def usage():
        if resource is None:
            return 0, 0, None
        stats = resource.getrusage(resource.RUSAGE_SELF)
        rss = stats.ru_maxrss // 1024 if platform.system() == "Darwin" else stats.ru_maxrss
        return stats.ru_inblock, stats.ru_oublock, rss

    ri, wi, _ = usage()
    start, cpu = time.perf_counter(), time.process_time()
    result = operation(*args)
    wall_s, cpu_s = time.perf_counter() - start, time.process_time() - cpu
    ro, wo, rss = usage()
    return result, [round(wall_s, 6), round(cpu_s, 6), rss,
                    None if rss is None else ro - ri, None if rss is None else wo - wi]


def _verify(original, restored, expected):
    sha = hashlib.sha256()
    with original.open("rb") as source, restored.open("rb") as clone:
        while raw := source.read(M):
            _check(raw == clone.read(len(raw)))
            sha.update(raw)
        _check(not clone.read(1) and sha.hexdigest() == expected)


def _disk(paths):
    stats = [path.stat() for path in paths]
    allocated = sum(s.st_blocks * 512 for s in stats) if hasattr(stats[0], "st_blocks") else None
    return sum(s.st_size for s in stats), allocated


def pair(paths, case, base, *, split=chunks, recover=rebuild):
    """Report arrays in input order. RSS is the running high-water mark."""
    _check(len(paths) == 2 and not any(base.iterdir()))
    try:
        encode, decode, version = codec(case)
    except (OSError, AttributeError):
        return {"case": case.key(), "status": "library_unavailable"}
    writer = Writer(base, case, encode)
    pins = []
    steps = []
    total = peak = 0
    peak_allocated = None
    for i, source in enumerate(paths):
        index = base / f"i{i}"
        (pin, step), cost = _measure(writer.add, source, index, split)
        pins.append((index, pin))
        n, allocated = _disk(base.iterdir())
        index_size = index.stat().st_size
        steps.append(dict(raw=source.stat().st_size, new=n - total, index=index_size, pack=cost, **step))
        total = n
    del writer
    objects = len(list(base.iterdir()))
    for step, source, (index, pin) in zip(steps, paths, pins, strict=True):
        target = base / "restored"
        expected, step["restore"] = _measure(recover, index, pin, case, target, decode)
        _, step["verify"] = _measure(_verify, source, target, expected)
        peak = max(peak, total + target.stat().st_size)
        if allocated is not None:
            peak_allocated = max(peak_allocated or 0, allocated + target.stat().st_blocks * 512)
        target.unlink()  # only this disposable comparison copy
    return dict(case=case.key(), version=version, steps=steps, objects=objects,
                stored=total, allocated=allocated, peak_scratch=peak, peak_allocated=peak_allocated, byte_equal=True)


def _component(db, digest):
    body, = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
    if body.startswith(b"\xfd7zXZ\x00"):
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128 * M)
    else:
        decoder = zlib.decompressobj()
    raw = decoder.decompress(body, 16 * M)
    _check(decoder.eof and not decoder.unused_data and hashlib.sha256(raw).hexdigest() == digest)
    return json.loads(raw)


def _closed(db):
    """Resolve closure from HEAD, not the unauthenticated l5_index shortcut."""
    (header, root), = db.execute(
        "SELECT r.header, b.head_root FROM l5_branches b "
        "JOIN l5_revisions r ON b.head_revision_id = r.revision_id AND r.root = b.head_root"
    ).fetchall()
    _check(hashlib.sha256(header).hexdigest() == root)
    summary = _component(db, json.loads(header)["summary"])
    segments, elements = set(), set()
    for seq in summary["closed"].values():
        segments.update(seq["tail"])
        for page in seq["pages"]:
            segments.update(_component(db, page)["segments"])
    for segment in segments:
        elements.update(_component(db, segment)["elements"])
    return segments, elements


def segments(paths):
    """Payload-only upper bound on reusable bytes, not a reconstruction method."""
    previous = {}
    report = []
    for path in paths:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='l5_blobs' AND type='table'").fetchone():
                report.append(None)
                previous = {}
                continue
            closed, elements = _closed(db)
            current = {key: (len(body), hashlib.sha256(body).digest())
                       for key, body in db.execute("SELECT digest, body FROM l5_blobs")}
            result = {}
            for group, keys in (("all", current), ("segments", closed), ("elements", elements)):
                result[group] = dict(
                    count=len(keys), payload=sum(current[k][0] for k in keys),
                    exact_reuse=sum(current[k][0] for k in keys if previous.get(k) == current[k]),
                    reencoded=sum(1 for k in keys if k in previous and previous[k] != current[k]),
                )
            report.append(result)
            previous = current
    return report


def _emit(label, report):
    print("P8BENCH", json.dumps(dict(label=label, **report), separators=(",", ":")), flush=True)


def _run(label, paths, case):
    if case is None:
        report, cost = _measure(segments, paths)
        _emit(label, dict(l5_payload_only=report, probe=cost))
    else:
        with tempfile.TemporaryDirectory(prefix="p8-") as work:
            _emit(label, pair(paths, case, Path(work)))


def _frozen(path):
    _check(path.is_file() and not path.is_symlink() and not any(p.is_symlink() for p in path.parents))
    path = path.resolve(strict=True)
    for suffix in ("-wal", "-journal"):
        sidecar = Path(str(path) + suffix)
        _check(not sidecar.is_symlink() and (not sidecar.exists() or sidecar.stat().st_size == 0))
    with path.open("rb") as stream:
        _check(stream.read(16) == b"SQLite format 3\x00")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=2, type=Path)
    parser.add_argument("--label", choices=("native", "l5", "small", "controlled", "early", "mid", "late"),
                        required=True)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    paths = [_frozen(p) for p in args.paths]
    _emit(args.label, dict(schema=SCHEMA, python=platform.python_version(), system=platform.system(),
                           case_order=["codec", "level", "block_KiB_or_zero_CDC", "group_KiB", "pack_MiB"],
                           costs=["wall_s", "cpu_s", "process_peak_KiB", "inblock", "oublock"]))
    for case in (*cases(args.quick), None):
        child = multiprocessing.get_context("spawn").Process(target=_run, args=(args.label, paths, case))
        child.start()
        child.join()
        if child.exitcode != 0:
            raise SystemExit("Benchmark failed before completion")


if __name__ == "__main__":
    main()
