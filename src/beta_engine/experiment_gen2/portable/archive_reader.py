"""Bounded reading and inventory validation for Portable v1 ZIPs."""

from __future__ import annotations

import hashlib
import io
import lzma
import os
import stat
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from pydantic import ValidationError

from beta_engine.experiment_gen2.portable.fs_utils import loads_strict
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_SNAPSHOT_FORMAT,
    DEFAULT_MAX_ARCHIVE_BYTES,
    FORMAT_TO_SCOPE,
    MAX_METADATA_MEMBER_BYTES,
    MAX_SINGLE_BLOB_BYTES,
    MAX_ZIP_DIRECTORY_BYTES,
    STREAM_CHUNK_BYTES,
    SUPPORTED_FORMATS,
    CancelCheck,
    ManifestEntry,
    PortableArchiveError,
    PortableArchiveManifest,
    check_cancelled,
    fail,
)

_METADATA_MEMBERS = frozenset({"meta.json", "branches.json", "revisions.jsonl"})
_TUPLE_FIELDS = ("branches", "omitted_branch_ids", "omitted_areas", "entries", "blobs")


class _ZipDirectoryReader:
    """Bound ZIP directory reads before ZipFile builds its in-memory index."""

    def __init__(self, source: BinaryIO, size: int):
        self._source = source
        self._size = size
        self._reading_directory = True
        self.seek = source.seek
        self.tell = source.tell
        self.seekable = source.seekable

    def read(self, size: int = -1) -> bytes:
        requested = self._size - self.tell() if size < 0 else size
        if self._reading_directory and requested > MAX_ZIP_DIRECTORY_BYTES:
            fail("archive_too_large", "ZIP directory exceeds its size budget")
        return self._source.read(size)

    def open(self) -> zipfile.ZipFile:
        result = zipfile.ZipFile(self)
        self._reading_directory = False
        return result


def _member_limit(path: str) -> int:
    return MAX_SINGLE_BLOB_BYTES if path.startswith("blobs/") else MAX_METADATA_MEMBER_BYTES


@dataclass(frozen=True, slots=True)
class OpenArchive:
    zip_file: zipfile.ZipFile
    manifest: PortableArchiveManifest
    members: dict[str, zipfile.ZipInfo]
    entries: dict[str, ManifestEntry]
    size: int
    digest: str

    def read_member(self, path: str) -> bytes:
        entry = self.entries[path]
        return _read_bounded_member(self.zip_file, self.members[path], _member_limit(path), expected=entry)

    def revision_lines(self) -> Iterator[bytes]:
        path = "revisions.jsonl"
        for raw in _verified_member_chunks(
            self.zip_file, self.members[path], MAX_METADATA_MEMBER_BYTES, expected=self.entries[path], lines=True,
        ):
            yield from raw.splitlines() if b"\r" in raw else (raw,)


def _read_bounded_member(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    limit: int,
    *,
    expected: ManifestEntry | None = None,
) -> bytes:
    output = io.BytesIO()
    output.writelines(_verified_member_chunks(zf, info, limit, expected=expected))
    return output.getvalue()


def _verified_member_chunks(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    limit: int,
    *,
    expected: ManifestEntry | None,
    lines: bool = False,
) -> Iterator[bytes]:
    if info.file_size > limit:
        fail("archive_too_large", f"Archive member {info.filename!r} exceeds size limit")
    size = 0
    hasher = hashlib.sha256() if expected is not None else None
    try:
        with zf.open(info) as member:
            chunks = member if lines else iter(lambda: member.read(STREAM_CHUNK_BYTES), b"")
            for chunk in chunks:
                size += len(chunk)
                if size > limit:
                    fail("archive_too_large", f"Archive member {info.filename!r} exceeded its size limit")
                if hasher is not None:
                    hasher.update(chunk)
                yield chunk
    except PortableArchiveError:
        raise
    except (zipfile.BadZipFile, zlib.error, lzma.LZMAError, EOFError, NotImplementedError,
            OSError, RuntimeError, ValueError) as exc:
        raise PortableArchiveError("corrupt_archive", f"Failed reading archive member {info.filename!r}") from exc
    if expected is not None and (size != expected.size or hasher.hexdigest() != expected.sha256):
        fail("hash_mismatch", f"Archive member {info.filename!r} failed size or digest verification")


