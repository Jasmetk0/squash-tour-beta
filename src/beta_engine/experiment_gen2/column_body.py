"""Opt-in: store a large text laid out by columns. No text, digest, root or header changes.

A match slot or a sporting week is canonical JSON with many objects of the same
kind. zlib sees them one after another and finds a repetition only within the
last 32 KiB. Here the values of one field stand together, so zlib gets similar
values side by side and less than half of the bytes to work on:

* The names of an object are written once for all objects with the same names.
* Every (object kind, field) and the first four places of a list have streams of
  their own; later places of a list share the fifth.
* An object or list of at least 48 bytes that already occurred in the same text
  is a reference to it.
* A SHA-256 text is written once as 32 bytes, later uses are references. These
  bytes are random, so they stand outside the zlib stream.

A value is never interpreted: a number keeps its characters. The writer decodes
its result again and declines unless it is exactly the original text, and every
reader still proves the SHA-256 of the complete text, as for any other body.

Body: ``G2C1``, three little-endian 64-bit sizes (text, hashes, streams), the
hashes, one zlib stream of the streams. The streams are

    shapes   count, then for each: count of names, each name with its quotes, newline
    columns  count, then for each: 2 * values + (1 if all have one kind, which
             follows as a byte), sizes of its five streams
    kinds    one byte per value, for columns with several kinds
    streams  per column: shape numbers, list counts, references to objects and
             lists, references to hashes, other values as text with a newline

Columns are numbered in the order in which reading the text needs them. A kind
is ``O`` object, ``A`` list, ``R`` repeated object or list, ``N`` new hash,
``H`` earlier hash, ``V`` other value. A reference counts back from the newest
one and is written as the zigzag difference to the last of its column. A kind
of object without names occurs once at most, and no column is empty.

``SQUASH_GEN2_COLUMN_BODIES=1`` writes these bodies for texts from 64 KiB. It
needs the compiled module; without it texts keep their zlib body. Reading needs
no switch, and ``_read`` below is a complete decoder without the module. An
engine from before this file cannot read such a career. The switch goes before
``SQUASH_GEN2_DENSE_ARCHIVE``: a text laid out by columns is not packed as xz.
"""

import os
import struct
import zlib

from beta_engine.experiment_gen2 import threaded_deflate
from beta_engine.experiment_gen2.native_target import supported_target

FLAG = "SQUASH_GEN2_COLUMN_BODIES"
MAGIC = b"G2C1"
SMALLEST = 1 << 16
REPEAT = 48
PLACES = 5
DEPTH = 128
_SIZES = struct.Struct("<QQQ")
_HEAD = len(MAGIC) + _SIZES.size


class DamagedColumns(ValueError):
    pass


def native_columns():
    """The compiled module, or None."""
    if not supported_target():
        return None
    try:
        from beta_engine.experiment_gen2 import _g2_canonical
    except ImportError:
        return None
    return _g2_canonical if hasattr(_g2_canonical, "columns_decode") else None


def column_writer():
    """``raw -> body or None`` when these bodies are switched on and can be written, else None."""
    if os.environ.get(FLAG) != "1":
        return None
    native = native_columns()
    return None if native is None else lambda raw, level: column_body(native, raw, level)


def column_body(native, raw, level=6):
    if len(raw) < SMALLEST:
        return None
    try:
        parts = native.columns_encode(raw)
    except MemoryError:  # zlib needs far less at once, so this Save can still succeed
        return None
    if parts is None:
        return None
    hashes, streams = parts
    return b"".join((MAGIC, _SIZES.pack(len(raw), len(hashes), len(streams)), hashes,
                     threaded_deflate.compress(streams, level)))


def column_text(body, limit):
    """The text of a body that starts with ``MAGIC``. The caller proves its digest."""
    if len(body) < _HEAD:
        raise DamagedColumns("truncated or has trailing bytes")
    size, hashed, streamed = _SIZES.unpack_from(body, len(MAGIC))
    if size > limit or streamed > limit or hashed > len(body) - _HEAD:
        raise DamagedColumns("sizes out of range")
    inflater = zlib.decompressobj()
    try:
        # One byte more than announced shows a longer stream without inflating it.
        streams = inflater.decompress(memoryview(body)[_HEAD + hashed:], streamed + 1)
    except zlib.error as exc:
        raise DamagedColumns(f"does not inflate ({exc})") from exc
    if len(streams) != streamed or not inflater.eof or inflater.unused_data:
        raise DamagedColumns("truncated or has trailing bytes")
    hashes, native = body[_HEAD:_HEAD + hashed], native_columns()
    try:
        return _read(hashes, streams, size) if native is None else native.columns_decode(hashes, streams, size)
    except ValueError as exc:
        raise DamagedColumns("columns do not fit together") from exc


