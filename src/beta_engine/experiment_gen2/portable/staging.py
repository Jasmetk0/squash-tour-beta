"""Isolated L5 database staging, cryptographic verification, and runtime deep-checking."""

from __future__ import annotations

import gc
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any

from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5_storage_health_blobs import inflate_blob
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import (
    COMPACT_SNAPSHOT_BASE,
    EMPTY_SCHEMA,
    FAX_SETUP_SCHEMA,
    FORMAT_L5,
    HEADER_L5,
    L5Store,
    digest_text,
    is_native_fork_header,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs
from beta_engine.experiment_gen2.portable.container import (
    open_and_parse_manifest,
    read_bounded_member,
)
from beta_engine.experiment_gen2.portable.fs_utils import (
    is_disk_full_error,
    loads_strict,
    require_disk_headroom,
)
from beta_engine.experiment_gen2.portable.identity import (
    parse_independent_copy_provenance,
    write_independent_copy_meta,
)
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_SNAPSHOT_FORMAT,
    DEFAULT_MAX_ARCHIVE_BYTES,
    MAX_METADATA_MEMBER_BYTES,
    MAX_SINGLE_BLOB_BYTES,
    MIN_FREE_DISK_FLOOR,
    CancelCheck,
    IndependentCopyProvenance,
    ManifestEntry,
    PortableArchiveError,
    PortableArchiveManifest,
    ProgressCallback,
    check_cancelled,
    fail,
    report_progress,
)
from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)

_ALLOWED_META_KEYS = frozenset({"format", "run_id", "revision_offset", "local_run_id", "independent_copy_provenance"})


def _read_member_checked(
    zf: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    entries_by_path: dict[str, ManifestEntry],
    path: str,
    max_bytes: int,
) -> bytes:
    entry = entries_by_path.get(path)
    if entry is None:
        fail("missing_dependency", f"Archive manifest is missing required member {path!r}")
    try:
        return read_bounded_member(
            zf, infos[path], max_bytes, expected_size=entry.size, expected_sha256=entry.sha256
        )
    except PortableArchiveError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, ValueError) as exc:
        raise PortableArchiveError("corrupt_archive", f"Failed reading archive member {path!r}") from exc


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


def _parse_revisions(
    revisions_raw: bytes,
    manifest: PortableArchiveManifest,
) -> tuple[list[tuple[str, str, int, str, bytes]], list[dict[str, Any]]]:
    sporting_run_id = manifest.effective_sporting_run_id
    rev_rows: list[tuple[str, str, int, str, bytes]] = []
    rev_headers: list[dict[str, Any]] = []
    seen_rids: set[str] = set()
    for line in revisions_raw.splitlines():
        if not line.strip():
            continue
        row, header_obj = _parse_one_revision_line(line, sporting_run_id, seen_rids)
        rev_rows.append(row)
        rev_headers.append(header_obj)
    if len(rev_rows) != manifest.revision_count:
        fail("invalid_manifest", "Archive revision count differs from manifest")
    return rev_rows, rev_headers


def _stage_sqlite_from_zip(
    zf: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    entries_by_path: dict[str, ManifestEntry],
    manifest: PortableArchiveManifest,
    rev_rows: list[tuple[str, str, int, str, bytes]],
    copy_provenance: IndependentCopyProvenance | None,
    staging_sqlite: Path,
    archive_size: int,
    *,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> None:
    sporting_run_id = manifest.effective_sporting_run_id
    require_disk_headroom(staging_sqlite.parent, archive_size * 2 + MIN_FREE_DISK_FLOOR)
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
                rev_rows,
            )
            store.db.executemany(
                "INSERT INTO l5_branches(branch_id, head_revision_id, head_root) VALUES (?,?,?)",
                [(b.branch_id, b.head_revision_id, b.head_root) for b in manifest.branches],
            )
            _stream_verified_blobs_into_store(
                store, zf, infos, entries_by_path, manifest, progress=progress, cancel_check=cancel_check
            )
            store.db.execute("COMMIT")
            store.db.execute("PRAGMA journal_mode=DELETE")
            store.db.execute("PRAGMA synchronous=FULL")
    except PortableArchiveError:
        raise
    except BaseException as exc:
        if is_disk_full_error(exc):
            raise PortableArchiveError("storage_full", "Insufficient disk space while staging import") from exc
        raise PortableArchiveError("corrupt_archive", f"Failed staging L5 database: {exc}") from exc


