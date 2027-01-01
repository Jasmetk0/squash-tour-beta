"""Experimental byte filters for canonical L5 bodies. No JSON parsing or rewriting.

Call only on authenticated input. The lab container independently binds each
original digest, checks content and restricts base links to depth one.
"""

import hashlib
import os
import re
import struct
import zlib
from collections import Counter

BASE_MODE = "base"
MODES = ("token", BASE_MODE, "columns", "wide")
MAX_RAW = 64 << 20
MAX_FRAME = 65 << 20
_BLOCK = 1 << 20
_TAGS = {"token": b"UT1", BASE_MODE: b"UB1", "columns": b"UC1", "wide": b"UC4"}
_LENGTH = struct.Struct(">I")
_EDGES = struct.Struct(">32sII")
_TOKEN = re.compile(rb'"[a-zA-Z0-9._:/-]{3,159}":?')
_FIELD = re.compile(
    rb'("[a-zA-Z0-9_]{1,63}":)("[a-zA-Z0-9._:/-]{0,192}"|[a-z0-9.+-]{1,128})(?=[,}\]])'
)
_REFERENCE = re.compile(rb"\xff(.)", re.DOTALL)


def _require(condition):
    if not condition:
        raise ValueError("Invalid U frame or bounds")


def _check(mode, base):
    _require(type(mode) is str and mode in MODES)
    _require(type(base) is bytes and len(base) <= MAX_RAW)


def _inflate(data, limit, dictionary=b""):
    inflater = zlib.decompressobj(zdict=dictionary)
    try:
        out = inflater.decompress(data, limit + 1)
    except zlib.error as exc:
        raise ValueError("Invalid deflate member") from exc
    _require(len(out) <= limit and inflater.eof and not inflater.unused_data
             and not inflater.unconsumed_tail)
    return out


def _common(a, b, limit, trailing=False):
    """Match bytes from one edge. Stop before the other matched edge."""
    start = 0
    while start < limit:
        end = min(start + 8192, limit)
        section = slice(-end, -start or None) if trailing else slice(start, end)
        if a[section] == b[section]:
            start = end
        else:
            # One unequal chunk. Count its matching bytes without crossing it.
            for i in range(start, end):
                pos = -1 - i if trailing else i
                if a[pos] != b[pos]:
                    return i
    return start


def _base_frame(raw, base):
    limit = min(len(raw), len(base))
    left = _common(raw, base, limit)
    right = _common(raw, base, limit - left, trailing=True)
    metadata = _EDGES.pack(hashlib.sha256(base).digest(), left, right)
    compressor = zlib.compressobj(6, zdict=base[left:left + 32768])
    stream = compressor.compress(memoryview(raw)[left:len(raw) - right])
    return metadata + stream + compressor.flush()


def _unbase(data, size, base):
    _require(len(data) > _EDGES.size)
    digest, left, right = _EDGES.unpack_from(data)
    _require(left + right <= min(size, len(base)) and hashlib.sha256(base).digest() == digest)
    middle = _inflate(data[_EDGES.size:], size - left - right, base[left:left + 32768])
    _require(len(middle) == size - left - right)
    view = memoryview(base)
    return b"".join((view[:left], middle, view[len(base) - right:]))


def _dictionary(keys):
    return bytes([len(keys)]) + b"".join(bytes([len(k)]) + k for k in keys)


def _tokenize(block):
    counts = Counter(match[0] for match in _TOKEN.finditer(block[:131072]))
    keys = [k for k, count in counts.most_common(255) if count > 1]
    if not keys:
        return block
    refs = {k: bytes((255, i)) for i, k in enumerate(keys)}
    mask = _TOKEN.sub(lambda m: refs.get(m[0], m[0]), block)
    return _dictionary(keys) + mask


def _channels(keys):
    """Put related hash fields together in encounter order within one column."""
    indices = {}
    return [indices.setdefault(b"" if k.endswith(b'_hash":') else k, len(indices)) for k in keys]


def _separate(block):
    """Keep lexical values, including all signs, quotes and decimal digits."""
    counts = Counter(m[1] for m in _FIELD.finditer(block))
    keys = [k for k, count in counts.most_common(255) if count > 1]
    if not keys:
        return block
    keys.sort(key=lambda k: k[::-1])
    ids = _channels(keys)
    streams = [bytearray() for _ in range(max(ids) + 1)]
    columns = {k: (bytes((255, i)), streams[ids[i]]) for i, k in enumerate(keys)}

    def extract(match):
        if record := columns.get(match[1]):
            ref, col = record
            col.extend(match[2])
            col.append(0)
            return ref
        return match[0]

    mask = _FIELD.sub(extract, block)
    pieces = [_dictionary(keys), _LENGTH.pack(len(mask)), mask]
    for col in streams:
        pieces.extend((_LENGTH.pack(len(col)), col))
    return b"".join(pieces)