class _Cursor:
    __slots__ = ("data", "at", "end")

    def __init__(self, data, at, end):
        self.data, self.at, self.end = data, at, end

    def byte(self):
        if self.at == self.end:
            raise DamagedColumns
        self.at += 1
        return self.data[self.at - 1]

    def number(self):
        value = 0
        for shift in range(0, 63, 7):
            part = self.byte()
            value |= (part & 127) << shift
            if part < 128:
                return value
        raise DamagedColumns

    def difference(self):
        value = self.number()
        return (value >> 1) ^ -(value & 1)

    def line(self):
        found = self.data.find(b"\n", self.at, self.end)
        if found < 0:
            raise DamagedColumns
        text, self.at = self.data[self.at:found], found + 1
        return text

    def part(self, size):
        if size > self.end - self.at:
            raise DamagedColumns
        self.at += size
        return _Cursor(self.data, self.at - size, self.at)


class _Column:
    __slots__ = ("left", "kind", "kinds", "streams", "back", "hash", "places")


def _read(hashes, streams, size):
    """The decoder of ``column_codec.hpp`` in Python, for a career opened without the module."""
    data = _Cursor(streams, 0, len(streams))
    known, rest = divmod(len(hashes), 32)
    if rest:
        raise DamagedColumns
    texts = [b'"%s"' % hashes[at:at + 32].hex().encode() for at in range(0, len(hashes), 32)]
    shapes, nameless = [], 0
    for _ in range(data.number()):
        names = [data.line() for _ in range(data.number())]
        nameless += not names
        if nameless > 1:
            raise DamagedColumns
        shapes.append((names, [None] * len(names)))
    columns, sizes = [], []
    for _ in range(data.number()):
        column, head = _Column(), data.number()
        if head < 2:
            raise DamagedColumns
        column.left, column.kind = head >> 1, data.byte() if head & 1 else None
        column.back = column.hash = 0
        column.places = [None] * PLACES
        columns.append(column)
        sizes.append([data.number() for _ in range(5)])
    for column in columns:
        column.kinds = data.part(column.left) if column.kind is None else None
    for column, parts in zip(columns, sizes, strict=True):
        column.streams = [data.part(part) for part in parts]
    if data.at != data.end:
        raise DamagedColumns
    unused = iter(columns)
    out, written, used = bytearray(), [], 0

    def fresh():
        column = next(unused, None)
        if column is None:
            raise DamagedColumns
        return column

    def read(column, depth):
        nonlocal used
        if not column.left or depth > DEPTH or len(out) > size:
            raise DamagedColumns
        column.left -= 1
        kind = column.kinds.byte() if column.kind is None else column.kind
        shape, count, back, hashed, text = column.streams
        start = len(out)
        if kind == 86:  # V
            out.extend(text.line())
            return
        if kind == 78:  # N
            if used == known:
                raise DamagedColumns
            out.extend(texts[used])
            used += 1
            return
        if kind == 72:  # H
            column.hash += hashed.difference()
            if not 0 < column.hash <= used:
                raise DamagedColumns
            out.extend(texts[used - column.hash])
            return
        if kind == 82:  # R
            column.back += back.difference()
            if not 0 < column.back <= len(written):
                raise DamagedColumns
            at, end = written[-column.back]
            out.extend(out[at:end])
            return
        if kind == 79:  # O
            number = shape.number()
            if number >= len(shapes):
                raise DamagedColumns
            names, own = shapes[number]
            out.append(123)
            for i, name in enumerate(names):
                if i:
                    out.append(44)
                out.extend(name)
                out.append(58)
                if own[i] is None:
                    own[i] = fresh()
                read(own[i], depth + 1)
            out.append(125)
        elif kind == 65:  # A
            out.append(91)
            for i in range(count.number()):
                if i:
                    out.append(44)
                place = min(i, PLACES - 1)
                if column.places[place] is None:
                    column.places[place] = fresh()
                read(column.places[place], depth + 1)
            out.append(93)
        else:
            raise DamagedColumns
        if len(out) - start >= REPEAT:
            written.append((start, len(out)))

    read(fresh(), 0)
    if len(out) != size or used != known or next(unused, None) is not None or any(
            column.left or any(stream.at != stream.end for stream in column.streams) for column in columns):
        raise DamagedColumns
    return bytes(out)
