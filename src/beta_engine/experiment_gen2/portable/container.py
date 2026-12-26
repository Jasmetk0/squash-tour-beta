"""Deterministic ZIP streaming writer, bounded chunked reader, manifest parser, and preview formatter."""

from __future__ import annotations

import hashlib
import io
import os
import stat
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from beta_engine.experiment_gen2.l5store import FORMAT_L5, XZ_MAGIC, L5Store
from beta_engine.experiment_gen2.portable.blobs import inflate_blob
from beta_engine.experiment_gen2.portable.fs_utils import (
    dumps_canonical,
    loads_strict,
    sha256_bytes,
    sha256_file,
)
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_SNAPSHOT_FORMAT,
    DEFAULT_MAX_ARCHIVE_BYTES,
    FORMAT_TO_SCOPE,
    MAX_METADATA_MEMBER_BYTES,
    MAX_SINGLE_BLOB_BYTES,
    MINIMUM_ENGINE,
    STREAM_CHUNK_BYTES,
    SUPPORTED_FORMATS,
    ZIP_DATE,
    CancelCheck,
    ManifestBlobEntry,
    ManifestEntry,
    PortableArchiveError,
    PortableArchiveManifest,
    ProgressCallback,
    SourceSnapshot,
    check_cancelled,
    fail,
    report_progress,
)


class _MemberWindowHashStream(io.RawIOBase):
    """Seekable single-member window stream that hashes and forwards ZIP bytes in one pass.

    ZipFile.writestr() writes each member sequentially (and only needs seek/tell inside the
    current member). Committing the window after each member bounds RAM to one ZIP member,
    eliminates second-pass file hashing on export, and allows zero-disk preview hashing when
    ``sink`` is ``None``.
    """

    def __init__(self, sink: Any | None) -> None:
        self._sink = sink
        self._hasher = hashlib.sha256()
        self._base_offset = 0
        self._pos = 0
        self._buf = bytearray()

    def writable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        end = self._base_offset + len(self._buf)
        if whence == io.SEEK_SET:
            target = offset
        elif whence == io.SEEK_CUR:
            target = self._pos + offset
        elif whence == io.SEEK_END:
            target = end + offset
        else:
            raise ValueError(f"Unsupported seek whence: {whence}")
        if target < self._base_offset:
            raise io.UnsupportedOperation("Cannot seek before committed ZIP member window")
        self._pos = target
        return self._pos

    def write(self, b: bytes | bytearray | memoryview) -> int:
        data = memoryview(b)
        rel = self._pos - self._base_offset
        end = rel + len(data)
        if rel > len(self._buf):
            self._buf.extend(b"\x00" * (rel - len(self._buf)))
        if end > len(self._buf):
            self._buf.extend(b"\x00" * (end - len(self._buf)))
        self._buf[rel:end] = data
        self._pos += len(data)
        return len(data)

    def commit_window(self) -> None:
        if not self._buf:
            return
        # Include the central directory committed by finalize(), not just payloads.
        if self._base_offset + len(self._buf) > DEFAULT_MAX_ARCHIVE_BYTES:
            fail("archive_too_large", "Archive exceeds supported size budget")
        self._hasher.update(self._buf)
        if self._sink is not None:
            self._sink.write(self._buf)
        self._base_offset += len(self._buf)
        self._buf.clear()

    def finalize(self) -> tuple[int, str]:
        self.commit_window()
        if self._sink is not None:
            self._sink.flush()
        return self._base_offset, self._hasher.hexdigest()