class _Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, n):
        end = self.pos + n
        _require(end <= len(self.data))
        result = self.data[self.pos:end]
        self.pos = end
        return result

    def byte(self):
        return self.take(1)[0]

    def record(self):
        return self.take(_LENGTH.unpack(self.take(_LENGTH.size))[0])

    def finished(self):
        return self.pos == len(self.data)


def _restore(data, size, columns, accelerator=None):
    reader = _Reader(data)
    keys = [reader.take(reader.byte()) for _ in range(reader.byte())]
    _require(keys and len(set(keys)) == len(keys))
    pattern = _FIELD_KEY if columns else _TOKEN
    _require(all(pattern.fullmatch(k) for k in keys))
    if accelerator is not None:
        return accelerator(data, size, bytes(_channels(keys)) if columns else b"")
    if columns:
        mask = reader.record()
        ids = _channels(keys)
        values = [reader.record() for _ in range(max(ids) + 1)]
        offsets = [0] * len(values)
        _require(reader.finished())
    else:
        mask = data[reader.pos:]
    out = bytearray()
    start = 0
    for m in _REFERENCE.finditer(mask):
        i = mask[m.start() + 1]
        _require(i < len(keys))
        out.extend(mask[start:m.start()])
        out.extend(keys[i])
        if columns:
            slot = ids[i]
            col = values[slot]
            offset = offsets[slot]
            end = col.find(b"\x00", offset, offset + 195)
            _require(end > offset)
            out.extend(col[offset:end])
            offsets[slot] = end + 1
        _require(len(out) <= size)
        start = m.end()
    _require(not mask[start:].endswith(b"\xff"))
    out.extend(mask[start:])
    _require(len(out) == size and (not columns or all(
        pos == len(col) for pos, col in zip(offsets, values)
    )))
    return out


_FIELD_KEY = re.compile(rb'"[a-zA-Z0-9_]{1,63}":')


def _block_sizes(mode, size):
    width = 4 * _BLOCK if mode == "wide" else _BLOCK
    for pos in range(0, max(1, size), width):
        yield min(width, size - pos)


def encode(mode: str, raw: bytes, base: bytes = b"") -> bytes:
    """Encode bytes. The base mode can use one independently stored object."""
    _check(mode, base)
    _require(type(raw) is bytes and len(raw) <= MAX_RAW)
    header = _TAGS[mode] + _LENGTH.pack(len(raw))
    if mode == BASE_MODE:
        return header + _base_frame(raw, base)
    transform = _tokenize if mode == "token" else _separate
    if mode != "token" and "U_ENCODER" in os.environ:
        from fast_columns import separate
        transform = separate
    result = bytearray(header)
    pos = 0
    for size in _block_sizes(mode, len(raw)):
        block = raw[pos:pos + size]
        data = block if b"\xff" in block else transform(block)
        # Equality of inflated length identifies the literal path.
        packed = zlib.compress(data if len(data) < size else block, 6)
        result.extend(_LENGTH.pack(len(packed)))
        result.extend(packed)
        pos += size
    _require(len(result) <= MAX_FRAME)
    return bytes(result)


def decode(mode: str, frame: bytes, size: int, base: bytes = b"") -> bytes:
    """Return original bytes or raise ValueError. Caller must verify their digest."""
    _check(mode, base)
    _require(type(size) is int and 0 <= size <= MAX_RAW)
    _require(type(frame) is bytes and len(frame) <= MAX_FRAME)
    accelerator = None
    if "U_NATIVE" in os.environ:
        from native import load

        accelerator = load(os.environ["U_NATIVE"])
    reader = _Reader(frame)
    _require(reader.take(3) == _TAGS[mode])
    _require(reader.take(4) == _LENGTH.pack(size))
    if mode == BASE_MODE:
        return _unbase(memoryview(frame)[reader.pos:], size, base)
    result = bytearray()
    for n in _block_sizes(mode, size):
        packed = reader.record()
        _require(len(packed) <= n + (n >> 10) + 32)
        data = _inflate(packed, n)
        result.extend(data if len(data) == n else _restore(data, n, mode != "token", accelerator))
    _require(reader.finished() and len(result) == size)
    return bytes(result)