def _read_zip_inventory(zf: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    members: dict[str, zipfile.ZipInfo] = {}
    for info in zf.infolist():
        name = info.filename
        if not name or name.startswith("/") or "\\" in name or ".." in name.split("/") or name.endswith("/"):
            fail("unsafe_archive_path", f"Archive contains unsafe member path: {name!r}")
        if stat.S_ISLNK(info.external_attr >> 16):
            fail("unsafe_archive_path", f"Archive member {name!r} is a symbolic link")
        if name in members:
            fail("corrupt_archive", f"Duplicate archive member: {name!r}")
        members[name] = info
    if "manifest.json" not in members:
        fail("invalid_manifest", "Archive is missing manifest.json")
    return members


def _read_manifest(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> PortableArchiveManifest:
    data = loads_strict(_read_bounded_member(zf, info, MAX_METADATA_MEMBER_BYTES))
    if not isinstance(data, dict):
        fail("invalid_manifest", "Archive manifest must be a JSON object")
    fmt = data.get("format")
    if not isinstance(fmt, str) or fmt not in SUPPORTED_FORMATS:
        min_engine = data.get("minimum_engine") or "unknown"
        fail(
            "unsupported_archive_version",
            f"Unsupported archive format {fmt!r} (minimum required engine: {min_engine!r}); "
            "partial loading or silent downgrade is refused",
        )
    for field in _TUPLE_FIELDS:
        if isinstance(data.get(field), list):
            data[field] = tuple(data[field])
    try:
        return PortableArchiveManifest.model_validate(data)
    except ValidationError as exc:
        raise PortableArchiveError("invalid_manifest", f"Archive manifest failed validation: {exc}") from exc


def _verify_scope(manifest: PortableArchiveManifest) -> None:
    if FORMAT_TO_SCOPE[manifest.format] != manifest.scope:
        fail("invalid_manifest", f"Archive format {manifest.format!r} does not match scope {manifest.scope!r}")
    if manifest.format == COMPACT_SNAPSHOT_FORMAT:
        if len(manifest.branches) != 1 or manifest.revision_count != 1 or manifest.compact_source is None:
            fail("invalid_manifest", "Compact snapshot manifest must contain exactly one branch and one revision")
    elif manifest.compact_source is not None:
        fail("invalid_manifest", "Non-compact archive manifest must not carry compact_source")

    branch_ids = {entry.branch_id for entry in manifest.branches}
    if len(branch_ids) != len(manifest.branches):
        fail("invalid_manifest", "Archive manifest declares duplicate branch ids")
    if not {manifest.primary_branch_id, manifest.viewer_branch_id} <= branch_ids:
        fail("invalid_manifest", "Archive omits its primary branch or Viewer Branch")
    omitted = set(manifest.omitted_branch_ids)
    if len(omitted) != len(manifest.omitted_branch_ids) or omitted & branch_ids:
        fail("invalid_manifest", "Archive omitted branch list conflicts with its included branches")


def _verify_inventory(
    manifest: PortableArchiveManifest,
    members: dict[str, zipfile.ZipInfo],
) -> dict[str, ManifestEntry]:
    entries = {entry.path: entry for entry in manifest.entries}
    if len(entries) != len(manifest.entries):
        fail("invalid_manifest", "Archive manifest declares duplicate entry paths")
    expected_members = entries.keys() | {"manifest.json"}
    if missing := sorted(expected_members - members.keys()):
        fail("missing_dependency", f"Archive is missing declared members: {', '.join(missing[:5])}")
    if extra := sorted(members.keys() - expected_members):
        fail("corrupt_archive", f"Archive contains undeclared extra members: {', '.join(extra[:5])}")

    if manifest.blob_count != len(manifest.blobs):
        fail("invalid_manifest", "Archive blob_count differs from the blob index")
    blob_paths = {f"blobs/{blob.digest}" for blob in manifest.blobs}
    if len(blob_paths) != manifest.blob_count or entries.keys() != blob_paths | _METADATA_MEMBERS:
        fail("invalid_manifest", "Archive member inventory disagrees with manifest blob index")
    for entry in entries.values():
        if entry.size != members[entry.path].file_size:
            fail("hash_mismatch", f"Archive member {entry.path!r} failed size verification")
        if entry.size > _member_limit(entry.path):
            fail("archive_too_large", f"Archive member {entry.path!r} exceeds size limit")
    return entries


def _digest_stream(source: BinaryIO, expected_size: int, cancel_check: CancelCheck | None) -> str:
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


@contextmanager
def open_archive(
    archive_source: Path | bytes,
    *,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    include_digest: bool = True,
    cancel_check: CancelCheck | None = None,
) -> Iterator[OpenArchive]:
    with archive_source.open("rb") if isinstance(archive_source, Path) else io.BytesIO(archive_source) as source:
        initial = os.fstat(source.fileno()) if isinstance(archive_source, Path) else None
        size = initial.st_size if initial is not None else len(archive_source)
        if size > max_archive_bytes:
            fail("archive_too_large", "Archive exceeds supported size budget")
        digest = _digest_stream(source, size, cancel_check) if include_digest else ""
        try:
            zf = _ZipDirectoryReader(source, size).open()
        except PortableArchiveError:
            raise
        except (zipfile.BadZipFile, OSError, ValueError) as exc:
            raise PortableArchiveError("corrupt_archive", "File is not a valid portable archive ZIP") from exc
        with zf:
            members = _read_zip_inventory(zf)
            manifest = _read_manifest(zf, members["manifest.json"])
            _verify_scope(manifest)
            entries = _verify_inventory(manifest, members)
            yield OpenArchive(zf, manifest, members, entries, size, digest)

        if initial is not None:
            final = os.fstat(source.fileno())
            if (initial.st_size, initial.st_mtime_ns) != (final.st_size, final.st_mtime_ns):
                fail("corrupt_archive", "Archive changed while being read")


def peek_archive_run_id(archive_source: Path | bytes, *, max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES) -> str:
    """Read manifest routing metadata. Confirmation still verifies the entire archive."""
    with open_archive(archive_source, max_archive_bytes=max_archive_bytes, include_digest=False) as archive:
        return archive.manifest.run_id
