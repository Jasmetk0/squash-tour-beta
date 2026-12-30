"""Lossless L5 shadow frames. Feed split() only authenticated source bytes.

Adapted from experiments/storage_lab_2476/probe.py at 4297c6753. A decoder
locates records, but every frame is a slice of the original byte string. The
caller owns the independent manifest binding, including the packed checksum.
"""
import bz2
from hashlib import sha256
import json
import lzma
import zlib

MAX_FRAME = 8 << 20
MAX_WHOLE = 128 << 20
_PACK_OVERHEAD = 2 << 20
MAX_PACKED = MAX_WHOLE + _PACK_OVERHEAD
_PREFIX = b'{"accepted":['
Entry = tuple[str, int, int, str]
Frame = tuple[bytes, list[Entry]]


def _unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("ambiguous JSON member")
    return row


def _directory(raw: bytes) -> list[Entry]:
    """Absolute byte spans for the compact GlobalSlot shape, or opaque fallback."""
    if not raw.startswith(_PREFIX) or len(raw) > MAX_WHOLE:
        return []
    entries = []
    pos = offset = len(_PREFIX)
    decoder = json.JSONDecoder(object_pairs_hook=_unique)
    try:
        text = raw.decode("utf-8")
        while text[pos] != "]":
            row, end = decoder.raw_decode(text, pos)
            if not isinstance(row, dict):
                return []
            mid = row.get("match_id")
            if not isinstance(mid, str) or not mid or len(mid.encode()) > 4096:
                return []
            if len(entries) >= 4096:
                return []
            length = len(text[pos:end].encode())
            digest = sha256(memoryview(raw)[offset:offset + length]).hexdigest()
            entries.append((mid, offset, length, digest))
            del row
            pos, offset = end, offset + length
            if text[pos] == "]":
                break
            if text[pos:pos + 2] != ",{":
                return []
            pos += 1
            offset += 1
        # Reject malformed tails or a second accepted field. This synthetic
        # empty array is used only to parse the envelope, never for output.
        decoder.decode(text[:len(_PREFIX)] + text[pos:])
    except (ValueError, RecursionError, IndexError):
        return []
    if len({entry[0] for entry in entries}) != len(entries):
        raise ValueError("duplicate match ID in accepted slot")
    return entries


def _chunks(raw: bytes, start: int = 0) -> list[Frame]:
    return [(raw[i:i + MAX_FRAME], []) for i in range(start, len(raw), MAX_FRAME)]


def split(raw: bytes, width: int) -> list[Frame]:
    """Width zero is the whole-blob control. Opaque frames support byte ranges.

    No partial directory is emitted. If one record cannot fit, use opaque chunks
    for the entire object and require the complete reference reader for details.
    """
    if type(raw) is not bytes or type(width) is not int or width not in (0, 1, 2, 4, 8):
        raise ValueError("invalid input or group width")
    entries = _directory(raw)
    if not raw or (width == 0 and len(raw) <= MAX_WHOLE):
        return [(raw, entries)]
    if not entries:
        return _chunks(raw)
    frames = []
    start = end = 0
    group = []
    for mid, offset, length, digest in entries:
        stop = offset + length
        if group and (len(group) == width or stop - start > MAX_FRAME):
            frames.append((raw[start:end], group))
            group, start = [], end
        if stop - start > MAX_FRAME:
            return _chunks(raw)
        group.append((mid, offset - start, length, digest))
        end = stop
    frames.append((raw[start:end], group))
    frames.extend(_chunks(raw, end))
    return frames


def pack(raw: bytes, codec: str) -> bytes:
    """Compare the L5 zlib and compact_cold settings with stdlib bzip2."""
    if type(raw) is not bytes or len(raw) > MAX_WHOLE:
        raise ValueError("invalid frame source")
    if codec == "zlib":
        return zlib.compress(raw, 6)
    if codec == "xz":
        return lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE, preset=6)
    if codec == "bz2":
        return bz2.compress(raw, compresslevel=9)
    raise ValueError("unsupported codec")


def _decoder(codec: str):
    if codec == "zlib":
        return zlib.decompressobj()
    if codec == "xz":
        # XZ headers can request a large dictionary even for tiny outputs.
        return lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=16 << 20)
    if codec == "bz2":
        return bz2.BZ2Decompressor()
    raise ValueError("unsupported codec")


def unpack(body: bytes, codec: str, size: int, digest: str, *, limit: int = MAX_FRAME) -> bytes:
    """Decode one stream only. Select the ceiling locally, never from a manifest."""
    if type(limit) is not int or limit not in (MAX_FRAME, MAX_WHOLE):
        raise ValueError("invalid decoder ceiling")
    if type(size) is not int or not 0 <= size <= limit:
        raise ValueError("invalid declared frame size")
    if type(body) is not bytes or not 0 < len(body) <= limit + _PACK_OVERHEAD:
        raise ValueError("invalid packed frame size")
    decoder = _decoder(codec)
    try:
        # One extra byte detects expansion. Never use an unlimited flush().
        raw = decoder.decompress(body, size + 1)
    except (zlib.error, lzma.LZMAError, OSError) as exc:
        raise ValueError("invalid compressed frame") from exc
    if not decoder.eof or decoder.unused_data or getattr(decoder, "unconsumed_tail", b""):
        raise ValueError("truncated, overlong or concatenated frame")
    if len(raw) != size or sha256(raw).hexdigest() != digest:
        raise ValueError("frame length or digest mismatch")
    return raw
