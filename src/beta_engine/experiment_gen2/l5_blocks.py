"""Common bounded zlib and XZ readers for L5 and its Portable envelopes."""

from __future__ import annotations

import lzma
import zlib
from collections.abc import Iterator

BLOCK_BYTES = 256 * 1024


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
