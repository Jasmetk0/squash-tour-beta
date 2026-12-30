"""Isolated L5 database staging, cryptographic verification, and runtime deep-checking."""

from __future__ import annotations

import gc
import os
import sqlite3
import traceback
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Lock
from typing import Any

from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import (
    EMPTY_SCHEMA,
    FAX_SETUP_SCHEMA,
    FORMAT_L5,
    HEADER_L5,
    L5Store,
    digest_text,
    is_native_fork_header,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.portable.archive_input import (
    ArchiveSource,
    open_archive_input,
)
from beta_engine.experiment_gen2.portable.archive_reader import (
    OpenArchive,
    open_archive,
)
from beta_engine.experiment_gen2.portable.blobs import BlobReferences
from beta_engine.experiment_gen2.portable.fs_utils import (
    is_disk_full_error,
    loads_strict,
    require_disk_headroom,
)
from beta_engine.experiment_gen2.portable.identity import (
    parse_independent_copy_provenance,
    write_independent_copy_meta,
)
from beta_engine.experiment_gen2.portable.manifest_review import (
    verify_saved_branch_metadata,
)
from beta_engine.experiment_gen2.portable.models import (
    DEFAULT_MAX_ARCHIVE_BYTES,
    MIN_FREE_DISK_FLOOR,
    CancelCheck,
    IndependentCopyProvenance,
    ManifestBranchEntry,
    PortableArchiveError,
    PortableArchiveManifest,
    ProgressCallback,
    check_cancelled,
    fail,
    report_progress,
)
from beta_engine.experiment_gen2.portable.packed_blob import (
    verify_packed_blob,
    verify_packed_blob_stream,
)
from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)

_ALLOWED_META_KEYS = frozenset({"format", "run_id", "revision_offset", "local_run_id", "independent_copy_provenance"})
_STREAM_PACKED_BLOB_BYTES = 4 * 1024 * 1024
_RUNTIME_VALIDATION_SLOT = Lock()


def _validate_meta_and_branches(
    meta_obj: Any,
    branches_obj: Any,
    manifest: PortableArchiveManifest,
) -> IndependentCopyProvenance | None:
    sporting_run_id = manifest.effective_sporting_run_id
    if not isinstance(meta_obj, dict) or meta_obj.get("format") != FORMAT_L5 or meta_obj.get("run_id") != sporting_run_id:
        fail("invalid_manifest", "Archive meta.json disagrees with manifest run_id/format")
    if set(meta_obj) - _ALLOWED_META_KEYS:
        fail("invalid_manifest", "Archive meta.json contains unsupported keys")
    if meta_obj.get("revision_offset") != manifest.revision_offset:
        fail("invalid_manifest", "Archive meta.json revision_offset disagrees with manifest")

    copy_prov = _validate_meta_copy_provenance(meta_obj, manifest, sporting_run_id)
    if not isinstance(branches_obj, list) or branches_obj != [b.model_dump(mode="json") for b in manifest.branches]:
        fail("invalid_manifest", "Archive branches.json contents differ from manifest")
    return copy_prov


def _validate_meta_copy_provenance(
    meta_obj: dict[str, Any],
    manifest: PortableArchiveManifest,
    sporting_run_id: str,
) -> IndependentCopyProvenance | None:
    raw_local = meta_obj.get("local_run_id")
    raw_prov = meta_obj.get("independent_copy_provenance")
    if raw_local is None and raw_prov is None:
        if manifest.independent_copy_provenance is not None or manifest.sporting_run_id is not None:
            fail("invalid_manifest", "Manifest declares independent_copy metadata absent from meta.json")
        return None
    if raw_local != manifest.run_id or raw_prov is None:
        fail("invalid_manifest", "Archive meta.json independent_copy metadata disagrees with manifest")
    prov = parse_independent_copy_provenance(
        raw_prov, expected_local_run_id=manifest.run_id, expected_sporting_run_id=sporting_run_id
    )
    if manifest.independent_copy_provenance != prov:
        fail("invalid_manifest", "Archive manifest independent_copy_provenance disagrees with meta.json")
    return prov


