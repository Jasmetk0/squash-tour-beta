"""Bounded reading and inventory validation for Portable v1 ZIPs."""

from __future__ import annotations

import hashlib
import io
import lzma
import stat
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from typing import BinaryIO

from pydantic import ValidationError

from beta_engine.experiment_gen2.portable.archive_input import (
    ArchiveSource,
    checked_archive_stream,
    digest_archive_stream,
    open_archive_input,
)
from beta_engine.experiment_gen2.portable.fs_utils import loads_strict
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_SNAPSHOT_FORMAT,
    CUSTOM_ARCHIVE_FORMAT,
    DEFAULT_MAX_ARCHIVE_BYTES,
    FORMAT_TO_SCOPE,
    FULL_ARCHIVE_FORMAT,
    MAX_METADATA_MEMBER_BYTES,
    MAX_SINGLE_BLOB_BYTES,
    MAX_ZIP_DIRECTORY_BYTES,
    STREAM_CHUNK_BYTES,
    SUPPORTED_FORMATS,
    CancelCheck,
    ManifestEntry,
    PortableArchiveError,
    PortableArchiveManifest,
    fail,
)

_MANIFEST_MEMBER = "manifest.json"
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
        return _read_bounded_member(self.zip_file, self.members[path], expected=self.entries[path])

    def member_chunks(self, path: str) -> Iterator[bytes]:
        return _verified_member_chunks(self.zip_file, self.members[path], self.entries[path])

    def revision_lines(self) -> Iterator[bytes]:
        path = "revisions.jsonl"
        for raw in _verified_member_chunks(
            self.zip_file, self.members[path], self.entries[path], lines=True,
        ):
            yield from raw.splitlines() if b"\r" in raw else (raw,)


def _read_bounded_member(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    *,
    expected: ManifestEntry | None = None,
) -> bytes:
    output = io.BytesIO()
    output.writelines(_verified_member_chunks(zf, info, expected))
    return output.getvalue()


@contextmanager
def _open_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo):
    try:
        with zf.open(info) as member:
            yield member
    except PortableArchiveError:
        raise
    except (zipfile.BadZipFile, zlib.error, lzma.LZMAError, EOFError,
            OSError, RuntimeError, ValueError) as exc:
        raise PortableArchiveError("corrupt_archive", f"Failed reading archive member {info.filename!r}") from exc


def _bounded_chunks(zf: zipfile.ZipFile, info: zipfile.ZipInfo, *, lines: bool) -> Iterator[bytes]:
    limit = _member_limit(info.filename)
    if info.file_size > limit:
        fail("archive_too_large", f"Archive member {info.filename!r} exceeds size limit")
    size = 0
    with _open_member(zf, info) as member:
        chunks = member if lines else iter(lambda: member.read(STREAM_CHUNK_BYTES), b"")
        for chunk in chunks:
            size += len(chunk)
            if size > limit:
                fail("archive_too_large", f"Archive member {info.filename!r} exceeded its size limit")
            yield chunk


def _authenticate_chunks(chunks: Iterator[bytes], expected: ManifestEntry, name: str) -> Iterator[bytes]:
    size = 0
    hasher = hashlib.sha256()
    for chunk in chunks:
        size += len(chunk)
        hasher.update(chunk)
        yield chunk
    if (size, hasher.hexdigest()) != (expected.size, expected.sha256):
        fail("hash_mismatch", f"Archive member {name!r} failed size or digest verification")


def _verified_member_chunks(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    expected: ManifestEntry | None,
    *,
    lines: bool = False,
) -> Iterator[bytes]:
    with closing(_bounded_chunks(zf, info, lines=lines)) as chunks:
        if expected is None:
            yield from chunks
        else:
            yield from _authenticate_chunks(chunks, expected, info.filename)


