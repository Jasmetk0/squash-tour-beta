"""Stream L5 blob verification and optionally return a fully verified document."""

from __future__ import annotations

import codecs
import hashlib
import lzma
import zlib
from collections.abc import Iterator
from itertools import chain
from typing import Literal

from beta_engine.experiment_gen2.l5store import MAX_BODY_BYTES, XZ_MAGIC
from beta_engine.experiment_gen2.portable.models import CancelCheck, check_cancelled, fail

_BLOCK = 256 * 1024


def _zlib_blocks(chunks: Iterator[bytes | memoryview]) -> Iterator[bytes]:
    reader = zlib.decompressobj()
    for compressed in chunks:
        while True:
            decoded = reader.decompress(compressed, _BLOCK)
            yield decoded
            if reader.eof:
                _check_end(chunks, reader.unused_data)
                return
            compressed = reader.unconsumed_tail
            if not compressed and len(decoded) < _BLOCK:
                break
    fail("hash_mismatch", "Packed blob is truncated")


def _xz_blocks(chunks: Iterator[bytes | memoryview]) -> Iterator[bytes]:
    reader = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    for compressed in chunks:
        while True:
            yield reader.decompress(compressed, _BLOCK)
            if reader.eof:
                _check_end(chunks, reader.unused_data)
                return
            if reader.needs_input:
                break
            compressed = b""
    fail("hash_mismatch", "Packed blob is truncated")


def _check_end(chunks: Iterator[bytes | memoryview], unused_data: bytes) -> None:
    # Exhaust the exact end of a member so the ZIP reader also verifies its packed digest.
    if unused_data or any(chunks):
        fail("hash_mismatch", "Packed blob has trailing bytes")


def verify_packed_blob(
    digest: str, body: bytes, *, cancel_check: CancelCheck | None = None
) -> Literal["zlib", "xz"]:
    return _verify_decoded(digest, _body_chunks(body), is_xz=body.startswith(XZ_MAGIC), cancel_check=cancel_check)


def decode_verified_packed_blob(digest: str, body: bytes, *, cancel_check: CancelCheck | None) -> bytearray:
    """Keep the buffer private until the complete stream, length, UTF-8 and digest have passed."""
    decoded = bytearray()
    _verify_decoded(
        digest, _body_chunks(body), decoded_into=decoded, is_xz=body.startswith(XZ_MAGIC), cancel_check=cancel_check,
    )
    return decoded


def _body_chunks(body: bytes) -> Iterator[memoryview]:
    view = memoryview(body)
    return (view[start : start + _BLOCK] for start in range(0, len(body), _BLOCK))


def verify_packed_blob_stream(
    digest: str, chunks: Iterator[bytes], *, cancel_check: CancelCheck | None = None,
) -> Literal["zlib", "xz"]:
    prefix = next(chunks, b"")
    while len(prefix) < len(XZ_MAGIC):
        following = next(chunks, None)
        if following is None:
            break
        prefix += following
    blocks = chain((prefix,), chunks)
    return _verify_decoded(digest, blocks, is_xz=prefix.startswith(XZ_MAGIC), cancel_check=cancel_check)


def _verify_decoded(
    digest: str,
    chunks: Iterator[bytes | memoryview],
    *,
    decoded_into: bytearray | None = None,
    is_xz: bool,
    cancel_check: CancelCheck | None,
) -> Literal["zlib", "xz"]:
    blocks = _xz_blocks(chunks) if is_xz else _zlib_blocks(chunks)
    utf8 = codecs.getincrementaldecoder("utf-8")()
    hasher = hashlib.sha256()
    size = 0
    try:
        for decoded in blocks:
            check_cancelled(cancel_check)
            size += len(decoded)
            if size > MAX_BODY_BYTES:
                fail("archive_too_large", f"Decoded blob {digest[:12]} exceeds the L5 body limit")
            if decoded_into is not None:
                decoded_into.extend(decoded)
            hasher.update(decoded)
            utf8.decode(decoded)
        utf8.decode(b"", final=True)
    except (zlib.error, lzma.LZMAError, UnicodeDecodeError) as exc:
        fail("hash_mismatch", f"Packed blob {digest[:12]} failed integrity verification: {exc}")
    if hasher.hexdigest() != digest:
        fail("hash_mismatch", f"Blob {digest[:12]} failed integrity verification: SHA-256 digest mismatch")
    return "xz" if is_xz else "zlib"