def _validate_revision_header(
    header_obj: Any,
    *,
    rid: str,
    bid: str,
    seq: int,
    header_text: str,
    sporting_run_id: str,
) -> dict[str, Any]:
    if not isinstance(header_obj, dict) or u_text(header_obj) != header_text:
        fail("corrupt_archive", f"Revision {rid} header is not canonical JSON")
    identity = (
        header_obj.get("format"),
        header_obj.get("run_id"),
        header_obj.get("revision_id"),
        header_obj.get("branch_id"),
        header_obj.get("sequence"),
    )
    if identity != (HEADER_L5, sporting_run_id, rid, bid, seq):
        fail("corrupt_archive", f"Revision {rid} header identity mismatch")
    if is_native_fork_header(header_obj) or header_obj.get("payload_schema_version") == FAX_SETUP_SCHEMA:
        fail("unsupported_archive_version", "Archive contains unsupported internal pilot schema")
    return header_obj


def _parse_one_revision_line(
    line: bytes,
    sporting_run_id: str,
    seen_rids: set[str],
) -> tuple[tuple[str, str, int, str, bytes], dict[str, Any]]:
    item = loads_strict(line)
    if not isinstance(item, dict) or set(item) != {"revision_id", "branch_id", "sequence", "root", "header"}:
        fail("corrupt_archive", "Malformed revision line in revisions.jsonl")
    rid, bid, seq, root, header_text = (
        item["revision_id"],
        item["branch_id"],
        item["sequence"],
        item["root"],
        item["header"],
    )
    if not all(isinstance(v, str) for v in (rid, bid, root, header_text)) or type(seq) is not int:
        fail("corrupt_archive", "Invalid field types in revisions.jsonl")
    if rid in seen_rids:
        fail("corrupt_archive", f"Duplicate revision_id in archive: {rid}")
    seen_rids.add(rid)
    if digest_text(header_text) != root:
        fail("hash_mismatch", f"Revision {rid} header SHA-256 differs from declared root")
    header_obj = _validate_revision_header(
        loads_strict(header_text),
        rid=rid,
        bid=bid,
        seq=seq,
        header_text=header_text,
        sporting_run_id=sporting_run_id,
    )
    return (rid, bid, seq, root, header_text.encode("utf-8")), header_obj


def _revision_rows(
    archive: OpenArchive,
    references: BlobReferences,
    cancel_check: CancelCheck | None,
) -> Iterator[tuple[str, str, int, str, bytes]]:
    sporting_run_id = archive.manifest.effective_sporting_run_id
    seen_rids: set[str] = set()
    for index, line in enumerate(archive.revision_lines()):
        if index % 64 == 0:
            check_cancelled(cancel_check)
        if not line.strip():
            continue
        row, header_obj = _parse_one_revision_line(line, sporting_run_id, seen_rids)
        references.add_header(header_obj)
        yield row
    if len(seen_rids) != archive.manifest.revision_count:
        fail("invalid_manifest", "Archive revision count differs from manifest")