def write_zip_member(
    zf: zipfile.ZipFile,
    path: str,
    data: bytes,
    *,
    compress_type: int,
    window: _MemberWindowHashStream | None = None,
) -> ManifestEntry:
    # The reader enforces uncompressed ZIP member sizes. A compressible
    # manifest can otherwise pass preview but be impossible to import.
    limit = MAX_SINGLE_BLOB_BYTES if path.startswith("blobs/") else MAX_METADATA_MEMBER_BYTES
    if len(data) > limit:
        fail("archive_too_large", f"Archive member {path!r} exceeds size limit")
    info = zipfile.ZipInfo(filename=path, date_time=ZIP_DATE)
    info.compress_type = compress_type
    info.external_attr = 0o100644 << 16
    zf.writestr(info, data, compress_type=compress_type)
    if window is not None:
        window.commit_window()
    return ManifestEntry(path=path, size=len(data), sha256=sha256_bytes(data))


def _serialize_snapshot_meta(snapshot: SourceSnapshot) -> bytes:
    meta_payload: dict[str, Any] = {"format": FORMAT_L5, "run_id": snapshot.sporting_run_id}
    if snapshot.revision_offset is not None:
        meta_payload["revision_offset"] = snapshot.revision_offset
    if snapshot.independent_copy_provenance is not None:
        meta_payload["local_run_id"] = snapshot.local_run_id
        meta_payload["independent_copy_provenance"] = snapshot.independent_copy_provenance.model_dump(mode="json")
    return dumps_canonical(meta_payload)


def _serialize_revisions(snapshot: SourceSnapshot) -> bytes:
    buf = io.BytesIO()
    for rid, bid, seq, root, header_text in snapshot.revisions:
        line = dumps_canonical(
            {"revision_id": rid, "branch_id": bid, "sequence": seq, "root": root, "header": header_text}
        )
        if buf.tell() + len(line) + 1 > MAX_METADATA_MEMBER_BYTES:
            fail("archive_too_large", "Archive member 'revisions.jsonl' exceeds size limit")
        buf.write(line)
        buf.write(b"\n")
    return buf.getvalue()


def _verify_source_blob_inline(digest: str, raw_body: bytes, authenticated_blobs: frozenset[str]) -> Literal["zlib", "xz"]:
    if digest in authenticated_blobs:
        return "xz" if raw_body[:6] == XZ_MAGIC else "zlib"
    codec, _, err = inflate_blob(digest, raw_body)
    if err is not None:
        fail("corrupt_source_blob", f"Source blob {digest[:12]} failed integrity verification: {err}")
    return codec


