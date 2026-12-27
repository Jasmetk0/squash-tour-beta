"""Archive input ownership and size checks for local callers and managed uploads."""

from __future__ import annotations

import hashlib
import io
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import BinaryIO

from beta_engine.experiment_gen2.portable.models import STREAM_CHUNK_BYTES, CancelCheck, check_cancelled, fail

ArchiveSource = Path | bytes | BinaryIO


def _open_local_archive(path: Path) -> BinaryIO:
    """An explicit local input may be anywhere the operator can read a regular file."""
    selected = path.stat()
    if not stat.S_ISREG(selected.st_mode):
        fail("invalid_archive_source", "The selected archive must be a regular file")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode):
            fail("invalid_archive_source", "The selected archive must be a regular file")
        # A regular file can be replaced while the operator's selection is being opened.
        if not os.path.samestat(selected, opened):
            fail("invalid_archive_source", "The selected archive changed before it could be opened")
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def open_archive_input(archive: ArchiveSource) -> Iterator[BinaryIO]:
    """Own explicit local paths and bytes. Borrow a caller-owned upload handle."""
    if isinstance(archive, Path):
        opened = _open_local_archive(archive)
    elif isinstance(archive, bytes):
        opened = io.BytesIO(archive)
    else:
        opened = nullcontext(archive)
    with opened as source:
        yield source


def _stream_state(source: BinaryIO) -> tuple[int, int | None, int | None]:
    try:
        fd = source.fileno()
    except io.UnsupportedOperation:
        return source.seek(0, os.SEEK_END), None, None
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode):
        fail("invalid_archive_source", "The selected archive must be a regular file")
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns


@contextmanager
def checked_archive_stream(source: BinaryIO, max_bytes: int) -> Iterator[int]:
    initial = _stream_state(source)
    if initial[0] > max_bytes:
        fail("archive_too_large", "Archive exceeds supported size budget")
    source.seek(0)
    yield initial[0]
    if _stream_state(source) != initial:
        fail("corrupt_archive", "Archive changed while being read")


def digest_archive_stream(source: BinaryIO, expected_size: int, cancel_check: CancelCheck | None) -> str:
    hasher = hashlib.sha256()
    total = 0
    while chunk := source.read(STREAM_CHUNK_BYTES):
        total += len(chunk)
        if total > expected_size:
            fail("corrupt_archive", "Archive changed while being read")
        check_cancelled(cancel_check)
        hasher.update(chunk)
    if total != expected_size:
        fail("corrupt_archive", "Archive changed while being read")
    return hasher.hexdigest()


def archive_input_digest(archive: ArchiveSource, max_bytes: int) -> str:
    with open_archive_input(archive) as source, checked_archive_stream(source, max_bytes) as size:
        return digest_archive_stream(source, size, None)