def _stage_sqlite_from_zip(
    archive: OpenArchive,
    references: BlobReferences,
    copy_provenance: IndependentCopyProvenance | None,
    staging_sqlite: Path,
    *,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> None:
    manifest = archive.manifest
    sporting_run_id = manifest.effective_sporting_run_id
    declared_bytes = sum(entry.size for entry in archive.entries.values())
    require_disk_headroom(staging_sqlite.parent, max(archive.size * 2, declared_bytes) + MIN_FREE_DISK_FLOOR)
    try:
        with closing(L5Store(staging_sqlite, create=True, run_id=sporting_run_id)) as store:
            # Private disposable staging DB: avoid doubling temp disk writes via WAL during bulk load,
            # then restore full durability (DELETE + synchronous=FULL) immediately after COMMIT.
            store.db.execute("PRAGMA journal_mode=MEMORY")
            store.db.execute("PRAGMA synchronous=OFF")
            store.db.execute("BEGIN IMMEDIATE")
            if manifest.revision_offset is not None:
                store.set_revision_offset(manifest.revision_offset)
            if copy_provenance is not None:
                write_independent_copy_meta(store.db, copy_provenance)
            store.db.executemany(
                "INSERT INTO l5_revisions(revision_id, branch_id, sequence, root, header) VALUES (?,?,?,?,?)",
                _revision_rows(archive, references, cancel_check),
            )
            store.db.executemany(
                "INSERT INTO l5_branches(branch_id, head_revision_id, head_root) VALUES (?,?,?)",
                [(b.branch_id, b.head_revision_id, b.head_root) for b in manifest.branches],
            )
            _stream_verified_blobs_into_store(store, archive, progress=progress, cancel_check=cancel_check)
            store.db.execute("COMMIT")
            store.db.execute("PRAGMA journal_mode=DELETE")
            store.db.execute("PRAGMA synchronous=FULL")
    except PortableArchiveError:
        raise
    except (OSError, sqlite3.Error) as exc:
        if is_disk_full_error(exc):
            raise PortableArchiveError("storage_full", "Insufficient disk space while staging import") from exc
        raise PortableArchiveError("corrupt_archive", f"Failed staging L5 database: {exc}") from exc


def _stream_verified_blobs_into_store(
    store: L5Store,
    archive: OpenArchive,
    *,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> None:
    total = len(archive.manifest.blobs)
    for idx, blob_spec in enumerate(archive.manifest.blobs, start=1):
        if idx % 64 == 1:
            check_cancelled(cancel_check)
        member_path = f"blobs/{blob_spec.digest}"
        entry = archive.entries[member_path]
        if entry.size != blob_spec.packed_size or entry.sha256 != blob_spec.packed_sha256:
            fail("hash_mismatch", f"Blob {blob_spec.digest[:12]} packed hash mismatch")
        if entry.size >= _STREAM_PACKED_BLOB_BYTES:
            codec = _stage_large_blob(store.db, archive, member_path, blob_spec.digest, entry.size, cancel_check)
        else:
            codec = _stage_small_blob(store.db, archive, member_path, blob_spec.digest, cancel_check)
        if codec != blob_spec.codec:
            fail("corrupt_archive", f"Blob {blob_spec.digest[:12]} codec mismatch")
        if idx % 256 == 0 or idx == total:
            report_progress(progress, "staging_l5", idx, total)


def _stage_small_blob(db: sqlite3.Connection, archive: OpenArchive, path: str, digest: str, cancel_check: CancelCheck | None):
    body = archive.read_member(path)
    codec = verify_packed_blob(digest, body, cancel_check=cancel_check)
    db.execute("INSERT INTO l5_blobs(digest, body) VALUES (?,?)", (digest, body))
    return codec


def _stage_large_blob(
    db: sqlite3.Connection, archive: OpenArchive, path: str, digest: str, size: int, cancel_check: CancelCheck | None,
):
    row_id = db.execute("INSERT INTO l5_blobs(digest, body) VALUES (?, zeroblob(?))", (digest, size)).lastrowid
    with db.blobopen("l5_blobs", "body", row_id) as target:
        def copy_chunks() -> Iterator[bytes]:
            for chunk in archive.member_chunks(path):
                target.write(chunk)
                yield chunk

        return verify_packed_blob_stream(digest, copy_chunks(), cancel_check=cancel_check)


def _verify_staged_health(staging_sqlite: Path, sporting_run_id: str) -> None:
    # Skip duplicate full SQLite integrity_check here; the authoritative final
    # PRAGMA integrity_check runs below right after journal_mode=DELETE.
    health = inspect_l5_storage(staging_sqlite, integrity="none", verify_blobs=False, run_id=sporting_run_id)
    if health["status"] == "critical":
        reasons = ", ".join(r["code"] for r in health.get("reasons", []))
        fail("corrupt_archive", f"Staged L5 store failed health verification: {reasons}")
    if health["revisions"]["verified_reachable"] != health["revisions"]["total_rows"]:
        fail("orphan_content", "Archive contains unreachable orphan revisions")


def _verify_staged_blobs(
    store: L5Store,
    manifest: PortableArchiveManifest,
    references: BlobReferences,
    cancel_check: CancelCheck | None,
) -> None:
    # Keep temporary validation sets out of the subsequent per-branch runtime audit.
    reachable = references.walk(store, cancel_check=cancel_check)[0]
    present = {blob.digest for blob in manifest.blobs}
    if not reachable.issubset(present):
        fail("missing_dependency", "Staged L5 store has missing blob dependencies")
    if len(present) != len(reachable):
        fail("orphan_content", "Archive contains unreferenced orphan blobs")


def _verify_staged_runtime(
    staging_sqlite: Path,
    manifest: PortableArchiveManifest,
    references: BlobReferences,
    *,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> None:
    sporting_run_id = manifest.effective_sporting_run_id
    _verify_staged_health(staging_sqlite, sporting_run_id)

    try:
        with configured_l5_verification_env(), closing(L5Store(staging_sqlite, run_id=sporting_run_id)) as store:
            _verify_staged_blobs(store, manifest, references, cancel_check)

            _verify_branches(store, manifest, progress, cancel_check)

            store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            store.db.execute("PRAGMA journal_mode=DELETE")
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                fail("corrupt_archive", "Staged L5 database failed final SQLite integrity check")
    except PortableArchiveError:
        raise
    except (G2IntegrityError, G2ConflictError, ValueError, KeyError, sqlite3.Error) as exc:
        if is_disk_full_error(exc):
            raise PortableArchiveError("storage_full", "Insufficient disk space during import validation") from exc
        raise PortableArchiveError("corrupt_archive", f"Runtime verification of archive failed: {exc}") from exc


def _verify_branches(store, manifest, progress, cancel_check):
    total = len(manifest.branches)
    loan = _BranchEvents()
    try:
        for index, branch in enumerate(manifest.branches, start=1):
            check_cancelled(cancel_check)
            borrowed = loan.decoded is not None
            try:
                _verify_one_branch(store, manifest, manifest.effective_sporting_run_id, branch, loan, index < total)
            except BaseException as exc:
                if borrowed:
                    # A failed open retains both the decoded argument and
                    # the partial runtime in its unwound stack frames.
                    traceback.clear_frames(exc.__traceback__)
                raise
            report_progress(progress, "verifying_runtime", index, total)
        check_cancelled(cancel_check)
    finally:
        # A cancelled operation or a failed progress callback may keep its traceback.
        loan.clear()


class _BranchEvents:
    """A single-use loan between adjacent semantic opens of this private store."""

    def __init__(self) -> None:
        self.scope: tuple | None = None
        self.decoded: tuple[dict, Any] | None = None

    def clear(self) -> None:
        self.scope = self.decoded = None

    def take(self, scope, window):
        try:
            if scope is None or self.scope != scope or self.decoded is None:
                return None
            # Drop divergent history before decoding the next window. Runtime
            # still reads, authenticates and re-encodes each borrowed event.
            events, fields = self.decoded
            shared = {key: events[key] for key in window if key in events}
            return (shared, fields) if shared else None
        finally:
            self.clear()


def _loan_context(store, chain, sporting_branch):
    from beta_engine.experiment_gen2 import performance_profile, verified_heads
    from beta_engine.experiment_gen2.l2 import CP_KEY, TOUR_KEY

    if (os.environ.get(performance_profile.PROFILE) != "fast" or verified_heads.mode() != "process"
            or os.environ.get("G2_CPP_CANONICAL") != "on"):
        return None, ()

    header = chain[0][2]
    components = header["components"]
    cp = store.get_json(components[CP_KEY])
    tour = store.get_json(components[TOUR_KEY])
    window = cp["seqs"]["cp.events"]["window"]
    if not isinstance(window, list) or not all(isinstance(digest, str) for digest in window):
        fail("corrupt_archive", "Invalid checkpoint event window")
    if not isinstance(tour["frame"], dict):
        fail("corrupt_archive", "Invalid Tour frame")
    if "policies" not in tour["frame"]:
        return None, ()
    # The authenticated summary binds the closing policy and native creation
    # command (including RNG and numerics). A new summary costs a fresh decode.
    scope = (
        header["run_id"], sporting_branch, chain[-1][:2], header["payload_schema_version"],
        header["summary"], cp["root_cp"], u_text(cp["frame"]), u_text(tour["frame"]["policies"]),
    )
    return scope, window


def _verify_one_branch(
    store: L5Store,
    manifest: PortableArchiveManifest,
    sporting_run_id: str,
    branch: ManifestBranchEntry,
    loan: _BranchEvents,
    has_next: bool,
) -> None:
    chain = store.authenticated_lineage(
        sporting_run_id, branch.branch_id, expected_head=(branch.head_revision_id, branch.head_root)
    )
    verify_saved_branch_metadata(store, manifest, branch, chain)

    if manifest.payload_schema_version == EMPTY_SCHEMA:
        from beta_engine.experiment_gen2.native_empty import ManualRuntime

        rt = ManualRuntime(store, sporting_run_id, branch.branch_id)
        if rt.head != (branch.head_revision_id, branch.head_root):
            fail("corrupt_archive", f"Manual branch {branch.branch_id} opened at unexpected HEAD")
        return

    from beta_engine.experiment_gen2 import strict_events
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    sporting_branch = chain[0][2].get("sporting_branch_id", manifest.primary_branch_id)
    scope, window = (None, ())
    if has_next or loan.decoded is not None:
        scope, window = _loan_context(store, chain, sporting_branch)
    with closing(
        L5Runtime.open(
            store, sporting_run_id, sporting_branch, pointer=branch.branch_id, semantic=True,
            decoded=loan.take(scope, window),
        )
    ) as rt:
        if rt.pending or rt.head_id != branch.head_revision_id or rt.head_root != branch.head_root:
            fail("corrupt_archive", f"Branch {branch.branch_id} opened at unexpected HEAD")
        verified_head_id, verified_head_root = rt.head_id, rt.head_root
        if has_next and scope is not None:
            # Unlike handed_over(), events_of() lets close unfreeze the heap
            # even if cancellation or a failed audit prevents the next open.
            loan.scope = scope
            loan.decoded = strict_events.events_of(rt)
    del rt
    gc.collect()
    audit_checkpoint(store, sporting_run_id, verified_head_id, verified_head_root)


def verify_and_stage_l5(
    archive_source: ArchiveSource,
    staging_sqlite: Path,
    *,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[PortableArchiveManifest, str, int]:
    """Verify every archive byte, reconstruct an isolated L5 DB, and deep-verify it."""
    check_cancelled(cancel_check)
    report_progress(progress, "verifying_archive", 0, 1)
    references = BlobReferences()
    with (
        open_archive_input(archive_source) as source,
        open_archive(source, max_archive_bytes=max_archive_bytes, cancel_check=cancel_check) as archive,
    ):
        manifest, archive_digest, size = archive.manifest, archive.digest, archive.size
        copy_prov = _validate_meta_and_branches(
            loads_strict(archive.read_member("meta.json")),
            loads_strict(archive.read_member("branches.json")),
            manifest,
        )
        _stage_sqlite_from_zip(
            archive,
            references,
            copy_prov,
            staging_sqlite,
            progress=progress,
            cancel_check=cancel_check,
        )
    del archive

    with _runtime_validation_slot(cancel_check):
        _verify_staged_runtime(
            staging_sqlite, manifest, references, progress=progress, cancel_check=cancel_check,
        )
    return manifest, archive_digest, size


@contextmanager
def _runtime_validation_slot(cancel_check: CancelCheck | None) -> Iterator[None]:
    """Keep the most memory-intensive verification phase to one archive per process."""
    while not _RUNTIME_VALIDATION_SLOT.acquire(timeout=0.1):
        check_cancelled(cancel_check)
    try:
        check_cancelled(cancel_check)
        yield
    finally:
        _RUNTIME_VALIDATION_SLOT.release()


def attach_independent_copy_to_staged_db(
    staging_sqlite: Path,
    provenance: IndependentCopyProvenance,
) -> None:
    """Attach versioned local_run_id & provenance to a verified closed staged L5 DB without touching history."""
    with closing(sqlite3.connect(staging_sqlite, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            write_independent_copy_meta(db, provenance)
            db.execute("COMMIT")
            db.execute("PRAGMA journal_mode=DELETE")
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                fail("corrupt_archive", "Staged independent copy failed SQLite integrity_check")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
