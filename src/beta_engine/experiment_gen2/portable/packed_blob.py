"""Verify stored L5 blob contents without retaining their decoded text."""

from __future__ import annotations

import codecs
import hashlib
import lzma
import zlib
from collections.abc import Iterator
from itertools import chain
from typing import Literal

from beta_engine.experiment_gen2.l5_blocks import BLOCK_BYTES as _BLOCK
from beta_engine.experiment_gen2.l5_blocks import PackedStreamError, decoded_blocks
from beta_engine.experiment_gen2.l5store import MAX_BODY_BYTES, XZ_MAGIC
from beta_engine.experiment_gen2.portable.models import (
    CancelCheck,
    check_cancelled,
    fail,
)


def verify_packed_blob(
    digest: str, body: bytes, *, cancel_check: CancelCheck | None = None
) -> Literal["zlib", "xz"]:
    view = memoryview(body)
    chunks = (view[start : start + _BLOCK] for start in range(0, len(body), _BLOCK))
    return _verify_decoded(digest, chunks, is_xz=body.startswith(XZ_MAGIC), cancel_check=cancel_check)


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
    is_xz: bool,
    cancel_check: CancelCheck | None,
) -> Literal["zlib", "xz"]:
    blocks = decoded_blocks(chunks, is_xz=is_xz)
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
    except PackedStreamError as exc:
        fail("hash_mismatch", str(exc))
    except (zlib.error, lzma.LZMAError, UnicodeDecodeError) as exc:
        fail("hash_mismatch", f"Packed blob {digest[:12]} failed integrity verification: {exc}")
    if hasher.hexdigest() != digest:
        fail("hash_mismatch", f"Blob {digest[:12]} failed integrity verification: SHA-256 digest mismatch")
    return "xz" if is_xz else "zlib"