def _stream_verified_blobs_into_store(
    store: L5Store,
    zf: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    entries_by_path: dict[str, ManifestEntry],
    manifest: PortableArchiveManifest,
    *,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> None:
    total = len(manifest.blobs)
    batch: list[tuple[str, bytes]] = []
    for idx, blob_spec in enumerate(manifest.blobs, start=1):
        if idx % 64 == 1:
            check_cancelled(cancel_check)
        member_path = f"blobs/{blob_spec.digest}"
        entry = entries_by_path[member_path]
        if entry.size != blob_spec.packed_size or entry.sha256 != blob_spec.packed_sha256:
            fail("hash_mismatch", f"Blob {blob_spec.digest[:12]} packed hash mismatch")
        body = _read_member_checked(zf, infos, entries_by_path, member_path, MAX_SINGLE_BLOB_BYTES)
        codec, _, err = inflate_blob(blob_spec.digest, body)
        if err is not None:
            fail("hash_mismatch", f"Blob {blob_spec.digest[:12]} failed integrity verification: {err}")
        if codec != blob_spec.codec:
            fail("corrupt_archive", f"Blob {blob_spec.digest[:12]} codec mismatch")
        batch.append((blob_spec.digest, body))
        if len(batch) >= 256:
            store.db.executemany("INSERT INTO l5_blobs(digest, body) VALUES (?,?)", batch)
            batch.clear()
            report_progress(progress, "staging_l5", idx, total)
    if batch:
        store.db.executemany("INSERT INTO l5_blobs(digest, body) VALUES (?,?)", batch)
        report_progress(progress, "staging_l5", total, total)


def _verify_staged_runtime(
    staging_sqlite: Path,
    manifest: PortableArchiveManifest,
    rev_headers: list[dict[str, Any]],
    present_blobs: set[str],
    *,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> None:
    sporting_run_id = manifest.effective_sporting_run_id
    # Skip duplicate full SQLite integrity_check here; the authoritative final
    # PRAGMA integrity_check runs below right after journal_mode=DELETE.
    health = inspect_l5_storage(staging_sqlite, integrity="none", verify_blobs=False, run_id=sporting_run_id)
    if health["status"] == "critical":
        reasons = ", ".join(r["code"] for r in health.get("reasons", []))
        fail("corrupt_archive", f"Staged L5 store failed health verification: {reasons}")
    if health["revisions"]["verified_reachable"] != health["revisions"]["total_rows"]:
        fail("orphan_content", "Archive contains unreachable orphan revisions")

    total_branches = len(manifest.branches)
    try:
        with configured_l5_verification_env(), closing(L5Store(staging_sqlite, run_id=sporting_run_id)) as store:
            reachable_digests, _ = collect_reachable_blobs(store, rev_headers, cancel_check=cancel_check)
            reachable_set = set(reachable_digests)
            if reachable_set - present_blobs:
                fail("missing_dependency", "Staged L5 store has missing blob dependencies")
            if present_blobs - reachable_set:
                fail("orphan_content", "Archive contains unreferenced orphan blobs")

            for idx, branch in enumerate(manifest.branches, start=1):
                check_cancelled(cancel_check)
                _verify_one_branch(store, manifest, sporting_run_id, branch)
                report_progress(progress, "verifying_runtime", idx, total_branches)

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


def _verify_one_branch(
    store: L5Store,
    manifest: PortableArchiveManifest,
    sporting_run_id: str,
    branch: Any,
) -> None:
    chain = store.authenticated_lineage(
        sporting_run_id, branch.branch_id, expected_head=(branch.head_revision_id, branch.head_root)
    )
    if len(chain) != branch.revision_count:
        fail("invalid_manifest", f"Branch {branch.branch_id} revision count differs from manifest")
    if manifest.format == COMPACT_SNAPSHOT_FORMAT and (
        len(chain) != 1 or chain[0][2].get("kind") != COMPACT_SNAPSHOT_BASE
    ):
        fail("invalid_manifest", "Compact snapshot archive must contain a single compact snapshot base revision")

    if manifest.payload_schema_version == EMPTY_SCHEMA:
        from beta_engine.experiment_gen2.native_empty import ManualRuntime

        rt = ManualRuntime(store, sporting_run_id, branch.branch_id)
        if rt.head != (branch.head_revision_id, branch.head_root):
            fail("corrupt_archive", f"Manual branch {branch.branch_id} opened at unexpected HEAD")
        return

    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    sporting_branch = chain[0][2].get("sporting_branch_id", manifest.primary_branch_id)
    with closing(
        L5Runtime.open(store, sporting_run_id, sporting_branch, pointer=branch.branch_id, semantic=True)
    ) as rt:
        if rt.pending or rt.head_id != branch.head_revision_id or rt.head_root != branch.head_root:
            fail("corrupt_archive", f"Branch {branch.branch_id} opened at unexpected HEAD")
        verified_head_id, verified_head_root = rt.head_id, rt.head_root
    # closing() releases handles. The local name would still retain the decoded
    # state through audit_checkpoint, even across a cyclic garbage collection.
    del rt, chain
    gc.collect()
    audit_checkpoint(store, sporting_run_id, verified_head_id, verified_head_root)


def verify_and_stage_l5(
    archive_source: Path | bytes,
    staging_sqlite: Path,
    *,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[PortableArchiveManifest, str, int]:
    """Verify every archive byte, reconstruct an isolated L5 DB, and deep-verify it."""
    check_cancelled(cancel_check)
    report_progress(progress, "verifying_archive", 0, 1)
    zf, manifest, archive_digest, size, infos = open_and_parse_manifest(
        archive_source, max_archive_bytes=max_archive_bytes
    )
    entries_by_path = {entry.path: entry for entry in manifest.entries}
    blobs_by_digest = {b.digest: b for b in manifest.blobs}
    if len(blobs_by_digest) != len(manifest.blobs):
        zf.close()
        fail("invalid_manifest", "Archive manifest declares duplicate blob digests")

    try:
        meta_obj = loads_strict(_read_member_checked(zf, infos, entries_by_path, "meta.json", MAX_METADATA_MEMBER_BYTES))
        branches_obj = loads_strict(
            _read_member_checked(zf, infos, entries_by_path, "branches.json", MAX_METADATA_MEMBER_BYTES)
        )
        revisions_raw = _read_member_checked(zf, infos, entries_by_path, "revisions.jsonl", MAX_METADATA_MEMBER_BYTES)
        copy_prov = _validate_meta_and_branches(meta_obj, branches_obj, manifest)
        rev_rows, rev_headers = _parse_revisions(revisions_raw, manifest)

        blob_paths = {p for p in entries_by_path if p.startswith("blobs/")}
        expected_blob_paths = {f"blobs/{b.digest}" for b in manifest.blobs}
        if blob_paths != expected_blob_paths or len(entries_by_path) != 3 + len(manifest.blobs):
            fail("invalid_manifest", "Archive member inventory disagrees with manifest blob index")

        _stage_sqlite_from_zip(
            zf,
            infos,
            entries_by_path,
            manifest,
            rev_rows,
            copy_prov,
            staging_sqlite,
            size,
            progress=progress,
            cancel_check=cancel_check,
        )
    finally:
        zf.close()

    _verify_staged_runtime(
        staging_sqlite,
        manifest,
        rev_headers,
        set(blobs_by_digest),
        progress=progress,
        cancel_check=cancel_check,
    )
    return manifest, archive_digest, size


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
