"""Deterministic ZIP streaming writer, bounded chunked reader, manifest parser, and preview formatter."""

from __future__ import annotations

import hashlib
import io
import os
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any, Literal

from beta_engine.experiment_gen2.l5store import FORMAT_L5, XZ_MAGIC, L5Store
from beta_engine.experiment_gen2.portable.blobs import iter_source_blobs
from beta_engine.experiment_gen2.portable.fs_utils import (
    dumps_canonical,
    sha256_bytes,
)
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_SNAPSHOT_FORMAT,
    DEFAULT_MAX_ARCHIVE_BYTES,
    MAX_METADATA_MEMBER_BYTES,
    MAX_SINGLE_BLOB_BYTES,
    MAX_ZIP_DIRECTORY_BYTES,
    MINIMUM_ENGINE,
    STREAM_CHUNK_BYTES,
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
from beta_engine.experiment_gen2.portable.packed_blob import verify_packed_blob

_RETAIN_BYTES_AT = 256 * 1024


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
        self._tail = b""
        self._write_failed = False
        self._in_sink = False

    def _check_access(self) -> None:
        if self._in_sink:
            raise io.UnsupportedOperation("Cannot change a ZIP window from its sink callback")

    def writable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def _window_size(self) -> int:
        return len(self._buf) + len(self._tail)

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        self._check_access()
        end = self._base_offset + self._window_size()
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
        self._check_access()
        data = memoryview(b)
        rel = self._pos - self._base_offset
        end = rel + len(data)
        # ZIP_STORED sends a packed body and then patches its local header.
        # Retain only immutable bytes, as a read-only suffix of the window.
        if type(b) is bytes and len(b) >= _RETAIN_BYTES_AT and not self._tail and rel == len(self._buf):
            self._tail = b
            self._pos += len(data)
            return len(data)

        # Revert to one mutable buffer for a different write pattern.
        if self._tail and (end > len(self._buf) or type(b) is not bytes):
            self._buf.extend(self._tail)
            self._tail = b""
        if rel > len(self._buf):
            self._buf.extend(b"\x00" * (rel - len(self._buf)))
        if rel == len(self._buf):
            self._buf.extend(data)
        else:
            self._buf[rel:end] = data
        self._pos += len(data)
        return len(data)

    def _write_and_hash(self, part: bytes) -> None:
        if self._sink.write(part) != len(part):
            fail("storage_unavailable", "Incomplete portable archive write")
        self._hasher.update(part)

    def _abort_window(self) -> None:
        # ZipFile.close writes the directory even when a member exceeds the
        # budget. Give it a fresh window so it cannot copy a rejected body.
        self._write_failed = True
        self._base_offset = self._pos
        self._buf = bytearray()
        self._tail = b""

    def commit_window(self) -> None:
        self._check_access()
        if self._write_failed:
            fail("storage_unavailable", "Cannot resume an incomplete archive write")
        size = self._window_size()
        if not size:
            return
        # Include the central directory committed by finalize(), not just payloads.
        if self._base_offset + size > DEFAULT_MAX_ARCHIVE_BYTES:
            self._abort_window()
            fail("archive_too_large", "Archive exceeds supported size budget")
        if self._sink is None:
            self._hasher.update(self._buf)
            self._hasher.update(self._tail)
        else:
            # A partial write may already have advanced the sink. Never retry
            # that window or issue a digest for bytes that did not reach it.
            self._write_failed = True
            self._in_sink = True
            try:
                # Even a read-only view exposes the mutable prefix via .obj.
                # Give the sink and hash exactly the same immutable bytes.
                with memoryview(self._buf) as prefix:
                    for start in range(0, len(prefix), STREAM_CHUNK_BYTES):
                        self._write_and_hash(bytes(prefix[start : start + STREAM_CHUNK_BYTES]))
                if self._tail:
                    self._write_and_hash(self._tail)
            except BaseException:
                self._abort_window()
                raise
            finally:
                self._in_sink = False
        self._buf = bytearray()
        self._tail = b""
        self._base_offset += size
        self._write_failed = False

    def finalize(self) -> tuple[int, str]:
        self._check_access()
        if self._window_size() > MAX_ZIP_DIRECTORY_BYTES:
            fail("archive_too_large", "ZIP directory exceeds its size budget")
        self.commit_window()
        if self._sink is not None:
            self._in_sink = True
            try:
                self._sink.flush()
            finally:
                self._in_sink = False
        return self._base_offset, self._hasher.hexdigest()


def write_zip_member(
    zf: zipfile.ZipFile,
    path: str,
    data: bytes,
    *,
    window: _MemberWindowHashStream | None = None,
) -> ManifestEntry:
    # The reader enforces uncompressed ZIP member sizes. A compressible
    # manifest can otherwise pass preview but be impossible to import.
    is_blob = path.startswith("blobs/")
    limit = MAX_SINGLE_BLOB_BYTES if is_blob else MAX_METADATA_MEMBER_BYTES
    if len(data) > limit:
        fail("archive_too_large", f"Archive member {path!r} exceeds size limit")
    info = zipfile.ZipInfo(filename=path, date_time=ZIP_DATE)
    info.compress_type = zipfile.ZIP_STORED if is_blob else zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    zf.writestr(info, data, compress_type=info.compress_type)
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


def _verify_source_blob_inline(
    digest: str, raw_body: bytes, authenticated_blobs: frozenset[str], cancel_check: CancelCheck | None
) -> Literal["zlib", "xz"]:
    if digest in authenticated_blobs:
        return "xz" if raw_body[:6] == XZ_MAGIC else "zlib"
    try:
        return verify_packed_blob(digest, raw_body, cancel_check=cancel_check)
    except PortableArchiveError as exc:
        if exc.code != "hash_mismatch":
            raise
        raise PortableArchiveError("corrupt_source_blob", str(exc)) from exc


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
        for digest, body in iter_source_blobs(store, chunk, max_bytes=MAX_SINGLE_BLOB_BYTES):
            if body is None:
                fail("archive_too_large", f"Source blob {digest[:12]} exceeds the packed size limit")
            codec = _verify_source_blob_inline(digest, body, authenticated, cancel_check)
            entry = write_zip_member(zf, f"blobs/{digest}", body, window=window)
            entries.append(entry)
            blob_entries.append(
                ManifestBlobEntry(digest=digest, codec=codec, packed_size=entry.size, packed_sha256=entry.sha256)
            )
            del body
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
                entries.append(write_zip_member(zf, "meta.json", meta_bytes, window=window))
                entries.append(write_zip_member(zf, "branches.json", branches_bytes, window=window))
                entries.append(write_zip_member(zf, "revisions.jsonl", revisions_bytes, window=window))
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
                check_cancelled(cancel_check)
                manifest = _build_manifest(snapshot, entries, blob_entries)
                write_zip_member(
                    zf,
                    "manifest.json",
                    dumps_canonical(manifest.model_dump(mode="json")),
                    window=window,
                )
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")
    check_cancelled(cancel_check)
    size, archive_digest = window.finalize()
    check_cancelled(cancel_check)
    return manifest, size, archive_digest


def write_archive_stream(
    source_path: Path,
    snapshot: SourceSnapshot,
    dest_file: Path | io.BytesIO,
    *,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> PortableArchiveManifest:
    """Stream to a new path or a caller-owned buffer without truncating an existing career."""
    if isinstance(dest_file, (str, os.PathLike)):
        with open(dest_file, "xb") as handle:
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
