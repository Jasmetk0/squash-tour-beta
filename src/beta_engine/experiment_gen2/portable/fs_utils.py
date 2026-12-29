"""Strict JSON, canonical hashing, fsync, and disk-space helpers for portable archives."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from beta_engine.experiment_gen2.portable.models import (
    MIN_FREE_DISK_FLOOR,
    STREAM_CHUNK_BYTES,
    PortableArchiveError,
    fail,
)


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            fail("invalid_json", f"Duplicate JSON key: {key}")
        out[key] = value
    return out


def loads_strict(raw: bytes | str) -> Any:
    try:
        return json.loads(
            raw,
            object_pairs_hook=_no_dup_pairs,
            parse_constant=lambda val: fail("invalid_json", f"Nonfinite JSON constant: {val}"),
        )
    except PortableArchiveError:
        raise
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise PortableArchiveError("invalid_json", "Archive contains invalid or truncated JSON") from exc


def dumps_canonical(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    ).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[int, str]:
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as handle:
        while chunk := handle.read(STREAM_CHUNK_BYTES):
            total += len(chunk)
            hasher.update(chunk)
    return total, hasher.hexdigest()


def sync_path(path: Path, *, directory: bool = False) -> None:
    if directory and os.name != "posix":
        return
    flags = (os.O_RDONLY if directory else os.O_RDWR) | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    if directory:
        flags |= getattr(os, "O_DIRECTORY", 0)
    fd = os.open(path, flags)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _sqlite_sidecars(path: Path) -> tuple[Path, ...]:
    candidates = (path.with_name(path.name + suffix) for suffix in ("-journal", "-wal", "-shm"))
    return tuple(sidecar for sidecar in candidates if sidecar.exists() or sidecar.is_symlink())


def require_closed_sqlite(path: Path) -> None:
    if _sqlite_sidecars(path):
        fail("storage_unavailable", "Career still has SQLite sidecars; close its database before publication")


def checkpoint_before_replacement(path: Path) -> None:
    """Let SQLite safely clear existing sidecars before reviewing a replacement target."""
    if not _sqlite_sidecars(path):
        return
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=0)) as db:
            mode = db.execute("PRAGMA journal_mode=DELETE").fetchone()
    except sqlite3.Error as exc:
        raise PortableArchiveError("storage_unavailable", "Cannot close the target SQLite journal safely") from exc
    if mode != ("delete",):
        fail("storage_unavailable", "Cannot close the target SQLite journal safely")
    require_closed_sqlite(path)


def _existing_parent(path: Path) -> Path:
    for candidate in (path, path.parent, *path.parents):
        if candidate.exists():
            return candidate
    return Path.cwd()


def require_disk_headroom(target_dir: Path, required_bytes: int) -> None:
    anchor = _existing_parent(target_dir)
    try:
        free = shutil.disk_usage(anchor).free
    except OSError as exc:
        raise PortableArchiveError("storage_unavailable", f"Cannot inspect free disk space: {exc}") from exc
    needed = max(MIN_FREE_DISK_FLOOR, required_bytes)
    if free < needed:
        fail("storage_full", f"Insufficient free disk space ({free} bytes free, {needed} bytes required)")


def is_disk_full_error(exc: BaseException) -> bool:
    if isinstance(exc, OSError):
        return exc.errno in {getattr(os, "ENOSPC", 28), getattr(os, "EFBIG", 27), getattr(os, "EDQUOT", 122)}
    if isinstance(exc, sqlite3.Error):
        code = getattr(exc, "sqlite_errorcode", None)
        primary = (code & 0xFF) if isinstance(code, int) else None
        text = str(exc).lower()
        return primary in {10, 13} or any(
            token in text for token in ("disk is full", "disk i/o error", "file too large", "full")
        )
    return False


def storage_io_error_code(exc: BaseException) -> str | None:
    """Classify retryable file and SQLite failures without masking integrity errors."""
    if is_disk_full_error(exc):
        return "storage_full"
    if isinstance(exc, OSError):
        return "storage_unavailable"
    if isinstance(exc, sqlite3.Error):
        code = getattr(exc, "sqlite_errorcode", None)
        if isinstance(code, int) and (code & 0xFF) in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}:
            return "storage_unavailable"
    return None