def _stream_blobs_into_zip(
    store: L5Store,
    zf: zipfile.ZipFile,
    snapshot: SourceSnapshot,
    entries: list[ManifestEntry],
    blob_entries: list[ManifestBlobEntry],
    *,
    window: _MemberWindowHashStream | None,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> None:
    blob_digests = snapshot.blob_digests
    authenticated = snapshot.authenticated_blobs
    total = len(blob_digests)
    for start in range(0, total, 256):
        check_cancelled(cancel_check)
        chunk = blob_digests[start : start + 256]
        marks = ",".join("?" * len(chunk))
        rows = dict(
            store.db.execute(f"SELECT digest, body FROM l5_blobs WHERE digest IN ({marks})", chunk).fetchall()
        )
        for digest in chunk:
            body = rows.get(digest)
            if body is None:
                fail("missing_dependency", f"Blob {digest[:12]} disappeared during export")
            raw_body = bytes(body)
            codec = _verify_source_blob_inline(digest, raw_body, authenticated)
            entry = write_zip_member(zf, f"blobs/{digest}", raw_body, compress_type=zipfile.ZIP_STORED, window=window)
            entries.append(entry)
            blob_entries.append(
                ManifestBlobEntry(digest=digest, codec=codec, packed_size=entry.size, packed_sha256=entry.sha256)
            )
        report_progress(progress, "packaging", min(start + len(chunk), total), total)


def _build_manifest(
    snapshot: SourceSnapshot,
    entries: list[ManifestEntry],
    blob_entries: list[ManifestBlobEntry],
) -> PortableArchiveManifest:
    return PortableArchiveManifest(
        format=snapshot.archive_format,
        minimum_engine=MINIMUM_ENGINE,
        scope=snapshot.archive_scope,
        l5_format=FORMAT_L5,
        run_id=snapshot.local_run_id,
        sporting_run_id=(
            snapshot.sporting_run_id if snapshot.local_run_id != snapshot.sporting_run_id else None
        ),
        primary_branch_id=snapshot.primary_branch_id,
        viewer_branch_id=snapshot.viewer_branch_id,
        display_name=snapshot.display_name,
        profile_key=snapshot.profile_key,
        payload_schema_version=snapshot.payload_schema_version,
        run_calendar=snapshot.run_calendar,
        revision_offset=snapshot.revision_offset,
        branches=snapshot.branches,
        omitted_branch_ids=snapshot.omitted_branch_ids,
        omitted_areas=snapshot.omitted_areas,
        revision_count=len(snapshot.revisions),
        blob_count=len(blob_entries),
        package_provenance=snapshot.package_provenance,
        rng_contract=snapshot.rng_contract,
        compact_source=snapshot.compact_source,
        independent_copy_provenance=snapshot.independent_copy_provenance,
        entries=tuple(entries),
        blobs=tuple(blob_entries),
    )


def stream_archive_with_digest(
    source_path: Path,
    snapshot: SourceSnapshot,
    sink: Any | None,
    *,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[PortableArchiveManifest, int, str]:
    """Stream deterministic ZIP directly from read-only source L5 store with inline SHA-256."""
    resolved = Path(source_path).resolve(strict=True)
    st = os.stat(resolved)
    identity = (st.st_dev, st.st_ino)
    meta_bytes = _serialize_snapshot_meta(snapshot)
    branches_bytes = dumps_canonical([b.model_dump(mode="json") for b in snapshot.branches])
    revisions_bytes = _serialize_revisions(snapshot)

    entries: list[ManifestEntry] = []
    blob_entries: list[ManifestBlobEntry] = []
    window = _MemberWindowHashStream(sink)
    with closing(L5Store.inspection_reader(str(resolved), snapshot.sporting_run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            current_heads = {
                bid: (hrid, hroot)
                for bid, hrid, hroot in store.db.execute(
                    "SELECT branch_id, head_revision_id, head_root FROM l5_branches"
                ).fetchall()
            }
            if current_heads != snapshot.source_heads:
                fail("stale_export_preview", "Saved branch HEADs changed during export")
            if store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] > 0:
                fail("unsaved_changes", "Unsaved Working Draft appeared during export")

            with zipfile.ZipFile(window, mode="w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
                entries.append(
                    write_zip_member(zf, "meta.json", meta_bytes, compress_type=zipfile.ZIP_DEFLATED, window=window)
                )
                entries.append(
                    write_zip_member(
                        zf, "branches.json", branches_bytes, compress_type=zipfile.ZIP_DEFLATED, window=window
                    )
                )
                entries.append(
                    write_zip_member(
                        zf, "revisions.jsonl", revisions_bytes, compress_type=zipfile.ZIP_DEFLATED, window=window
                    )
                )
                _stream_blobs_into_zip(
                    store,
                    zf,
                    snapshot,
                    entries,
                    blob_entries,
                    window=window,
                    progress=progress,
                    cancel_check=cancel_check,
                )
                manifest = _build_manifest(snapshot, entries, blob_entries)
                write_zip_member(
                    zf,
                    "manifest.json",
                    dumps_canonical(manifest.model_dump(mode="json")),
                    compress_type=zipfile.ZIP_DEFLATED,
                    window=window,
                )
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")
    size, archive_digest = window.finalize()
    return manifest, size, archive_digest


def write_archive_stream(
    source_path: Path,
    snapshot: SourceSnapshot,
    dest_file: Path | io.BytesIO,
    *,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> PortableArchiveManifest:
    """Stream deterministic ZIP directly from read-only source L5 store."""
    if isinstance(dest_file, (str, os.PathLike)):
        with open(dest_file, "wb") as handle:
            manifest, _, _ = stream_archive_with_digest(
                source_path, snapshot, handle, progress=progress, cancel_check=cancel_check
            )
            return manifest
    manifest, _, _ = stream_archive_with_digest(
        source_path, snapshot, dest_file, progress=progress, cancel_check=cancel_check
    )
    return manifest


def preview_dict(manifest: PortableArchiveManifest, *, archive_digest: str, archive_size_bytes: int) -> dict[str, Any]:
    out: dict[str, Any] = {
        "schema_version": "gen2_portable_archive_preview.v1",
        "format": manifest.format,
        "minimum_engine": manifest.minimum_engine,
        "scope": manifest.scope,
        "archive_digest": archive_digest,
        "archive_size_bytes": archive_size_bytes,
        "run_id": manifest.run_id,
        "primary_branch_id": manifest.primary_branch_id,
        "viewer_branch_id": manifest.viewer_branch_id,
        "display_name": manifest.display_name,
        "profile_key": manifest.profile_key,
        "payload_schema_version": manifest.payload_schema_version,
        "run_calendar": manifest.run_calendar,
        "revision_offset": manifest.revision_offset,
        "branches": [b.model_dump(mode="json") for b in manifest.branches],
        "expected_branch_heads": {b.branch_id: [b.head_revision_id, b.head_root] for b in manifest.branches},
        "omitted_branch_ids": list(manifest.omitted_branch_ids),
        "omitted_areas": list(manifest.omitted_areas),
        "revision_count": manifest.revision_count,
        "blob_count": manifest.blob_count,
        "package_provenance": manifest.package_provenance,
        "rng_contract": manifest.rng_contract,
        "compact_source": manifest.compact_source,
        "capabilities": {
            "cold_import_original_identity": True,
            "independent_continuation": True,
            "includes_prior_saved_revisions": manifest.format != COMPACT_SNAPSHOT_FORMAT,
            "replace_existing_with_safety_backup": True,
            "independent_copy_new_run_id": True,
        },
    }
    if manifest.sporting_run_id is not None or manifest.independent_copy_provenance is not None:
        out["sporting_run_id"] = manifest.effective_sporting_run_id
        out["independent_copy_provenance"] = (
            manifest.independent_copy_provenance.model_dump(mode="json")
            if manifest.independent_copy_provenance is not None
            else None
        )
    return out


def validate_zip_member_safety(info: zipfile.ZipInfo) -> None:
    name = info.filename
    if not name or name.startswith("/") or "\\" in name or ".." in Path(name).parts or name.endswith("/"):
        fail("unsafe_archive_path", f"Archive contains unsafe member path: {name!r}")
    if stat.S_ISLNK(info.external_attr >> 16):
        fail("unsafe_archive_path", f"Archive member {name!r} is a symbolic link")


def read_bounded_member(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    max_bytes: int,
    *,
    expected_size: int | None = None,
    expected_sha256: str | None = None,
) -> bytes:
    """Read and stream-hash one bounded ZIP member without double-scanning."""
    if info.file_size > max_bytes:
        fail("archive_too_large", f"Archive member {info.filename!r} exceeds size limit")
    out = bytearray()
    hasher = hashlib.sha256() if expected_sha256 is not None else None
    with zf.open(info, "r") as stream:
        while chunk := stream.read(STREAM_CHUNK_BYTES):
            if len(out) + len(chunk) > max_bytes:
                fail("archive_too_large", f"Archive member {info.filename!r} exceeded decompressed size limit")
            out.extend(chunk)
            if hasher is not None:
                hasher.update(chunk)
    raw = bytes(out)
    if expected_size is not None and len(raw) != expected_size:
        fail("hash_mismatch", f"Archive member {info.filename!r} failed size verification")
    if hasher is not None and hasher.hexdigest() != expected_sha256:
        fail("hash_mismatch", f"Archive member {info.filename!r} failed SHA-256 verification")
    return raw


def _validate_manifest_structure(manifest: PortableArchiveManifest, infos: dict[str, zipfile.ZipInfo]) -> None:
    if FORMAT_TO_SCOPE.get(manifest.format) != manifest.scope:
        fail("invalid_manifest", f"Archive format {manifest.format!r} does not match scope {manifest.scope!r}")
    if manifest.format == COMPACT_SNAPSHOT_FORMAT:
        if len(manifest.branches) != 1 or manifest.revision_count != 1 or manifest.compact_source is None:
            fail("invalid_manifest", "Compact snapshot manifest must contain exactly one branch and one revision")
    elif manifest.compact_source is not None:
        fail("invalid_manifest", "Non-compact archive manifest must not carry compact_source")

    declared_paths = [entry.path for entry in manifest.entries]
    if len(declared_paths) != len(set(declared_paths)):
        fail("invalid_manifest", "Archive manifest declares duplicate entry paths")
    expected_members = set(declared_paths) | {"manifest.json"}
    actual_members = set(infos)
    if missing := sorted(expected_members - actual_members):
        fail("missing_dependency", f"Archive is missing declared members: {', '.join(missing[:5])}")
    if extra := sorted(actual_members - expected_members):
        fail("corrupt_archive", f"Archive contains undeclared extra members: {', '.join(extra[:5])}")


def open_and_parse_manifest(
    archive_source: Path | bytes,
    *,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
) -> tuple[zipfile.ZipFile, PortableArchiveManifest, str, int, dict[str, zipfile.ZipInfo]]:
    if isinstance(archive_source, Path):
        resolved = archive_source.resolve(strict=True)
        size, archive_digest = sha256_file(resolved)
        source_obj: Any = resolved
    else:
        size = len(archive_source)
        archive_digest = sha256_bytes(archive_source)
        source_obj = io.BytesIO(archive_source)
    if size > max_archive_bytes:
        fail("archive_too_large", "Archive exceeds supported size budget")

    try:
        zf = zipfile.ZipFile(source_obj, mode="r")
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        raise PortableArchiveError("corrupt_archive", "File is not a valid portable archive ZIP") from exc

    try:
        infos: dict[str, zipfile.ZipInfo] = {}
        for info in zf.infolist():
            validate_zip_member_safety(info)
            if info.filename in infos:
                fail("corrupt_archive", f"Duplicate archive member: {info.filename!r}")
            infos[info.filename] = info
        if "manifest.json" not in infos:
            fail("invalid_manifest", "Archive is missing manifest.json")
        manifest_raw = read_bounded_member(zf, infos["manifest.json"], MAX_METADATA_MEMBER_BYTES)
        manifest_obj = loads_strict(manifest_raw)
        if not isinstance(manifest_obj, dict):
            fail("invalid_manifest", "Archive manifest must be a JSON object")
        fmt = manifest_obj.get("format")
        if fmt not in SUPPORTED_FORMATS:
            min_engine = manifest_obj.get("minimum_engine") or "unknown"
            fail(
                "unsupported_archive_version",
                f"Unsupported archive format {fmt!r} (minimum required engine: {min_engine!r}); "
                "partial loading or silent downgrade is refused",
            )
        try:
            manifest = PortableArchiveManifest.model_validate_json(manifest_raw)
        except ValidationError as exc:
            raise PortableArchiveError("invalid_manifest", f"Archive manifest failed validation: {exc}") from exc
        _validate_manifest_structure(manifest, infos)
        return zf, manifest, archive_digest, size, infos
    except BaseException:
        zf.close()
        raise


def peek_archive_run_id(archive_source: Path | bytes, *, max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES) -> str:
    """Safely inspect manifest.json to resolve the archive's run_id before acquiring exclusive leases."""
    zf, manifest, _digest, _size, _infos = open_and_parse_manifest(
        archive_source, max_archive_bytes=max_archive_bytes
    )
    zf.close()
    return manifest.run_id