def _read_zip_inventory(zf: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    members: dict[str, zipfile.ZipInfo] = {}
    for info in zf.infolist():
        name = info.filename
        _require_safe_member(info)
        if name in members:
            fail("corrupt_archive", f"Duplicate archive member: {name!r}")
        members[name] = info
    if _MANIFEST_MEMBER not in members:
        fail("invalid_manifest", "Archive is missing manifest.json")
    return members


def _require_safe_member(info: zipfile.ZipInfo) -> None:
    original = info.orig_filename
    if original != info.filename or {"", ".", ".."}.intersection(original.split("/")):
        fail("unsafe_archive_path", "Archive member has an unsafe path")
    if any(char in original for char in ("\\", ":", "\x00")):
        fail("unsafe_archive_path", "Archive member has an unsafe path")
    file_type = stat.S_IFMT(info.external_attr >> 16)
    if file_type not in (0, stat.S_IFREG):
        fail("unsafe_archive_path", "Archive member must describe a regular file")


def _require_supported_format(data: dict) -> None:
    fmt = data.get("format")
    if not isinstance(fmt, str) or fmt not in SUPPORTED_FORMATS:
        min_engine = data.get("minimum_engine") or "unknown"
        fail(
            "unsupported_archive_version",
            f"Unsupported archive format {fmt!r} (minimum required engine: {min_engine!r}); "
            "partial loading or silent downgrade is refused",
        )


def _read_manifest(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> PortableArchiveManifest:
    data = loads_strict(_read_bounded_member(zf, info))
    if not isinstance(data, dict):
        fail("invalid_manifest", "Archive manifest must be a JSON object")
    _require_supported_format(data)
    for field in _TUPLE_FIELDS:
        if isinstance(data.get(field), list):
            data[field] = tuple(data[field])
    try:
        return PortableArchiveManifest.model_validate(data)
    except ValidationError as exc:
        raise PortableArchiveError("invalid_manifest", f"Archive manifest failed validation: {exc}") from exc


def _verify_compact_scope(manifest: PortableArchiveManifest) -> None:
    source = manifest.compact_source
    if (len(manifest.branches), manifest.revision_count) != (1, 1) or source is None:
        fail("invalid_manifest", "Compact snapshot manifest must contain exactly one branch and one revision")
    branch = manifest.branches[0]
    if (branch.role, branch.parent_branch_id, branch.from_revision_id) != ("selected", None, None):
        fail("invalid_manifest", "Compact snapshot must start at one selected branch without a live parent")
    _verify_compact_omissions(source, manifest.revision_offset)


def _verify_compact_omissions(source: dict, revision_offset: int | None) -> None:
    if source.get("includes_prior_saved_revisions", False) is not False:
        fail("invalid_manifest", "Compact snapshot cannot include prior Saved revisions")
    dropped = source.get("dropped_revision_count", 0)
    valid_count_type = isinstance(dropped, int) and not isinstance(dropped, bool)
    if not valid_count_type or dropped < 0:
        fail("invalid_manifest", "Invalid number of omitted Saved revisions")
    if revision_offset is not None and dropped > revision_offset:
        fail("invalid_manifest", "Omitted revision count exceeds the compact revision offset")


def _verify_full_scope(manifest: PortableArchiveManifest, roles: set[str]) -> None:
    has_omissions = manifest.omitted_branch_ids or "unselected_branches" in manifest.omitted_areas
    if has_omissions or roles != {"included"}:
        fail("invalid_manifest", "Full archive cannot declare a partial branch selection")


def _verify_custom_roles(roles: set[str]) -> None:
    if "selected" not in roles or "included" in roles:
        fail("invalid_manifest", "Custom archive requires a selection and its dependencies")


def _verify_history_scope(manifest: PortableArchiveManifest) -> None:
    if manifest.compact_source is not None:
        fail("invalid_manifest", "Non-compact archive manifest must not carry compact_source")
    roles = {branch.role for branch in manifest.branches}
    if manifest.format == FULL_ARCHIVE_FORMAT:
        _verify_full_scope(manifest, roles)
    if manifest.format == CUSTOM_ARCHIVE_FORMAT:
        _verify_custom_roles(roles)


def _verify_scope(manifest: PortableArchiveManifest) -> None:
    if FORMAT_TO_SCOPE[manifest.format] != manifest.scope:
        fail("invalid_manifest", f"Archive format {manifest.format!r} does not match scope {manifest.scope!r}")
    if manifest.format == COMPACT_SNAPSHOT_FORMAT:
        _verify_compact_scope(manifest)
    else:
        _verify_history_scope(manifest)
    _verify_branch_inventory(manifest)


def _verify_branch_inventory(manifest: PortableArchiveManifest) -> None:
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
    _verify_zip_index(entries.keys() | {_MANIFEST_MEMBER}, members)
    _verify_declared_blobs(manifest, entries)
    _verify_member_sizes(entries, members)
    return entries


def _verify_zip_index(expected_members: set[str], members: dict[str, zipfile.ZipInfo]) -> None:
    if missing := sorted(expected_members - members.keys()):
        fail("missing_dependency", f"Archive is missing declared members: {', '.join(missing[:5])}")
    if extra := sorted(members.keys() - expected_members):
        fail("corrupt_archive", f"Archive contains undeclared extra members: {', '.join(extra[:5])}")


def _verify_declared_blobs(manifest: PortableArchiveManifest, entries: dict[str, ManifestEntry]) -> None:
    if manifest.blob_count != len(manifest.blobs):
        fail("invalid_manifest", "Archive blob_count differs from the blob index")
    blob_paths = {f"blobs/{blob.digest}" for blob in manifest.blobs}
    if len(blob_paths) != manifest.blob_count or entries.keys() != blob_paths | _METADATA_MEMBERS:
        fail("invalid_manifest", "Archive member inventory disagrees with manifest blob index")


def _verify_member_sizes(entries: dict[str, ManifestEntry], members: dict[str, zipfile.ZipInfo]) -> None:
    for entry in entries.values():
        if entry.size != members[entry.path].file_size:
            fail("hash_mismatch", f"Archive member {entry.path!r} failed size verification")
        if entry.size > _member_limit(entry.path):
            fail("archive_too_large", f"Archive member {entry.path!r} exceeds size limit")


@contextmanager
def open_archive(
    source: BinaryIO,
    *,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    include_digest: bool = True,
    cancel_check: CancelCheck | None = None,
) -> Iterator[OpenArchive]:
    with checked_archive_stream(source, max_archive_bytes) as size:
        digest = digest_archive_stream(source, size, cancel_check) if include_digest else ""
        try:
            zf = _ZipDirectoryReader(source, size).open()
        except PortableArchiveError:
            raise
        except (zipfile.BadZipFile, OSError, ValueError) as exc:
            raise PortableArchiveError("corrupt_archive", "File is not a valid portable archive ZIP") from exc
        with zf:
            members = _read_zip_inventory(zf)
            manifest = _read_manifest(zf, members[_MANIFEST_MEMBER])
            _verify_scope(manifest)
            entries = _verify_inventory(manifest, members)
            yield OpenArchive(zf, manifest, members, entries, size, digest)


def peek_archive_run_id(archive: ArchiveSource, *, max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES) -> str:
    """Return unverified manifest metadata for read-only inspection."""
    with open_archive_input(archive) as source, open_archive(
        source, max_archive_bytes=max_archive_bytes, include_digest=False,
    ) as opened:
        return opened.manifest.run_id
