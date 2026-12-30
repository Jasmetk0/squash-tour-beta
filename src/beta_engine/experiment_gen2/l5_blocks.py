"""Common bounded zlib and XZ readers for L5 and its Portable envelopes."""

from __future__ import annotations

import lzma
import zlib
from collections.abc import Iterator

BLOCK_BYTES = 256 * 1024
CHECKPOINT_INPUT_BYTES = 128 * 1024


class PackedStreamError(ValueError):
    """The input did not contain exactly one complete member."""


def decoded_blocks(
    chunks: Iterator[bytes | memoryview], *, is_xz: bool
) -> Iterator[bytes]:
    """Bound each output block. Callers must bound the total and authenticate it."""
    return _xz_blocks(chunks) if is_xz else _zlib_blocks(chunks)


def _zlib_blocks(chunks: Iterator[bytes | memoryview]) -> Iterator[bytes]:
    reader = zlib.decompressobj()
    for compressed in chunks:
        while True:
            decoded = reader.decompress(compressed, BLOCK_BYTES)
            yield decoded
            if reader.eof:
                _check_end(chunks, reader.unused_data)
                return
            compressed = reader.unconsumed_tail
            if not compressed and len(decoded) < BLOCK_BYTES:
                break
    raise PackedStreamError("Packed blob is truncated")


def _xz_blocks(chunks: Iterator[bytes | memoryview]) -> Iterator[bytes]:
    reader = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    for compressed in chunks:
        while True:
            yield reader.decompress(compressed, BLOCK_BYTES)
            if reader.eof:
                _check_end(chunks, reader.unused_data)
                return
            if reader.needs_input:
                break
            compressed = b""
    raise PackedStreamError("Packed blob is truncated")


def _check_end(chunks: Iterator[bytes | memoryview], unused_data: bytes) -> None:
    # Exhaust the exact end of a member so the ZIP reader also verifies its packed digest.
    if unused_data or any(chunks):
        raise PackedStreamError("Packed blob has trailing bytes")


def limit_before_error(prefix: memoryview, *, is_xz: bool, limit: int) -> bool:
    """Classify a codec error in the last permitted output block, never accept data.

    A decoder can produce an extra byte and encounter a damaged checksum in
    the same call. It raises without returning the bytes. Replay only the
    compressed prefix supplied through the failed call, with the full
    reader's exact output budget. Never request unlimited output from zlib.
    """
    step = CHECKPOINT_INPUT_BYTES
    # All earlier input slices already returned within budget. Only the
    # last one can hide an overrun. In particular never accumulate further
    # input on an XZ decoder stalled at its output limit.
    last = (len(prefix) - 1) // step * step
    try:
        if is_xz:
            reader = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            for start in range(0, len(prefix), step):
                part = prefix[start : start + step]
                while True:
                    # XZ can validate the remaining envelope with zero output.
                    budget = min(limit, BLOCK_BYTES) if start == last else BLOCK_BYTES
                    limit -= len(reader.decompress(part, budget))
                    if limit < 0:
                        return True
                    if reader.eof:
                        return False
                    if (not limit and start == last) or reader.needs_input:
                        break
                    part = b""
        else:
            inflater = zlib.decompressobj()
            offset = 0
            while offset < len(prefix):
                # At the limit zlib treats max_length=0 as unbounded.
                # Resolve any split trailer one input byte at a time.
                final = offset >= last
                end = offset + (1 if final and not limit else step)
                chunk = prefix[offset:end]
                offset = end
                while chunk:
                    budget = min(limit, BLOCK_BYTES) if final else BLOCK_BYTES
                    limit -= len(inflater.decompress(chunk, budget or 1))
                    if limit < 0:
                        return True
                    if inflater.eof:
                        return False
                    chunk = inflater.unconsumed_tail
                    if final and not limit and chunk:
                        return True
    except (zlib.error, lzma.LZMAError):
        return False
    return limit == 0
