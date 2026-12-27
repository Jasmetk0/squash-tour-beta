"""Verify stored L5 blob contents without retaining their decoded text."""

from __future__ import annotations

import codecs
import hashlib
import lzma
import zlib
from collections.abc import Iterator
from typing import Literal

from beta_engine.experiment_gen2.l5store import MAX_BODY_BYTES, XZ_MAGIC
from beta_engine.experiment_gen2.portable.models import CancelCheck, check_cancelled, fail

_BLOCK = 256 * 1024


def _zlib_blocks(body: bytes) -> Iterator[bytes]:
    reader = zlib.decompressobj()
    view = memoryview(body)
    for start in range(0, len(body), _BLOCK):
        end = start + _BLOCK
        compressed = view[start:end]
        while True:
            decoded = reader.decompress(compressed, _BLOCK)
            yield decoded
            if reader.eof:
                _check_end(end, len(body), reader.unused_data)
                return
            compressed = reader.unconsumed_tail
            if not compressed and len(decoded) < _BLOCK:
                break
    fail("hash_mismatch", "Packed blob is truncated")


def _xz_blocks(body: bytes) -> Iterator[bytes]:
    reader = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    view = memoryview(body)
    for start in range(0, len(body), _BLOCK):
        end = start + _BLOCK
        compressed = view[start:end]
        while True:
            yield reader.decompress(compressed, _BLOCK)
            if reader.eof:
                _check_end(end, len(body), reader.unused_data)
                return
            if reader.needs_input:
                break
            compressed = b""
    fail("hash_mismatch", "Packed blob is truncated")


def _check_end(end: int, size: int, unused_data: bytes) -> None:
    if unused_data or end < size:
        fail("hash_mismatch", "Packed blob has trailing bytes")


def verify_packed_blob(
    digest: str, body: bytes, *, cancel_check: CancelCheck | None = None
) -> Literal["zlib", "xz"]:
    is_xz = body.startswith(XZ_MAGIC)
    blocks = _xz_blocks(body) if is_xz else _zlib_blocks(body)
    utf8 = codecs.getincrementaldecoder("utf-8")()
    hasher = hashlib.sha256()
    size = 0
    try:
        for decoded in blocks:
            check_cancelled(cancel_check)
            size += len(decoded)
            if size > MAX_BODY_BYTES:
                fail("archive_too_large", f"Decoded blob {digest[:12]} exceeds the L5 body limit")
            hasher.update(decoded)
            utf8.decode(decoded)
        utf8.decode(b"", final=True)
    except (zlib.error, lzma.LZMAError, UnicodeDecodeError) as exc:
        fail("hash_mismatch", f"Packed blob {digest[:12]} failed integrity verification: {exc}")
    if hasher.hexdigest() != digest:
        fail("hash_mismatch", f"Blob {digest[:12]} failed integrity verification: SHA-256 digest mismatch")
    return "xz" if is_xz else "zlib"
