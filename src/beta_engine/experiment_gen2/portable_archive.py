"""Portable Full Archive export, strict validation, and cold import for Gen II L5.

Self-contained deterministic ZIP container carrying an authenticated L5 Merkle DAG:
- ``meta.json``: authoritative ``l5_meta`` subset (strips regeneratable ``audit_anchor:*``).
- ``branches.json``: all active/archived branch pointers and authenticated branch metadata.
- ``revisions.jsonl``: every reachable Saved revision header (canonical UTF-8 JSON).
- ``blobs/<digest>``: exact compressed ``l5_blobs`` bodies (``ZIP_STORED``; zero recompression
  and zero base64 bloat, streamed per blob to keep RAM bounded).
- ``manifest.json``: closed strict manifest with SHA-256 digests of every member, branch
  summary, Package provenance, and RNG contract.

Working Drafts (``l5_drafts``), locator caches (``l5_index``), audit anchors, and temporary
files are never exported. Export refuses dirty Working Drafts. Import stages into an isolated
SQLite database, verifies every blob digest, runs ``inspect_l5_storage(integrity="full",
verify_blobs=True)``, opens every branch with the real Gen II runtime, and runs
``audit_checkpoint`` before atomic publication.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import stat
import zipfile
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from beta_engine.domain.run_containers import (
    INITIAL_BRANCH_DISPLAY_NAME,
    RUN_DISPLAY_NAME_MAX_LENGTH,
    normalize_run_display_name,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5_storage_health_blobs import inflate_blob
from beta_engine.experiment_gen2.l5_storage_health_types import MANIFEST_KEYS
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import (
    COMPACT_SNAPSHOT_BASE,
    EMPTY_SCHEMA,
    FAX_SETUP_SCHEMA,
    FORMAT_L5,
    HEADER_L5,
    NATIVE_SCHEMA,
    XZ_MAGIC,
    L5Store,
    digest_text,
    is_native_fork_header,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

FULL_ARCHIVE_FORMAT = "gen2_l5_full_archive.v1"
FULL_ARCHIVE_SCOPE = "full_saved_run"
CUSTOM_ARCHIVE_FORMAT = "gen2_l5_custom_archive.v1"
CUSTOM_ARCHIVE_SCOPE = "custom_saved_branches"
COMPACT_SNAPSHOT_FORMAT = "gen2_l5_compact_snapshot.v1"
COMPACT_SNAPSHOT_SCOPE = "compact_saved_branch_snapshot"
MINIMUM_ENGINE = "gen2+portable-archive.v1"
SUPPORTED_FORMATS = frozenset({FULL_ARCHIVE_FORMAT, CUSTOM_ARCHIVE_FORMAT, COMPACT_SNAPSHOT_FORMAT})
FORMAT_TO_SCOPE = {
    FULL_ARCHIVE_FORMAT: FULL_ARCHIVE_SCOPE,
    CUSTOM_ARCHIVE_FORMAT: CUSTOM_ARCHIVE_SCOPE,
    COMPACT_SNAPSHOT_FORMAT: COMPACT_SNAPSHOT_SCOPE,
}
ARCHIVE_MEDIA_TYPE = "application/vnd.squash.gen2-archive+zip"
ARCHIVE_FILENAME = "gen2-full-career-v1.sqg2"
CUSTOM_ARCHIVE_FILENAME = "gen2-custom-career-v1.sqg2"
COMPACT_SNAPSHOT_FILENAME = "gen2-compact-snapshot-v1.sqg2"

IMPORTED_NATIVE_PROFILE_KEY = "imported-native-v1"
IMPORTED_MANUAL_PROFILE_KEY = "imported-manual-v1"

OMITTED_AREAS = (
    "working_drafts",
    "recovery_drafts",
    "locator_index_cache",
    "audit_anchors",
    "caches",
    "temporary_calculations",
    "worker_processes_and_task_controls",
    "global_packages",
)
COMPACT_OMITTED_AREAS = (
    *OMITTED_AREAS,
    "prior_saved_revisions",
    "unselected_branches",
    "restore_checkpoints",
)

# Fixed deterministic ZIP timestamp (2000-01-01 00:00:00) for byte-identical output.
_ZIP_DATE = (2000, 1, 1, 0, 0, 0)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_MAX_METADATA_MEMBER_BYTES = 64 * 1024 * 1024
_MAX_SINGLE_BLOB_BYTES = 256 * 1024 * 1024
_DEFAULT_MAX_ARCHIVE_BYTES = 512 * 1024 * 1024
_MIN_FREE_DISK_FLOOR = 4 * 1024 * 1024  # 4 MiB floor plus archive headroom
_RECEIPTS_APP_ID = 0x47524931  # GRI1
_RECEIPTS_SCHEMA_VERSION = 1
_RECEIPTS_TABLE = """
CREATE TABLE IF NOT EXISTS managed_import_receipt (
    command_id TEXT PRIMARY KEY NOT NULL,
    archive_digest TEXT NOT NULL,
    preview_fingerprint TEXT NOT NULL,
    mode TEXT NOT NULL,
    target_display_name TEXT NOT NULL,
    receipt_json TEXT NOT NULL
)
""".strip()

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")]


class PortableArchiveError(ValueError):
    """Structured error safe to return over HTTP or CLI."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _fail(code: str, message: str) -> None:
    raise PortableArchiveError(code, message)


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            _fail("invalid_json", f"Duplicate JSON key: {key}")
        out[key] = value
    return out


def _loads_strict(raw: bytes | str) -> Any:
    try:
        return json.loads(
            raw,
            object_pairs_hook=_no_dup_pairs,
            parse_constant=lambda val: _fail("invalid_json", f"Nonfinite JSON constant: {val}"),
        )
    except PortableArchiveError:
        raise
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise PortableArchiveError("invalid_json", "Archive contains invalid or truncated JSON") from exc


def _dumps_canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False).encode("utf-8")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> tuple[int, str]:
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            total += len(chunk)
            hasher.update(chunk)
    return total, hasher.hexdigest()


def _sync_path(path: Path, *, directory: bool = False) -> None:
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


def _existing_parent(path: Path) -> Path:
    for candidate in (path, path.parent, *path.parents):
        if candidate.exists():
            return candidate
    return Path.cwd()


def _require_disk_headroom(target_dir: Path, required_bytes: int) -> None:
    anchor = _existing_parent(target_dir)
    try:
        free = shutil.disk_usage(anchor).free
    except OSError as exc:
        raise PortableArchiveError("storage_unavailable", f"Cannot inspect free disk space: {exc}") from exc
    needed = max(_MIN_FREE_DISK_FLOOR, required_bytes)
    if free < needed:
        _fail(
            "storage_full",
            f"Insufficient free disk space ({free} bytes free, {needed} bytes required)",
        )


def _is_disk_full_error(exc: BaseException) -> bool:
    if isinstance(exc, OSError):
        return exc.errno in {getattr(os, "ENOSPC", 28), getattr(os, "EFBIG", 27), getattr(os, "EDQUOT", 122)}
    if isinstance(exc, sqlite3.Error):
        code = getattr(exc, "sqlite_errorcode", None)
        primary = (code & 0xFF) if isinstance(code, int) else None
        text = str(exc).lower()
        return primary in {10, 13} or "disk is full" in text or "disk i/o error" in text or "file too large" in text or "full" in text
    return False


class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ManifestEntry(_Closed):
    path: str = Field(min_length=1, max_length=256)
    size: int = Field(ge=0)
    sha256: Digest


class ManifestBlobEntry(_Closed):
    digest: Digest
    codec: Literal["zlib", "xz"]
    packed_size: int = Field(ge=1)
    packed_sha256: Digest


class ManifestBranchEntry(_Closed):
    branch_id: Identifier
    display_name: str = Field(min_length=1, max_length=256)
    status: Literal["active", "archived"]
    head_revision_id: Identifier
    head_root: Digest
    parent_branch_id: Identifier | None
    from_revision_id: Identifier | None
    role: Literal["included", "selected", "dependency"]
    revision_count: int = Field(ge=1)


class PortableArchiveManifest(_Closed):
    format: Literal[
        "gen2_l5_full_archive.v1",
        "gen2_l5_custom_archive.v1",
        "gen2_l5_compact_snapshot.v1",
    ]
    minimum_engine: str = Field(min_length=1, max_length=128)
    scope: Literal[
        "full_saved_run",
        "custom_saved_branches",
        "compact_saved_branch_snapshot",
    ]
    l5_format: Literal["g2.ledger.l5.v1"]
    run_id: Identifier
    primary_branch_id: Identifier
    viewer_branch_id: Identifier
    display_name: str = Field(min_length=1, max_length=RUN_DISPLAY_NAME_MAX_LENGTH)
    profile_key: str | None = Field(default=None, max_length=128)
    payload_schema_version: str = Field(min_length=1, max_length=128)
    run_calendar: dict[str, Any]
    revision_offset: int | None = Field(default=None, ge=0)
    branches: tuple[ManifestBranchEntry, ...] = Field(min_length=1)
    omitted_branch_ids: tuple[Identifier, ...] = ()
    omitted_areas: tuple[str, ...]
    revision_count: int = Field(ge=1)
    blob_count: int = Field(ge=1)
    package_provenance: dict[str, Any]
    rng_contract: dict[str, Any]
    compact_source: dict[str, Any] | None = None
    entries: tuple[ManifestEntry, ...] = Field(min_length=3)
    blobs: tuple[ManifestBlobEntry, ...] = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class _SourceSnapshot:
    archive_format: Literal[
        "gen2_l5_full_archive.v1",
        "gen2_l5_custom_archive.v1",
        "gen2_l5_compact_snapshot.v1",
    ]
    archive_scope: Literal[
        "full_saved_run",
        "custom_saved_branches",
        "compact_saved_branch_snapshot",
    ]
    run_id: str
    primary_branch_id: str
    viewer_branch_id: str
    display_name: str
    profile_key: str | None
    payload_schema_version: str
    run_calendar: dict[str, Any]
    revision_offset: int | None
    branches: tuple[ManifestBranchEntry, ...]
    omitted_branch_ids: tuple[str, ...]
    omitted_areas: tuple[str, ...]
    revisions: tuple[tuple[str, str, int, str, str], ...]  # (rid, bid, seq, root, header_text)
    blob_digests: tuple[str, ...]
    package_provenance: dict[str, Any]
    rng_contract: dict[str, Any]
    source_heads: dict[str, tuple[str, str]]
    compact_source: dict[str, Any] | None = None


def _extract_branch_info(
    store: L5Store,
    run_id: str,
    primary_branch: str,
    branch_id: str,
    chain: list[tuple[str, str, dict[str, Any]]],
    *,
    role: Literal["included", "selected", "dependency"] = "included",
) -> ManifestBranchEntry:
    head_rid, head_root, head_header = chain[0]
    status: Literal["active", "archived"] = "active"
    if head_header.get("change_summary", {}).get("branch_status") == "archived":
        status = "archived"
    if branch_id == primary_branch:
        display_name = INITIAL_BRANCH_DISPLAY_NAME
        parent_branch = None
        from_revision = None
    else:
        origin = next(
            (h for _, _, h in reversed(chain) if h["branch_id"] == branch_id and h["kind"] == "g2_ledger_fork"),
            None,
        )
        if origin is None:
            _fail("invalid_source_lineage", f"Branch {branch_id} is missing its authenticated fork origin")
        change = origin.get("change_summary") or {}
        raw_name = change.get("display_name") or branch_id
        display_name = str(raw_name).strip() or branch_id
        parent_branch = (origin.get("fork") or {}).get("source_pointer")
        from_revision = origin.get("parent_revision_id")
        receipt = change.get("managed_fork_receipt") or change.get("manual_fork_receipt")
        if isinstance(receipt, dict) and receipt.get("reviewed_pointer"):
            parent_branch = receipt["reviewed_pointer"]
    return ManifestBranchEntry(
        branch_id=branch_id,
        display_name=display_name,
        status=status,
        head_revision_id=head_rid,
        head_root=head_root,
        parent_branch_id=parent_branch,
        from_revision_id=from_revision,
        role=role,
        revision_count=len(chain),
    )


def _collect_reachable_blobs(store: L5Store, headers: list[dict[str, Any]]) -> tuple[str, ...]:
    """Walk the exact authenticated Merkle DAG reachable from ``headers``."""
    direct: set[str] = set()
    summaries: set[str] = set()
    manifests: set[str] = set()
    for header in headers:
        summary = header.get("summary")
        if isinstance(summary, str):
            direct.add(summary)
            summaries.add(summary)
        components = header.get("components")
        if isinstance(components, dict):
            for key, digest in components.items():
                if isinstance(digest, str):
                    direct.add(digest)
                    if key in MANIFEST_KEYS:
                        manifests.add(digest)
        top = header.get("top")
        if isinstance(top, dict):
            for digest in top.values():
                if isinstance(digest, str):
                    direct.add(digest)
        steps = header.get("steps")
        if isinstance(steps, list):
            for digest in steps:
                if isinstance(digest, str):
                    direct.add(digest)

    referenced = set(direct)
    parsed_pages: dict[str, dict[str, Any]] = {}
    parsed_segments: dict[str, dict[str, Any]] = {}

    for header in headers:
        components = header.get("components")
        if isinstance(components, dict) and isinstance(components.get("manual_standalone"), str):
            manual_state = store.get_json(components["manual_standalone"])
            if isinstance(manual_state, dict) and isinstance(manual_state.get("match_refs"), list):
                for item in manual_state["match_refs"]:
                    if isinstance(item, dict) and isinstance(item.get("digest"), str):
                        referenced.add(item["digest"])

    for manifest_digest in sorted(manifests):
        manifest = store.get_json(manifest_digest)
        for key in ("root_tour", "root_cp"):
            val = manifest.get(key)
            if isinstance(val, str):
                referenced.add(val)
        seqs = manifest.get("seqs")
        if isinstance(seqs, dict):
            for part in seqs.values():
                if isinstance(part, dict) and isinstance(part.get("window"), list):
                    for d in part["window"]:
                        if isinstance(d, str):
                            referenced.add(d)

    for summary_digest in sorted(summaries):
        summary = store.get_json(summary_digest)
        # Manual runs store their initial empty state digest in summary["state"].
        state_digest = summary.get("state")
        if isinstance(state_digest, str) and _HEX64.fullmatch(state_digest) and store.has_blob(state_digest):
            referenced.add(state_digest)
        closed = summary.get("closed")
        if not isinstance(closed, dict):
            continue
        for seq_name, seq_data in closed.items():
            if not isinstance(seq_data, dict):
                _fail("invalid_closed_sequence", f"Closed sequence {seq_name} is malformed")
            seg_digests: list[str] = []
            for page_digest in seq_data.get("pages", []):
                if not isinstance(page_digest, str):
                    _fail("invalid_closed_sequence", f"Closed sequence {seq_name} has invalid page digest")
                referenced.add(page_digest)
                page = parsed_pages.get(page_digest)
                if page is None:
                    page = store.get_json(page_digest)
                    if (page.get("kind"), page.get("seq")) != ("g2.l5.page.v1", seq_name):
                        _fail("invalid_closed_sequence", f"Closed page {page_digest[:12]} has foreign kind/seq")
                    parsed_pages[page_digest] = page
                for seg_digest in page.get("segments", []):
                    if not isinstance(seg_digest, str):
                        _fail("invalid_closed_sequence", f"Closed page {page_digest[:12]} has invalid segment digest")
                    referenced.add(seg_digest)
                    seg_digests.append(seg_digest)
            for seg_digest in seq_data.get("tail", []):
                if not isinstance(seg_digest, str):
                    _fail("invalid_closed_sequence", f"Closed tail for {seq_name} has invalid segment digest")
                referenced.add(seg_digest)
                seg_digests.append(seg_digest)
            for seg_digest in seg_digests:
                seg = parsed_segments.get(seg_digest)
                if seg is None:
                    seg = store.get_json(seg_digest)
                    if (seg.get("kind"), seg.get("seq")) != ("g2.l5.segment.v1", seq_name):
                        _fail("invalid_closed_sequence", f"Closed segment {seg_digest[:12]} has foreign kind/seq")
                    parsed_segments[seg_digest] = seg
                for elem_digest in seg.get("elements", []):
                    if isinstance(elem_digest, str):
                        referenced.add(elem_digest)

    return tuple(sorted(referenced))


def _extract_provenance_and_rng(
    store: L5Store,
    root_header: dict[str, Any],
    head_header: dict[str, Any],
) -> tuple[str, str, dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Return (display_name, viewer_branch_id, run_calendar, package_provenance, rng_contract)."""
    schema = head_header.get("payload_schema_version")
    if schema == EMPTY_SCHEMA:
        origin = root_header["change_summary"]["native_manual_origin"]
        return (
            origin["display_name"],
            origin["viewer_branch_id"],
            origin["time_frame"],
            {"packages": [], "entity_count": 0, "unresolved_references": []},
            {"mode": "manual_exhibition", "schema_version": EMPTY_SCHEMA},
        )

    top = head_header.get("top") or {}
    run_meta = store.get_json(top["run"]) if "run" in top else {}
    display_name = run_meta.get("display_name")
    viewer_branch_id = run_meta.get("viewer_branch_id") or root_header["branch_id"]
    run_calendar = run_meta.get("run_calendar") or {}

    summary = store.get_json(head_header["summary"])
    facts = summary.get("facts") or {}
    native_origin = facts.get("native_creation")

    if not display_name and isinstance(native_origin, dict):
        display_name = native_origin.get("display_name")
    if not run_calendar and isinstance(native_origin, dict):
        run_calendar = native_origin.get("calendar") or {}
    if not display_name:
        display_name = head_header["run_id"]

    pkg_provenance: dict[str, Any] = {"packages": [], "entity_count": 0, "unresolved_references": []}
    components = head_header.get("components") or {}
    if "run_package_state" in components:
        pkg_comp = store.get_json(components["run_package_state"])
        state = pkg_comp.get("state") if isinstance(pkg_comp, dict) else {}
        versions = state.get("package_versions") or []
        entities = state.get("entities") or []
        available = {(e.get("source_package_id"), e.get("source_entity_id")) for e in entities if isinstance(e, dict)}
        unresolved = []
        for entity in entities:
            if not isinstance(entity, dict):
                continue
            for ref in entity.get("references") or []:
                if isinstance(ref, dict) and (ref.get("source_package_id"), ref.get("source_entity_id")) not in available:
                    unresolved.append({"run_local_id": entity.get("run_local_id"), "reference": ref})
        pkg_provenance = {
            "fingerprint": pkg_comp.get("fingerprint"),
            "packages": [
                {
                    "package_id": v.get("package_id"),
                    "package_type": v.get("package_type"),
                    "source_version": v.get("source_version"),
                    "source_fingerprint": v.get("source_fingerprint"),
                    "explicit_scope": list(v.get("document_explicit_scope") or ()),
                }
                for v in versions
                if isinstance(v, dict)
            ],
            "entity_count": len(entities),
            "unresolved_references": unresolved,
        }

    rng_contract: dict[str, Any] = {"payload_schema_version": schema}
    if isinstance(native_origin, dict) and isinstance(native_origin.get("command"), dict):
        cmd = native_origin["command"]
        rng_contract.update(
            {
                "bootstrap_seed": (cmd.get("generation") or {}).get("seed"),
                "world_package_id": (cmd.get("generation") or {}).get("world_package_id"),
                "target_pool_size": (cmd.get("generation") or {}).get("target_pool_size"),
                "weekly_rng": cmd.get("weekly_rng"),
                "entry_result_format": cmd.get("entry_result_format"),
                "lifecycle_policy": cmd.get("lifecycle_policy"),
                "initialization_policy": cmd.get("initialization_policy"),
            }
        )
    elif "initial_world" in components:
        world_comp = store.get_json(components["initial_world"])
        wstate = world_comp.get("state") if isinstance(world_comp, dict) else {}
        rng_contract.update(
            {
                "bootstrap_seed": wstate.get("bootstrap_seed"),
                "world_package_id": wstate.get("world_package_id"),
                "weekly_rng": wstate.get("weekly_rng"),
                "entry_result_format": wstate.get("entry_result_format"),
                "lifecycle_policy": wstate.get("lifecycle_policy"),
            }
        )

    return str(display_name), str(viewer_branch_id), run_calendar, pkg_provenance, rng_contract


def _collect_full_snapshot(
    source_path: Path,
    *,
    display_name_override: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> _SourceSnapshot:
    if has_live_unsaved_draft:
        _fail("unsaved_changes", "Save or discard unsaved Working Draft changes before exporting")
    resolved = Path(source_path).resolve(strict=True)
    st = os.stat(resolved)
    identity = (st.st_dev, st.st_ino)

    # Read run_id & meta strictly read-only first.
    with closing(sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True, isolation_level=None)) as probe:
        probe.execute("BEGIN")
        try:
            meta = dict(probe.execute("SELECT key, value FROM l5_meta").fetchall())
        except sqlite3.DatabaseError as exc:
            raise PortableArchiveError("invalid_source_store", "Source database is not a valid Gen II L5 store") from exc
    if meta.get("format") != FORMAT_L5 or not meta.get("run_id"):
        _fail("invalid_source_store", "Source database is not a valid Gen II L5 store")
    run_id = meta["run_id"]

    with closing(L5Store.inspection_reader(str(resolved), run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            draft_count = store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0]
            if draft_count > 0:
                _fail("unsaved_changes", "Save or discard unsaved Working Draft changes before exporting")

            meta_rows = dict(store.db.execute("SELECT key, value FROM l5_meta").fetchall())
            revision_offset = int(meta_rows["revision_offset"]) if "revision_offset" in meta_rows else None

            branch_rows = store.db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
            ).fetchall()
            if not branch_rows:
                _fail("invalid_source_store", "Source Gen II store has no Saved branches")

            chains: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}
            root_branches: set[str] = set()
            root_header: dict[str, Any] | None = None
            for branch_id, head_rid, head_root in branch_rows:
                try:
                    chain = store.authenticated_lineage(run_id, branch_id, expected_head=(head_rid, head_root))
                except (G2IntegrityError, G2ConflictError, ValueError) as exc:
                    raise PortableArchiveError("invalid_source_lineage", str(exc)) from exc
                for _, _, header in chain:
                    if is_native_fork_header(header) or header.get("payload_schema_version") == FAX_SETUP_SCHEMA:
                        _fail(
                            "unsupported_source_schema",
                            f"Schema {header.get('payload_schema_version')!r} is not supported by portable archive v1",
                        )
                chains[branch_id] = chain
                root_header = chain[-1][2]
                root_branches.add(root_header["branch_id"])

            if len(root_branches) != 1 or root_header is None:
                _fail("invalid_source_lineage", "Source branches do not share a single authenticated root")
            primary_branch = next(iter(root_branches))
            if primary_branch not in chains:
                _fail("invalid_source_lineage", "Primary opening branch is missing from l5_branches")

            branch_entries = tuple(
                _extract_branch_info(store, run_id, primary_branch, bid, chains[bid], role="included")
                for bid, _, _ in branch_rows
            )

            # Deduplicate shared ancestry revisions across branches, canonical order.
            unique_revs: dict[str, tuple[str, str, int, str, str]] = {}
            all_headers: list[dict[str, Any]] = []
            for chain in chains.values():
                for rid, root, header in chain:
                    if rid in unique_revs:
                        continue
                    header_text = u_text(header)
                    if digest_text(header_text) != root:
                        _fail("invalid_source_lineage", f"Revision {rid} root mismatch")
                    unique_revs[rid] = (rid, header["branch_id"], header["sequence"], root, header_text)
                    all_headers.append(header)

            ordered_revs = tuple(sorted(unique_revs.values(), key=lambda row: (row[1], row[2], row[0])))
            blob_digests = _collect_reachable_blobs(store, all_headers)

            # Verify every reachable blob exists & authenticates before exporting.
            for digest in blob_digests:
                row = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
                if row is None:
                    _fail("missing_dependency", f"Reachable blob {digest[:12]} is missing from source store")
                _, _, err = inflate_blob(digest, row[0])
                if err is not None:
                    _fail("corrupt_source_blob", f"Source blob {digest[:12]} failed verification: {err}")

            primary_head = chains[primary_branch][0][2]
            inferred_name, viewer_branch, run_calendar, pkg_prov, rng_contract = _extract_provenance_and_rng(
                store, root_header, primary_head
            )
            display_name = normalize_run_display_name(display_name_override or inferred_name)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")

    return _SourceSnapshot(
        archive_format=FULL_ARCHIVE_FORMAT,
        archive_scope=FULL_ARCHIVE_SCOPE,
        run_id=run_id,
        primary_branch_id=primary_branch,
        viewer_branch_id=viewer_branch,
        display_name=display_name,
        profile_key=profile_key,
        payload_schema_version=primary_head["payload_schema_version"],
        run_calendar=run_calendar,
        revision_offset=revision_offset,
        branches=branch_entries,
        omitted_branch_ids=(),
        omitted_areas=OMITTED_AREAS,
        revisions=ordered_revs,
        blob_digests=blob_digests,
        package_provenance=pkg_prov,
        rng_contract=rng_contract,
        source_heads={bid: (hrid, hroot) for bid, hrid, hroot in branch_rows},
    )


def _open_verified_source_chains(
    source_path: Path,
    *,
    has_live_unsaved_draft: bool = False,
) -> tuple[
    Path,
    tuple[int, int],
    str,
    int | None,
    list[tuple[str, str, str]],
    dict[str, list[tuple[str, str, dict[str, Any]]]],
    str,
    dict[str, Any],
]:
    """Read and authenticate all source branches under a single read-only snapshot."""
    if has_live_unsaved_draft:
        _fail("unsaved_changes", "Save or discard unsaved Working Draft changes before exporting")
    resolved = Path(source_path).resolve(strict=True)
    st = os.stat(resolved)
    identity = (st.st_dev, st.st_ino)

    with closing(sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True, isolation_level=None)) as probe:
        probe.execute("BEGIN")
        try:
            meta = dict(probe.execute("SELECT key, value FROM l5_meta").fetchall())
        except sqlite3.DatabaseError as exc:
            raise PortableArchiveError("invalid_source_store", "Source database is not a valid Gen II L5 store") from exc
    if meta.get("format") != FORMAT_L5 or not meta.get("run_id"):
        _fail("invalid_source_store", "Source database is not a valid Gen II L5 store")
    run_id = meta["run_id"]

    with closing(L5Store.inspection_reader(str(resolved), run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            if store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] > 0:
                _fail("unsaved_changes", "Save or discard unsaved Working Draft changes before exporting")
            meta_rows = dict(store.db.execute("SELECT key, value FROM l5_meta").fetchall())
            revision_offset = int(meta_rows["revision_offset"]) if "revision_offset" in meta_rows else None
            branch_rows = store.db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
            ).fetchall()
            if not branch_rows:
                _fail("invalid_source_store", "Source Gen II store has no Saved branches")

            chains: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}
            root_branches: set[str] = set()
            root_header: dict[str, Any] | None = None
            for branch_id, head_rid, head_root in branch_rows:
                try:
                    chain = store.authenticated_lineage(run_id, branch_id, expected_head=(head_rid, head_root))
                except (G2IntegrityError, G2ConflictError, ValueError) as exc:
                    raise PortableArchiveError("invalid_source_lineage", str(exc)) from exc
                for _, _, header in chain:
                    if is_native_fork_header(header) or header.get("payload_schema_version") == FAX_SETUP_SCHEMA:
                        _fail(
                            "unsupported_source_schema",
                            f"Schema {header.get('payload_schema_version')!r} is not supported by portable archive v1",
                        )
                chains[branch_id] = chain
                root_header = chain[-1][2]
                root_branches.add(root_header["branch_id"])

            if len(root_branches) != 1 or root_header is None:
                _fail("invalid_source_lineage", "Source branches do not share a single authenticated root")
            primary_branch = next(iter(root_branches))
            if primary_branch not in chains:
                _fail("invalid_source_lineage", "Primary opening branch is missing from l5_branches")
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")
    return resolved, identity, run_id, revision_offset, branch_rows, chains, primary_branch, root_header


def _collect_custom_snapshot(
    source_path: Path,
    selected_branch_ids: Sequence[str],
    *,
    display_name_override: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> _SourceSnapshot:
    """Collect selected branches plus transitive shared history & mandatory branch dependencies."""
    if not selected_branch_ids:
        _fail("invalid_branch_selection", "Custom export requires at least one selected branch")
    selected_list = [str(bid) for bid in selected_branch_ids]
    if len(set(selected_list)) != len(selected_list):
        _fail("invalid_branch_selection", "Custom export branch selection contains duplicate branch_ids")

    resolved, identity, run_id, revision_offset, branch_rows, chains, primary_branch, root_header = (
        _open_verified_source_chains(source_path, has_live_unsaved_draft=has_live_unsaved_draft)
    )
    available_branches = {bid for bid, _, _ in branch_rows}
    unknown = sorted(set(selected_list) - available_branches)
    if unknown:
        _fail("unknown_branch_id", f"Selected branch_ids do not exist in this Run: {', '.join(unknown)}")
    selected_set = set(selected_list)

    # Map each branch -> index of its highest required revision in chains[bid] (0 = full HEAD, larger = older).
    # Selected branches always start at index 0 (their full current Saved HEAD).
    required_index: dict[str, int] = {bid: 0 for bid in selected_set}
    queue = list(selected_set)

    def require_branch_at(bid: str, target_rid: str | None = None) -> None:
        if bid not in chains:
            _fail("missing_dependency", f"Required dependency branch {bid!r} is missing from source store")
        chain = chains[bid]
        if target_rid is None:
            # Need the branch to exist in l5_branches at its minimal fork/root revision.
            idx = next((i for i, (_, _, h) in enumerate(chain) if h["branch_id"] == bid and h["sequence"] == 1), 0)
        else:
            idx = next((i for i, (rid, _, _) in enumerate(chain) if rid == target_rid), None)
            if idx is None:
                _fail("missing_dependency", f"Dependency revision {target_rid!r} not found on branch {bid!r}")
        prev = required_index.get(bid)
        if prev is None or idx < prev:
            required_index[bid] = idx
            queue.append(bid)

    while queue:
        cur_bid = queue.pop()
        cur_chain = chains[cur_bid][required_index[cur_bid] :]
        for rid, _root, header in cur_chain:
            owner = header["branch_id"]
            if owner != cur_bid:
                require_branch_at(owner, rid)
            if header["kind"] == "g2_ledger_fork":
                fork_meta = header.get("fork") or {}
                src_ptr = fork_meta.get("source_pointer")
                if isinstance(src_ptr, str) and src_ptr:
                    require_branch_at(src_ptr, header.get("parent_revision_id"))
                change = header.get("change_summary") or {}
                m_receipt = change.get("managed_fork_receipt")
                if isinstance(m_receipt, dict) and isinstance(m_receipt.get("reviewed_pointer"), str):
                    rev_ptr = m_receipt["reviewed_pointer"]
                    # Reviewed branch must exist in l5_branches and still reach parent_revision_id.
                    parent_rid = header.get("parent_revision_id")
                    if any(r == parent_rid for r, _, _ in chains[rev_ptr]):
                        require_branch_at(rev_ptr, None)
                man_receipt = change.get("manual_fork_receipt")
                if isinstance(man_receipt, dict) and isinstance(man_receipt.get("reviewed_pointer"), str):
                    rev_ptr = man_receipt["reviewed_pointer"]
                    src_head = man_receipt.get("source_head")
                    src_head_rid = src_head[0] if isinstance(src_head, list) and src_head else None
                    require_branch_at(rev_ptr, src_head_rid)

    # Always ensure primary_branch is present as root dependency at least at its genesis revision.
    if primary_branch not in required_index:
        require_branch_at(primary_branch, chains[primary_branch][-1][0])

    included_chains: dict[str, list[tuple[str, str, dict[str, Any]]]] = {
        bid: chains[bid][idx:] for bid, idx in sorted(required_index.items())
    }
    omitted_branches = tuple(sorted(available_branches - set(included_chains)))

    with closing(L5Store.inspection_reader(str(resolved), run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            branch_entries = tuple(
                _extract_branch_info(
                    store,
                    run_id,
                    primary_branch,
                    bid,
                    included_chains[bid],
                    role="selected" if bid in selected_set else "dependency",
                )
                for bid in sorted(included_chains)
            )

            unique_revs: dict[str, tuple[str, str, int, str, str]] = {}
            all_headers: list[dict[str, Any]] = []
            for chain in included_chains.values():
                for rid, root, header in chain:
                    if rid in unique_revs:
                        continue
                    header_text = u_text(header)
                    if digest_text(header_text) != root:
                        _fail("invalid_source_lineage", f"Revision {rid} root mismatch")
                    unique_revs[rid] = (rid, header["branch_id"], header["sequence"], root, header_text)
                    all_headers.append(header)

            ordered_revs = tuple(sorted(unique_revs.values(), key=lambda row: (row[1], row[2], row[0])))
            blob_digests = _collect_reachable_blobs(store, all_headers)
            for digest in blob_digests:
                row = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
                if row is None:
                    _fail("missing_dependency", f"Reachable blob {digest[:12]} is missing from source store")
                _, _, err = inflate_blob(digest, row[0])
                if err is not None:
                    _fail("corrupt_source_blob", f"Source blob {digest[:12]} failed verification: {err}")

            rep_head = included_chains[primary_branch][0][2]
            inferred_name, viewer_branch, run_calendar, pkg_prov, rng_contract = _extract_provenance_and_rng(
                store, root_header, rep_head
            )
            if viewer_branch not in included_chains:
                viewer_branch = primary_branch if primary_branch in selected_set else min(selected_set)
            display_name = normalize_run_display_name(display_name_override or inferred_name)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")

    omitted_areas = (*OMITTED_AREAS, "unselected_branches") if omitted_branches else OMITTED_AREAS
    return _SourceSnapshot(
        archive_format=CUSTOM_ARCHIVE_FORMAT,
        archive_scope=CUSTOM_ARCHIVE_SCOPE,
        run_id=run_id,
        primary_branch_id=primary_branch,
        viewer_branch_id=viewer_branch,
        display_name=display_name,
        profile_key=profile_key,
        payload_schema_version=rep_head["payload_schema_version"],
        run_calendar=run_calendar,
        revision_offset=revision_offset,
        branches=branch_entries,
        omitted_branch_ids=omitted_branches,
        omitted_areas=omitted_areas,
        revisions=ordered_revs,
        blob_digests=blob_digests,
        package_provenance=pkg_prov,
        rng_contract=rng_contract,
        source_heads={bid: (hrid, hroot) for bid, hrid, hroot in branch_rows},
    )


def _collect_compact_snapshot(
    source_path: Path,
    *,
    branch_id: str | None = None,
    display_name_override: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> _SourceSnapshot:
    """Collect a continuable Compact Snapshot of one branch's current Saved HEAD only."""
    resolved, identity, run_id, existing_offset, branch_rows, chains, primary_branch, root_header = (
        _open_verified_source_chains(source_path, has_live_unsaved_draft=has_live_unsaved_draft)
    )
    target_branch = primary_branch if branch_id is None else str(branch_id)
    if target_branch not in chains:
        _fail("unknown_branch_id", f"Target branch {target_branch!r} does not exist in this Run")

    chain = chains[target_branch]
    head_rid, head_root, head_header = chain[0]
    schema = head_header.get("payload_schema_version")
    if schema != NATIVE_SCHEMA:
        _fail(
            "compact_snapshot_unsupported_schema",
            f"Compact snapshot requires native Tour schema {NATIVE_SCHEMA!r} (got {schema!r}); "
            "use Full or Custom archive for manual/exhibition Runs",
        )

    with closing(L5Store.inspection_reader(str(resolved), run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            summary = store.get_json(head_header["summary"])
            facts = summary.get("facts") if isinstance(summary, dict) else None
            native_origin = facts.get("native_creation") if isinstance(facts, dict) else None
            if not isinstance(native_origin, dict) or "migrated_from" in facts:
                _fail("compact_snapshot_unsupported_schema", "Source branch lacks authenticated native_creation facts")

            orig_branch_info = _extract_branch_info(store, run_id, primary_branch, target_branch, chain, role="selected")
            compact_rev_id = (
                "compact-base-"
                + digest_text(
                    u_text(
                        {
                            "source_branch_id": target_branch,
                            "source_revision_id": head_rid,
                            "source_root": head_root,
                        }
                    )
                )[:32]
            )
            compact_origin = {
                "schema_version": "gen2_l5_compact_snapshot_origin.v1",
                "source_branch_id": target_branch,
                "source_revision_id": head_rid,
                "source_root": head_root,
                "source_sequence": head_header["sequence"],
                "original_root_revision_id": root_header["revision_id"],
                "original_root_kind": root_header["kind"],
                "native_creation": native_origin,
            }
            compact_header = {
                "format": HEADER_L5,
                "payload_schema_version": NATIVE_SCHEMA,
                "run_id": run_id,
                "branch_id": target_branch,
                "sporting_branch_id": head_header["sporting_branch_id"],
                "revision_id": compact_rev_id,
                "sequence": 1,
                "parent_revision_id": None,
                "parent_root": None,
                "kind": COMPACT_SNAPSHOT_BASE,
                "top": head_header["top"],
                "components": head_header["components"],
                "summary": head_header["summary"],
                "steps": [],
                "change_summary": {
                    "kind": COMPACT_SNAPSHOT_BASE,
                    "compact_snapshot_origin": compact_origin,
                },
                "tour_fingerprint": head_header["tour_fingerprint"],
                "checkpoint_fingerprint": head_header["checkpoint_fingerprint"],
            }
            compact_header_text = u_text(compact_header)
            compact_root = digest_text(compact_header_text)

            blob_digests = _collect_reachable_blobs(store, [compact_header])
            for digest in blob_digests:
                row = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
                if row is None:
                    _fail("missing_dependency", f"Reachable blob {digest[:12]} is missing from source store")
                _, _, err = inflate_blob(digest, row[0])
                if err is not None:
                    _fail("corrupt_source_blob", f"Source blob {digest[:12]} failed verification: {err}")

            inferred_name, _viewer, run_calendar, pkg_prov, rng_contract = _extract_provenance_and_rng(
                store, root_header, head_header
            )
            display_name = normalize_run_display_name(display_name_override or inferred_name)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")

    dropped_branches = tuple(sorted(bid for bid, _, _ in branch_rows if bid != target_branch))
    dropped_revisions = max(0, len(chain) - 1)
    compact_offset = (existing_offset or 0) + dropped_revisions
    compact_branch_entry = ManifestBranchEntry(
        branch_id=target_branch,
        display_name=orig_branch_info.display_name,
        status=orig_branch_info.status,
        head_revision_id=compact_rev_id,
        head_root=compact_root,
        parent_branch_id=None,
        from_revision_id=None,
        role="selected",
        revision_count=1,
    )
    compact_source = {
        "source_branch_id": target_branch,
        "source_revision_id": head_rid,
        "source_root": head_root,
        "source_sequence": head_header["sequence"],
        "dropped_revision_count": dropped_revisions,
        "dropped_branch_ids": list(dropped_branches),
        "includes_prior_saved_revisions": False,
    }
    return _SourceSnapshot(
        archive_format=COMPACT_SNAPSHOT_FORMAT,
        archive_scope=COMPACT_SNAPSHOT_SCOPE,
        run_id=run_id,
        primary_branch_id=target_branch,
        viewer_branch_id=target_branch,
        display_name=display_name,
        profile_key=profile_key,
        payload_schema_version=NATIVE_SCHEMA,
        run_calendar=run_calendar,
        revision_offset=compact_offset,
        branches=(compact_branch_entry,),
        omitted_branch_ids=dropped_branches,
        omitted_areas=COMPACT_OMITTED_AREAS,
        revisions=((compact_rev_id, target_branch, 1, compact_root, compact_header_text),),
        blob_digests=blob_digests,
        package_provenance=pkg_prov,
        rng_contract=rng_contract,
        source_heads={bid: (hrid, hroot) for bid, hrid, hroot in branch_rows},
        compact_source=compact_source,
    )


def _write_zip_member(
    zf: zipfile.ZipFile,
    path: str,
    data: bytes,
    *,
    compress_type: int,
) -> ManifestEntry:
    info = zipfile.ZipInfo(filename=path, date_time=_ZIP_DATE)
    info.compress_type = compress_type
    info.external_attr = 0o100644 << 16
    zf.writestr(info, data, compress_type=compress_type)
    return ManifestEntry(path=path, size=len(data), sha256=_sha256_bytes(data))


def _write_archive_stream(
    source_path: Path,
    snapshot: _SourceSnapshot,
    dest_file: Path | io.BytesIO,
) -> PortableArchiveManifest:
    """Stream deterministic ZIP directly from read-only source L5 store."""
    resolved = Path(source_path).resolve(strict=True)
    st = os.stat(resolved)
    identity = (st.st_dev, st.st_ino)

    meta_payload: dict[str, Any] = {"format": FORMAT_L5, "run_id": snapshot.run_id}
    if snapshot.revision_offset is not None:
        meta_payload["revision_offset"] = snapshot.revision_offset
    meta_bytes = _dumps_canonical(meta_payload)
    branches_bytes = _dumps_canonical([b.model_dump(mode="json") for b in snapshot.branches])

    rev_lines = io.BytesIO()
    for rid, bid, seq, root, header_text in snapshot.revisions:
        rev_lines.write(
            _dumps_canonical(
                {
                    "revision_id": rid,
                    "branch_id": bid,
                    "sequence": seq,
                    "root": root,
                    "header": header_text,
                }
            )
        )
        rev_lines.write(b"\n")
    revisions_bytes = rev_lines.getvalue()

    entries: list[ManifestEntry] = []
    blob_entries: list[ManifestBlobEntry] = []

    with closing(L5Store.inspection_reader(str(resolved), snapshot.run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            # Verify source HEADs did not move between snapshot and stream.
            current_heads = {
                bid: (hrid, hroot)
                for bid, hrid, hroot in store.db.execute(
                    "SELECT branch_id, head_revision_id, head_root FROM l5_branches"
                ).fetchall()
            }
            if current_heads != snapshot.source_heads:
                _fail("stale_export_preview", "Saved branch HEADs changed during export")
            if store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] > 0:
                _fail("unsaved_changes", "Unsaved Working Draft appeared during export")

            with zipfile.ZipFile(dest_file, mode="w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
                entries.append(_write_zip_member(zf, "meta.json", meta_bytes, compress_type=zipfile.ZIP_DEFLATED))
                entries.append(
                    _write_zip_member(zf, "branches.json", branches_bytes, compress_type=zipfile.ZIP_DEFLATED)
                )
                entries.append(
                    _write_zip_member(zf, "revisions.jsonl", revisions_bytes, compress_type=zipfile.ZIP_DEFLATED)
                )

                # Stream compressed blob bodies one chunk at a time using ZIP_STORED (zero recompression).
                for i in range(0, len(snapshot.blob_digests), 256):
                    chunk = snapshot.blob_digests[i : i + 256]
                    marks = ",".join("?" * len(chunk))
                    rows = dict(
                        store.db.execute(
                            f"SELECT digest, body FROM l5_blobs WHERE digest IN ({marks})",
                            chunk,
                        ).fetchall()
                    )
                    for digest in chunk:
                        body = rows.get(digest)
                        if body is None:
                            _fail("missing_dependency", f"Blob {digest[:12]} disappeared during export")
                        raw_body = bytes(body)
                        codec: Literal["zlib", "xz"] = "xz" if raw_body[:6] == XZ_MAGIC else "zlib"
                        member_path = f"blobs/{digest}"
                        entry = _write_zip_member(zf, member_path, raw_body, compress_type=zipfile.ZIP_STORED)
                        entries.append(entry)
                        blob_entries.append(
                            ManifestBlobEntry(
                                digest=digest,
                                codec=codec,
                                packed_size=entry.size,
                                packed_sha256=entry.sha256,
                            )
                        )

                manifest = PortableArchiveManifest(
                    format=snapshot.archive_format,
                    minimum_engine=MINIMUM_ENGINE,
                    scope=snapshot.archive_scope,
                    l5_format=FORMAT_L5,
                    run_id=snapshot.run_id,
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
                    entries=tuple(entries),
                    blobs=tuple(blob_entries),
                )
                manifest_bytes = _dumps_canonical(manifest.model_dump(mode="json"))
                _write_zip_member(zf, "manifest.json", manifest_bytes, compress_type=zipfile.ZIP_DEFLATED)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")

    return manifest


def _preview_dict(manifest: PortableArchiveManifest, *, archive_digest: str, archive_size_bytes: int) -> dict[str, Any]:
    return {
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
            "independent_copy_new_run_id": False,
        },
    }


def _preview_from_snapshot(source_path: Path, snapshot: _SourceSnapshot) -> dict[str, Any]:
    with TemporaryDirectory(prefix="squash-gen2-export-preview-") as temp:
        candidate = Path(temp) / "preview.sqg2"
        manifest = _write_archive_stream(source_path, snapshot, candidate)
        size, archive_digest = _sha256_file(candidate)
    return _preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size)


def _export_from_snapshot(
    source_path: Path,
    snapshot: _SourceSnapshot,
    destination: Path | None,
    *,
    expected_branch_heads: dict[str, list[str] | tuple[str, str]],
    expected_archive_digest: str,
) -> tuple[dict[str, Any], bytes | None]:
    actual_heads = {b.branch_id: [b.head_revision_id, b.head_root] for b in snapshot.branches}
    normalized_expected = {k: list(v) for k, v in expected_branch_heads.items()}
    if actual_heads != normalized_expected:
        _fail("stale_export_preview", "Saved branch HEADs changed since export preview; review again")

    if destination is not None:
        dest = Path(destination).absolute()
        if dest.exists() or dest.is_symlink():
            _fail("destination_exists", f"Export destination already exists: {dest.name}")
        source_size = Path(source_path).stat().st_size
        _require_disk_headroom(dest.parent, source_size + _MIN_FREE_DISK_FLOOR)
        with TemporaryDirectory(prefix=".gen2-export-", dir=dest.parent) as temp:
            staged = Path(temp) / "archive.sqg2"
            try:
                manifest = _write_archive_stream(source_path, snapshot, staged)
                size, archive_digest = _sha256_file(staged)
            except BaseException as exc:
                if _is_disk_full_error(exc):
                    raise PortableArchiveError("storage_full", "Insufficient disk space while writing archive") from exc
                raise
            if archive_digest != expected_archive_digest:
                _fail("stale_export_preview", "Archive content changed since export preview; review again")
            _sync_path(staged)
            os.replace(staged, dest)
            _sync_path(dest.parent, directory=True)
        return _preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size), None

    buffer = io.BytesIO()
    manifest = _write_archive_stream(source_path, snapshot, buffer)
    raw = buffer.getvalue()
    archive_digest = _sha256_bytes(raw)
    if archive_digest != expected_archive_digest:
        _fail("stale_export_preview", "Archive content changed since export preview; review again")
    return _preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=len(raw)), raw


def preview_full_export(
    source_path: Path,
    *,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> dict[str, Any]:
    """Read-only Full Archive export preview returning exact archive size, digest, and branch heads."""
    snapshot = _collect_full_snapshot(
        source_path,
        display_name_override=display_name,
        profile_key=profile_key,
        has_live_unsaved_draft=has_live_unsaved_draft,
    )
    return _preview_from_snapshot(source_path, snapshot)


def export_full_archive(
    source_path: Path,
    destination: Path | None = None,
    *,
    expected_branch_heads: dict[str, list[str] | tuple[str, str]],
    expected_archive_digest: str,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> tuple[dict[str, Any], bytes | None]:
    """Export deterministic Full Archive after verifying HEADs and digest match preview."""
    snapshot = _collect_full_snapshot(
        source_path,
        display_name_override=display_name,
        profile_key=profile_key,
        has_live_unsaved_draft=has_live_unsaved_draft,
    )
    return _export_from_snapshot(
        source_path,
        snapshot,
        destination,
        expected_branch_heads=expected_branch_heads,
        expected_archive_digest=expected_archive_digest,
    )


def preview_custom_export(
    source_path: Path,
    *,
    selected_branch_ids: Sequence[str],
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> dict[str, Any]:
    """Read-only Custom Export preview showing selected branches, required dependencies, omitted branches & exact size."""
    snapshot = _collect_custom_snapshot(
        source_path,
        selected_branch_ids,
        display_name_override=display_name,
        profile_key=profile_key,
        has_live_unsaved_draft=has_live_unsaved_draft,
    )
    return _preview_from_snapshot(source_path, snapshot)


def export_custom_archive(
    source_path: Path,
    destination: Path | None = None,
    *,
    selected_branch_ids: Sequence[str],
    expected_branch_heads: dict[str, list[str] | tuple[str, str]],
    expected_archive_digest: str,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> tuple[dict[str, Any], bytes | None]:
    """Export deterministic Custom Archive with automatic shared ancestry & dependency closure."""
    snapshot = _collect_custom_snapshot(
        source_path,
        selected_branch_ids,
        display_name_override=display_name,
        profile_key=profile_key,
        has_live_unsaved_draft=has_live_unsaved_draft,
    )
    return _export_from_snapshot(
        source_path,
        snapshot,
        destination,
        expected_branch_heads=expected_branch_heads,
        expected_archive_digest=expected_archive_digest,
    )


def preview_compact_snapshot(
    source_path: Path,
    *,
    branch_id: str | None = None,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> dict[str, Any]:
    """Read-only Compact Snapshot preview for one selected branch's current Saved state."""
    snapshot = _collect_compact_snapshot(
        source_path,
        branch_id=branch_id,
        display_name_override=display_name,
        profile_key=profile_key,
        has_live_unsaved_draft=has_live_unsaved_draft,
    )
    return _preview_from_snapshot(source_path, snapshot)


def export_compact_snapshot(
    source_path: Path,
    destination: Path | None = None,
    *,
    branch_id: str | None = None,
    expected_branch_heads: dict[str, list[str] | tuple[str, str]],
    expected_archive_digest: str,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
) -> tuple[dict[str, Any], bytes | None]:
    """Export deterministic, continuable Compact Snapshot for one selected branch."""
    snapshot = _collect_compact_snapshot(
        source_path,
        branch_id=branch_id,
        display_name_override=display_name,
        profile_key=profile_key,
        has_live_unsaved_draft=has_live_unsaved_draft,
    )
    return _export_from_snapshot(
        source_path,
        snapshot,
        destination,
        expected_branch_heads=expected_branch_heads,
        expected_archive_digest=expected_archive_digest,
    )


# ---------------------------------------------------------------------------
# Strict archive reading, validation, and isolated L5 reconstruction
# ---------------------------------------------------------------------------


def _validate_zip_member_safety(info: zipfile.ZipInfo) -> None:
    name = info.filename
    if (
        not name
        or name.startswith("/")
        or "\\" in name
        or ".." in Path(name).parts
        or name.endswith("/")
    ):
        _fail("unsafe_archive_path", f"Archive contains unsafe member path: {name!r}")
    mode = info.external_attr >> 16
    if stat.S_ISLNK(mode):
        _fail("unsafe_archive_path", f"Archive member {name!r} is a symbolic link")


def _read_bounded_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, max_bytes: int) -> bytes:
    if info.file_size > max_bytes:
        _fail("archive_too_large", f"Archive member {info.filename!r} exceeds size limit")
    out = bytearray()
    with zf.open(info, "r") as stream:
        while chunk := stream.read(1024 * 1024):
            if len(out) + len(chunk) > max_bytes:
                _fail("archive_too_large", f"Archive member {info.filename!r} exceeded decompressed size limit")
            out.extend(chunk)
    return bytes(out)


def _open_and_parse_manifest(
    archive_source: Path | bytes,
    *,
    max_archive_bytes: int = _DEFAULT_MAX_ARCHIVE_BYTES,
) -> tuple[zipfile.ZipFile, PortableArchiveManifest, str, int, dict[str, zipfile.ZipInfo]]:
    if isinstance(archive_source, Path):
        resolved = archive_source.resolve(strict=True)
        size, archive_digest = _sha256_file(resolved)
        if size > max_archive_bytes:
            _fail("archive_too_large", "Archive exceeds supported size budget")
        source_obj: Any = resolved
    else:
        size = len(archive_source)
        if size > max_archive_bytes:
            _fail("archive_too_large", "Archive exceeds supported size budget")
        archive_digest = _sha256_bytes(archive_source)
        source_obj = io.BytesIO(archive_source)

    try:
        zf = zipfile.ZipFile(source_obj, mode="r")
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        raise PortableArchiveError("corrupt_archive", "File is not a valid portable archive ZIP") from exc

    try:
        infos: dict[str, zipfile.ZipInfo] = {}
        for info in zf.infolist():
            _validate_zip_member_safety(info)
            if info.filename in infos:
                _fail("corrupt_archive", f"Duplicate archive member: {info.filename!r}")
            infos[info.filename] = info

        if "manifest.json" not in infos:
            _fail("invalid_manifest", "Archive is missing manifest.json")
        manifest_raw = _read_bounded_member(zf, infos["manifest.json"], _MAX_METADATA_MEMBER_BYTES)
        manifest_obj = _loads_strict(manifest_raw)
        if not isinstance(manifest_obj, dict):
            _fail("invalid_manifest", "Archive manifest must be a JSON object")

        fmt = manifest_obj.get("format")
        if fmt not in SUPPORTED_FORMATS:
            min_engine = manifest_obj.get("minimum_engine") or "unknown"
            _fail(
                "unsupported_archive_version",
                f"Unsupported archive format {fmt!r} (minimum required engine: {min_engine!r}); "
                "partial loading or silent downgrade is refused",
            )

        try:
            manifest = PortableArchiveManifest.model_validate_json(manifest_raw)
        except ValidationError as exc:
            raise PortableArchiveError("invalid_manifest", f"Archive manifest failed validation: {exc}") from exc

        if FORMAT_TO_SCOPE.get(manifest.format) != manifest.scope:
            _fail("invalid_manifest", f"Archive format {manifest.format!r} does not match scope {manifest.scope!r}")
        if manifest.format == COMPACT_SNAPSHOT_FORMAT:
            if len(manifest.branches) != 1 or manifest.revision_count != 1 or manifest.compact_source is None:
                _fail("invalid_manifest", "Compact snapshot manifest must contain exactly one branch and one revision")
        elif manifest.compact_source is not None:
            _fail("invalid_manifest", "Non-compact archive manifest must not carry compact_source")

        declared_paths = [entry.path for entry in manifest.entries]
        if len(declared_paths) != len(set(declared_paths)):
            _fail("invalid_manifest", "Archive manifest declares duplicate entry paths")
        expected_members = set(declared_paths) | {"manifest.json"}
        actual_members = set(infos)
        missing = sorted(expected_members - actual_members)
        extra = sorted(actual_members - expected_members)
        if missing:
            _fail("missing_dependency", f"Archive is missing declared members: {', '.join(missing[:5])}")
        if extra:
            _fail("corrupt_archive", f"Archive contains undeclared extra members: {', '.join(extra[:5])}")

        return zf, manifest, archive_digest, size, infos
    except BaseException:
        zf.close()
        raise


def _verify_and_stage_l5(
    archive_source: Path | bytes,
    staging_sqlite: Path,
    *,
    max_archive_bytes: int = _DEFAULT_MAX_ARCHIVE_BYTES,
) -> tuple[PortableArchiveManifest, str, int]:
    """Verify every archive byte, reconstruct an isolated L5 DB, and deep-verify it."""
    zf, manifest, archive_digest, size, infos = _open_and_parse_manifest(
        archive_source, max_archive_bytes=max_archive_bytes
    )
    entries_by_path = {entry.path: entry for entry in manifest.entries}
    blobs_by_digest = {b.digest: b for b in manifest.blobs}
    if len(blobs_by_digest) != len(manifest.blobs):
        zf.close()
        _fail("invalid_manifest", "Archive manifest declares duplicate blob digests")

    def read_verified(path: str, max_bytes: int) -> bytes:
        entry = entries_by_path.get(path)
        if entry is None:
            _fail("missing_dependency", f"Archive manifest is missing required member {path!r}")
        try:
            raw = _read_bounded_member(zf, infos[path], max_bytes)
        except (zipfile.BadZipFile, OSError, RuntimeError, ValueError) as exc:
            raise PortableArchiveError("corrupt_archive", f"Failed reading archive member {path!r}") from exc
        if len(raw) != entry.size or _sha256_bytes(raw) != entry.sha256:
            _fail("hash_mismatch", f"Archive member {path!r} failed size or SHA-256 verification")
        return raw

    try:
        meta_obj = _loads_strict(read_verified("meta.json", _MAX_METADATA_MEMBER_BYTES))
        branches_obj = _loads_strict(read_verified("branches.json", _MAX_METADATA_MEMBER_BYTES))
        revisions_raw = read_verified("revisions.jsonl", _MAX_METADATA_MEMBER_BYTES)

        if not isinstance(meta_obj, dict) or meta_obj.get("format") != FORMAT_L5 or meta_obj.get("run_id") != manifest.run_id:
            _fail("invalid_manifest", "Archive meta.json disagrees with manifest run_id/format")
        allowed_meta = {"format", "run_id", "revision_offset"}
        if set(meta_obj) - allowed_meta:
            _fail("invalid_manifest", "Archive meta.json contains unsupported keys")
        if meta_obj.get("revision_offset") != manifest.revision_offset:
            _fail("invalid_manifest", "Archive meta.json revision_offset disagrees with manifest")

        if not isinstance(branches_obj, list) or len(branches_obj) != len(manifest.branches):
            _fail("invalid_manifest", "Archive branches.json disagrees with manifest")
        expected_branches = [b.model_dump(mode="json") for b in manifest.branches]
        if branches_obj != expected_branches:
            _fail("invalid_manifest", "Archive branches.json contents differ from manifest")

        rev_rows: list[tuple[str, str, int, str, bytes]] = []
        seen_rids: set[str] = set()
        for line in revisions_raw.splitlines():
            if not line.strip():
                continue
            item = _loads_strict(line)
            if not isinstance(item, dict) or set(item) != {"revision_id", "branch_id", "sequence", "root", "header"}:
                _fail("corrupt_archive", "Malformed revision line in revisions.jsonl")
            rid, bid, seq, root, header_text = (
                item["revision_id"],
                item["branch_id"],
                item["sequence"],
                item["root"],
                item["header"],
            )
            if not isinstance(rid, str) or not isinstance(bid, str) or type(seq) is not int or not isinstance(root, str) or not isinstance(header_text, str):
                _fail("corrupt_archive", "Invalid field types in revisions.jsonl")
            if rid in seen_rids:
                _fail("corrupt_archive", f"Duplicate revision_id in archive: {rid}")
            seen_rids.add(rid)
            if digest_text(header_text) != root:
                _fail("hash_mismatch", f"Revision {rid} header SHA-256 differs from declared root")
            header_obj = _loads_strict(header_text)
            if not isinstance(header_obj, dict) or u_text(header_obj) != header_text:
                _fail("corrupt_archive", f"Revision {rid} header is not canonical JSON")
            if (
                header_obj.get("format") != HEADER_L5
                or header_obj.get("run_id") != manifest.run_id
                or header_obj.get("revision_id") != rid
                or header_obj.get("branch_id") != bid
                or header_obj.get("sequence") != seq
            ):
                _fail("corrupt_archive", f"Revision {rid} header identity mismatch")
            if is_native_fork_header(header_obj) or header_obj.get("payload_schema_version") == FAX_SETUP_SCHEMA:
                _fail("unsupported_archive_version", "Archive contains unsupported internal pilot schema")
            rev_rows.append((rid, bid, seq, root, header_text.encode("utf-8")))

        if len(rev_rows) != manifest.revision_count:
            _fail("invalid_manifest", "Archive revision count differs from manifest")

        # Verify that manifest.entries blob list matches manifest.blobs 1-to-1.
        blob_paths = {p for p in entries_by_path if p.startswith("blobs/")}
        expected_blob_paths = {f"blobs/{b.digest}" for b in manifest.blobs}
        if blob_paths != expected_blob_paths:
            _fail("invalid_manifest", "Archive blob entries disagree with manifest blob index")
        if len(entries_by_path) != 3 + len(manifest.blobs):
            _fail("invalid_manifest", "Archive contains unexpected non-blob members")

        # Build isolated staging L5 SQLite store.
        _require_disk_headroom(staging_sqlite.parent, size * 2 + _MIN_FREE_DISK_FLOOR)
        try:
            with closing(L5Store(staging_sqlite, create=True, run_id=manifest.run_id)) as store:
                store.db.execute("BEGIN IMMEDIATE")
                if manifest.revision_offset is not None:
                    store.set_revision_offset(manifest.revision_offset)
                store.db.executemany(
                    "INSERT INTO l5_revisions(revision_id, branch_id, sequence, root, header) VALUES (?,?,?,?,?)",
                    rev_rows,
                )
                store.db.executemany(
                    "INSERT INTO l5_branches(branch_id, head_revision_id, head_root) VALUES (?,?,?)",
                    [(b.branch_id, b.head_revision_id, b.head_root) for b in manifest.branches],
                )

                # Stream blobs in batches, verifying packed hash + uncompressed SHA-256 digest!
                batch: list[tuple[str, bytes]] = []
                for blob_spec in manifest.blobs:
                    body = read_verified(f"blobs/{blob_spec.digest}", _MAX_SINGLE_BLOB_BYTES)
                    if len(body) != blob_spec.packed_size or _sha256_bytes(body) != blob_spec.packed_sha256:
                        _fail("hash_mismatch", f"Blob {blob_spec.digest[:12]} packed hash mismatch")
                    codec, _, err = inflate_blob(blob_spec.digest, body)
                    if err is not None:
                        _fail("hash_mismatch", f"Blob {blob_spec.digest[:12]} failed integrity verification: {err}")
                    if codec != blob_spec.codec:
                        _fail("corrupt_archive", f"Blob {blob_spec.digest[:12]} codec mismatch")
                    batch.append((blob_spec.digest, body))
                    if len(batch) >= 256:
                        store.db.executemany("INSERT INTO l5_blobs(digest, body) VALUES (?,?)", batch)
                        batch.clear()
                if batch:
                    store.db.executemany("INSERT INTO l5_blobs(digest, body) VALUES (?,?)", batch)
                store.db.execute("COMMIT")
        except PortableArchiveError:
            raise
        except BaseException as exc:
            if _is_disk_full_error(exc):
                raise PortableArchiveError("storage_full", "Insufficient disk space while staging import") from exc
            raise PortableArchiveError("corrupt_archive", f"Failed staging L5 database: {exc}") from exc
    finally:
        zf.close()

    # Deep verification on the staged SQLite database (graph + blobs + real runtime open + checkpoint audit).
    health = inspect_l5_storage(staging_sqlite, integrity="full", verify_blobs=True, run_id=manifest.run_id)
    if health["status"] == "critical" or not (health.get("integrity") or {}).get("ok"):
        reasons = ", ".join(r["code"] for r in health.get("reasons", []))
        _fail("corrupt_archive", f"Staged L5 store failed health verification: {reasons}")
    revs_health = health["revisions"]
    blobs_health = health["blobs"]
    if revs_health["verified_reachable"] != revs_health["total_rows"]:
        _fail("orphan_content", "Archive contains unreachable orphan revisions")
    if manifest.payload_schema_version == EMPTY_SCHEMA:
        with closing(L5Store(staging_sqlite, run_id=manifest.run_id)) as store:
            allowed_manual_refs: set[str] = set()
            for _, _, _, _, raw_hdr in rev_rows:
                hdr_obj = json.loads(raw_hdr.decode("utf-8"))
                ms_digest = (hdr_obj.get("components") or {}).get("manual_standalone")
                if isinstance(ms_digest, str):
                    ms_obj = store.get_json(ms_digest)
                    for item in ms_obj.get("match_refs") or []:
                        if isinstance(item, dict) and isinstance(item.get("digest"), str):
                            allowed_manual_refs.add(item["digest"])
            if blobs_health["unreferenced_blobs"] != len(allowed_manual_refs):
                _fail("orphan_content", "Archive contains unreferenced orphan blobs")
    elif blobs_health["unreferenced_blobs"] != 0:
        _fail("orphan_content", "Archive contains unreferenced orphan blobs")
    if blobs_health["missing_ref_count"] != 0 or blobs_health["corrupt_count"] != 0 or blobs_health["closed_sequence_errors"]:
        _fail("missing_dependency", "Staged L5 store has missing or corrupt blob dependencies")

    # Open EVERY imported branch through the real Gen II runtime and run checkpoint audit.
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    try:
        with closing(L5Store(staging_sqlite, run_id=manifest.run_id)) as store:
            for branch in manifest.branches:
                chain = store.authenticated_lineage(
                    manifest.run_id, branch.branch_id, expected_head=(branch.head_revision_id, branch.head_root)
                )
                if len(chain) != branch.revision_count:
                    _fail("invalid_manifest", f"Branch {branch.branch_id} revision count differs from manifest")
                if manifest.format == COMPACT_SNAPSHOT_FORMAT and (
                    len(chain) != 1 or chain[0][2].get("kind") != COMPACT_SNAPSHOT_BASE
                ):
                    _fail("invalid_manifest", "Compact snapshot archive must contain a single compact snapshot base revision")
                if manifest.payload_schema_version == EMPTY_SCHEMA:
                    from beta_engine.experiment_gen2.native_empty import ManualRuntime

                    rt = ManualRuntime(store, manifest.run_id, branch.branch_id)
                    if rt.head != (branch.head_revision_id, branch.head_root):
                        _fail("corrupt_archive", f"Manual branch {branch.branch_id} opened at unexpected HEAD")
                else:
                    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

                    sporting_branch = chain[0][2].get("sporting_branch_id", manifest.primary_branch_id)
                    with closing(
                        L5Runtime.open(
                            store,
                            manifest.run_id,
                            sporting_branch,
                            pointer=branch.branch_id,
                            semantic=True,
                        )
                    ) as rt:
                        if rt.pending or rt.head_id != branch.head_revision_id or rt.head_root != branch.head_root:
                            _fail("corrupt_archive", f"Branch {branch.branch_id} opened at unexpected HEAD")
                        audit_checkpoint(store, manifest.run_id, rt.head_id, rt.head_root)

            # Checkpoint and switch to DELETE journal mode so the published DB is a clean single file
            # with zero -wal/-shm sidecars (L5Store re-enables WAL when opened live).
            store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            store.db.execute("PRAGMA journal_mode=DELETE")
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                _fail("corrupt_archive", "Staged L5 database failed final SQLite integrity check")
    except PortableArchiveError:
        raise
    except (G2IntegrityError, G2ConflictError, ValueError, KeyError, sqlite3.Error) as exc:
        if _is_disk_full_error(exc):
            raise PortableArchiveError("storage_full", "Insufficient disk space during import validation") from exc
        raise PortableArchiveError("corrupt_archive", f"Runtime verification of archive failed: {exc}") from exc

    return manifest, archive_digest, size


def validate_archive_file(
    archive_source: Path | bytes,
    *,
    max_archive_bytes: int = _DEFAULT_MAX_ARCHIVE_BYTES,
) -> dict[str, Any]:
    """Validate a portable archive completely in an isolated temporary directory."""
    with TemporaryDirectory(prefix="squash-gen2-validate-") as temp:
        staging = Path(temp) / "staged.sqlite"
        manifest, archive_digest, size = _verify_and_stage_l5(
            archive_source, staging, max_archive_bytes=max_archive_bytes
        )
    return _preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size)


def import_standalone_archive(
    archive_source: Path | bytes,
    target_sqlite: Path,
    *,
    expected_archive_digest: str | None = None,
    max_archive_bytes: int = _DEFAULT_MAX_ARCHIVE_BYTES,
) -> dict[str, Any]:
    """Atomically import a validated Gen II portable archive into a brand-new SQLite file."""
    target = Path(target_sqlite).absolute()
    for suffix in ("", "-journal", "-wal", "-shm"):
        candidate = target.with_name(target.name + suffix)
        if candidate.exists() or candidate.is_symlink():
            _fail("destination_exists", f"Import destination already exists: {candidate.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".gen2-import-", dir=target.parent) as temp:
        staging = Path(temp) / "staged.sqlite"
        manifest, archive_digest, size = _verify_and_stage_l5(
            archive_source, staging, max_archive_bytes=max_archive_bytes
        )
        if expected_archive_digest is not None and archive_digest != expected_archive_digest:
            _fail("stale_import_preview", "Archive bytes differ from the reviewed digest")
        _sync_path(staging)
        os.link(staging, target)
        _sync_path(target.parent, directory=True)
    return {
        "schema_version": "gen2_portable_import_receipt.v1",
        "mode": "standalone",
        "archive_digest": archive_digest,
        "archive_size_bytes": size,
        "run_id": manifest.run_id,
        "primary_branch_id": manifest.primary_branch_id,
        "display_name": manifest.display_name,
        "restored_branch_ids": [b.branch_id for b in manifest.branches],
        "revision_count": manifest.revision_count,
    }


# ---------------------------------------------------------------------------
# Managed installation archive service (conflicts, safety backup, idempotency)
# ---------------------------------------------------------------------------


def _suggest_unique_name(base_name: str, existing_names: set[str]) -> str:
    clean = normalize_run_display_name(base_name)
    for idx in range(1, 10_000):
        suffix = f" (Imported {idx})"
        prefix = clean[: max(1, RUN_DISPLAY_NAME_MAX_LENGTH - len(suffix))].rstrip()
        candidate = normalize_run_display_name(prefix + suffix)
        if candidate not in existing_names:
            return candidate
    _fail("display_name_conflict", "Unable to allocate a unique display name")


def _read_existing_run_summary(path: Path, run_id: str) -> dict[str, Any]:
    """Read-only summary of an existing local Gen II Run for same-run_id diffing."""
    st = os.stat(path)
    identity = (st.st_dev, st.st_ino)
    with closing(L5Store.inspection_reader(str(path), run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            draft_count = store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0]
            rows = store.db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
            ).fetchall()
            branches: dict[str, dict[str, Any]] = {}
            for bid, hrid, hroot in rows:
                chain = store.authenticated_lineage(run_id, bid, expected_head=(hrid, hroot))
                roots_set = {r for _, r, _ in chain}
                head_header = chain[0][2]
                week = None
                if head_header.get("payload_schema_version") != EMPTY_SCHEMA and TOUR_KEY in head_header.get("components", {}):
                    week = store.get_json(head_header["components"][TOUR_KEY])["frame"]["week"]
                branches[bid] = {
                    "branch_id": bid,
                    "head_revision_id": hrid,
                    "head_root": hroot,
                    "revision_count": len(chain),
                    "week": week,
                    "roots": roots_set,
                }
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")
    return {"has_unsaved_draft": draft_count > 0, "branches": branches}


def _compare_same_run(
    existing_run_name: str,
    existing_summary: dict[str, Any],
    manifest: PortableArchiveManifest,
    staged_path: Path,
) -> dict[str, Any]:
    imported_summary = _read_existing_run_summary(staged_path, manifest.run_id)
    existing_branches = existing_summary["branches"]
    imported_branches = imported_summary["branches"]
    all_bids = sorted(set(existing_branches) | set(imported_branches))

    branch_diffs = []
    relations: set[str] = set()
    for bid in all_bids:
        ex = existing_branches.get(bid)
        im = imported_branches.get(bid)
        if ex is None and im is not None:
            rel = "only_in_archive"
        elif im is None and ex is not None:
            rel = "only_in_local"
        elif ex["head_root"] == im["head_root"]:
            rel = "identical"
        elif ex["head_root"] in im["roots"]:
            rel = "archive_ahead"
        elif im["head_root"] in ex["roots"]:
            rel = "local_ahead"
        else:
            rel = "diverged"
        relations.add(rel)
        branch_diffs.append(
            {
                "branch_id": bid,
                "relation": rel,
                "local": None
                if ex is None
                else {
                    "head_revision_id": ex["head_revision_id"],
                    "head_root": ex["head_root"],
                    "revision_count": ex["revision_count"],
                    "week": ex["week"],
                },
                "archive": None
                if im is None
                else {
                    "head_revision_id": im["head_revision_id"],
                    "head_root": im["head_root"],
                    "revision_count": im["revision_count"],
                    "week": im["week"],
                },
            }
        )

    if relations == {"identical"}:
        overall = "identical"
    elif relations <= {"identical", "archive_ahead", "only_in_archive"}:
        overall = "archive_ahead"
    elif relations <= {"identical", "local_ahead", "only_in_local"}:
        overall = "local_ahead"
    else:
        overall = "diverged"

    return {
        "run_id": manifest.run_id,
        "local_display_name": existing_run_name,
        "archive_display_name": manifest.display_name,
        "local_has_unsaved_draft": existing_summary["has_unsaved_draft"],
        "overall_relation": overall,
        "branches": branch_diffs,
        "local_branch_heads": {
            bid: [row["head_revision_id"], row["head_root"]] for bid, row in existing_branches.items()
        },
        "available_resolutions": {
            "replace_existing": {
                "supported": True,
                "requires_safety_backup": True,
                "blocked_by_unsaved_draft": existing_summary["has_unsaved_draft"],
            },
            "independent_copy": {
                "supported": False,
                "code": "independent_copy_remapping_unsupported",
                "reason": (
                    "Importing the same run_id as an independent copy with a new run_id requires a "
                    "versioned sporting-identity remapping contract; Gen II L5 refuses to rewrite signed hashes."
                ),
            },
        },
    }


def _create_verified_safety_backup(
    backup_root: Path,
    source_sqlite: Path,
    *,
    run_id: str,
    display_name: str,
    branch_heads: dict[str, list[str]],
    command_id: str,
) -> dict[str, Any]:
    """Create a durable, integrity-checked safety backup of an existing Run before replacement."""
    backup_root.mkdir(mode=0o700, exist_ok=True)
    backup_id = f"pre-import-{uuid4().hex[:16]}"
    target_dir = backup_root / backup_id
    source_size = source_sqlite.stat().st_size
    _require_disk_headroom(backup_root, source_size + _MIN_FREE_DISK_FLOOR)

    with TemporaryDirectory(prefix=".backup-", dir=backup_root) as temp:
        stage_dir = Path(temp)
        staged_db = stage_dir / "career.sqlite"
        try:
            with closing(sqlite3.connect(source_sqlite.as_uri() + "?mode=ro", uri=True)) as src, closing(
                sqlite3.connect(staged_db)
            ) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    _fail("backup_failed", "Safety backup failed SQLite integrity_check")
        except PortableArchiveError:
            raise
        except BaseException as exc:
            if _is_disk_full_error(exc):
                raise PortableArchiveError("storage_full", "Insufficient disk space for pre-replace safety backup") from exc
            raise PortableArchiveError("backup_failed", f"Pre-replace safety backup failed: {exc}") from exc

        size, db_sha = _sha256_file(staged_db)
        manifest = {
            "schema_version": "gen2_safety_backup.v1",
            "backup_id": backup_id,
            "run_id": run_id,
            "display_name": display_name,
            "branch_heads": branch_heads,
            "command_id": command_id,
            "database_size_bytes": size,
            "database_sha256": db_sha,
        }
        manifest_path = stage_dir / "backup_manifest.json"
        manifest_path.write_bytes(_dumps_canonical(manifest))
        _sync_path(staged_db)
        _sync_path(manifest_path)
        os.replace(stage_dir, target_dir)
        _sync_path(target_dir, directory=True)
        _sync_path(backup_root, directory=True)
    return manifest


class _ImportReceiptStore:
    """Private sibling SQLite receipt journal preserving catalogue.sqlite schema v2."""

    def __init__(self, root: Path):
        self._path = Path(root).absolute() / "import_receipts.sqlite"

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA synchronous = FULL")
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        ver = db.execute("PRAGMA user_version").fetchone()[0]
        if app_id == 0 and ver == 0:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(_RECEIPTS_TABLE)
                db.execute(f"PRAGMA application_id = {_RECEIPTS_APP_ID}")
                db.execute(f"PRAGMA user_version = {_RECEIPTS_SCHEMA_VERSION}")
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                db.close()
                raise
        elif app_id != _RECEIPTS_APP_ID or ver != _RECEIPTS_SCHEMA_VERSION:
            db.close()
            _fail("storage_corrupt", "Managed import receipt journal has an unknown format")
        return db

    def lookup(
        self,
        *,
        command_id: str,
        archive_digest: str,
        preview_fingerprint: str,
        mode: str,
        target_display_name: str | None,
    ) -> dict[str, Any] | None:
        if not self._path.exists():
            return None
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT * FROM managed_import_receipt WHERE command_id = ?",
                (command_id,),
            ).fetchone()
        if row is None:
            return None
        name_matches = target_display_name is None or row["target_display_name"] == target_display_name
        if (
            row["archive_digest"],
            row["preview_fingerprint"],
            row["mode"],
        ) != (archive_digest, preview_fingerprint, mode) or not name_matches:
            _fail("command_id_conflict", "Import command_id was already used with different inputs")
        return json.loads(row["receipt_json"])

    def record(
        self,
        *,
        command_id: str,
        archive_digest: str,
        preview_fingerprint: str,
        mode: str,
        target_display_name: str,
        receipt: dict[str, Any],
    ) -> None:
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    "INSERT INTO managed_import_receipt("
                    "command_id, archive_digest, preview_fingerprint, mode, target_display_name, receipt_json"
                    ") VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        command_id,
                        archive_digest,
                        preview_fingerprint,
                        mode,
                        target_display_name,
                        json.dumps(receipt, sort_keys=True, separators=(",", ":")),
                    ),
                )
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise


def _resolve_import_profile_key(manifest: PortableArchiveManifest, target_display_name: str) -> str:
    """Choose the managed catalogue profile_key for an imported Gen II career."""
    from beta_engine.experiment_gen2 import managed_profiles as profiles

    if manifest.payload_schema_version == EMPTY_SCHEMA:
        return IMPORTED_MANUAL_PROFILE_KEY

    if manifest.format == COMPACT_SNAPSHOT_FORMAT:
        return IMPORTED_NATIVE_PROFILE_KEY

    if manifest.profile_key and target_display_name == manifest.display_name:
        try:
            profiles.resolve_profile(manifest.profile_key)
            return manifest.profile_key
        except ValueError:
            pass
    return IMPORTED_NATIVE_PROFILE_KEY


class ManagedPortableArchiveService:
    """Export/import coordinator bound to one ManagedRegistry installation."""

    def __init__(self, registry, root: Path):
        self._registry = registry
        self._root = Path(root).absolute()
        self._receipts = _ImportReceiptStore(self._root)
        self._backups = self._root / "backups"

    def _open_run(self, run_id: str):
        runs = self._registry.list_runs()
        found = next((r for r in runs if r.run_id == run_id), None)
        if found is None:
            _fail("run_not_found", f"Managed Run {run_id!r} was not found")
        return self._registry.open(run_id, found.branch_id)

    def export_preview(
        self,
        run_id: str,
        *,
        mode: Literal["full_run", "custom_branches", "compact_snapshot"] = "full_run",
        selected_branch_ids: Sequence[str] | None = None,
        branch_id: str | None = None,
        has_live_unsaved_draft: bool = False,
    ) -> dict[str, Any]:
        opened = self._open_run(run_id)
        if mode == "full_run":
            return preview_full_export(
                opened.path,
                display_name=opened.run.display_name,
                profile_key=opened.run.package_key,
                has_live_unsaved_draft=has_live_unsaved_draft,
            )
        if mode == "custom_branches":
            return preview_custom_export(
                opened.path,
                selected_branch_ids=selected_branch_ids or (),
                display_name=opened.run.display_name,
                profile_key=opened.run.package_key,
                has_live_unsaved_draft=has_live_unsaved_draft,
            )
        if mode == "compact_snapshot":
            return preview_compact_snapshot(
                opened.path,
                branch_id=branch_id,
                display_name=opened.run.display_name,
                profile_key=opened.run.package_key,
                has_live_unsaved_draft=has_live_unsaved_draft,
            )
        _fail("unsupported_export_mode", f"Unsupported export mode: {mode!r}")

    def export_bytes(
        self,
        run_id: str,
        *,
        expected_branch_heads: dict[str, list[str] | tuple[str, str]],
        expected_archive_digest: str,
        mode: Literal["full_run", "custom_branches", "compact_snapshot"] = "full_run",
        selected_branch_ids: Sequence[str] | None = None,
        branch_id: str | None = None,
        has_live_unsaved_draft: bool = False,
    ) -> tuple[dict[str, Any], bytes]:
        opened = self._open_run(run_id)
        if mode == "full_run":
            preview, raw = export_full_archive(
                opened.path,
                None,
                expected_branch_heads=expected_branch_heads,
                expected_archive_digest=expected_archive_digest,
                display_name=opened.run.display_name,
                profile_key=opened.run.package_key,
                has_live_unsaved_draft=has_live_unsaved_draft,
            )
        elif mode == "custom_branches":
            preview, raw = export_custom_archive(
                opened.path,
                None,
                selected_branch_ids=selected_branch_ids or (),
                expected_branch_heads=expected_branch_heads,
                expected_archive_digest=expected_archive_digest,
                display_name=opened.run.display_name,
                profile_key=opened.run.package_key,
                has_live_unsaved_draft=has_live_unsaved_draft,
            )
        elif mode == "compact_snapshot":
            preview, raw = export_compact_snapshot(
                opened.path,
                None,
                branch_id=branch_id,
                expected_branch_heads=expected_branch_heads,
                expected_archive_digest=expected_archive_digest,
                display_name=opened.run.display_name,
                profile_key=opened.run.package_key,
                has_live_unsaved_draft=has_live_unsaved_draft,
            )
        else:
            _fail("unsupported_export_mode", f"Unsupported export mode: {mode!r}")
        assert raw is not None
        return preview, raw

    def _evaluate_import(
        self,
        archive_source: Path | bytes,
        staging_sqlite: Path,
        *,
        mode: Literal["new", "replace_existing", "independent_copy"],
        target_display_name: str | None,
        max_archive_bytes: int,
    ) -> tuple[PortableArchiveManifest, dict[str, Any], str]:
        manifest, archive_digest, size = _verify_and_stage_l5(
            archive_source, staging_sqlite, max_archive_bytes=max_archive_bytes
        )
        base_preview = _preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size)

        existing_runs = self._registry.list_runs()
        existing_by_id = {r.run_id: r for r in existing_runs}
        existing_same_id = existing_by_id.get(manifest.run_id)

        try:
            chosen_name = normalize_run_display_name(
                target_display_name if target_display_name is not None else manifest.display_name
            )
        except ValueError as exc:
            raise PortableArchiveError("invalid_display_name", str(exc)) from exc

        existing_names = {r.display_name for r in existing_runs if r.run_id != manifest.run_id}
        conflicts: list[dict[str, Any]] = []
        same_run_diff: dict[str, Any] | None = None
        suggested_name: str | None = None

        if existing_same_id is not None:
            opened_existing = self._registry.open(existing_same_id.run_id, existing_same_id.branch_id)
            existing_summary = _read_existing_run_summary(opened_existing.path, existing_same_id.run_id)
            same_run_diff = _compare_same_run(
                existing_same_id.display_name, existing_summary, manifest, staging_sqlite
            )
            if mode == "new":
                conflicts.append(
                    {
                        "code": "same_run_id",
                        "message": "A local career with this run_id already exists; review differences and choose an explicit resolution",
                    }
                )
            elif mode == "independent_copy":
                conflicts.append(
                    {
                        "code": "independent_copy_remapping_unsupported",
                        "message": same_run_diff["available_resolutions"]["independent_copy"]["reason"],
                    }
                )
            elif mode == "replace_existing" and existing_summary["has_unsaved_draft"]:
                conflicts.append(
                    {
                        "code": "target_has_unsaved_changes",
                        "message": "Save or discard unsaved Working Draft changes on the existing local career before replacing it",
                    }
                )
        else:
            if mode == "replace_existing":
                conflicts.append(
                    {
                        "code": "replace_target_not_found",
                        "message": "No existing local career with this run_id was found to replace",
                    }
                )
            elif mode == "independent_copy":
                conflicts.append(
                    {
                        "code": "independent_copy_remapping_unsupported",
                        "message": "Independent copy with a new run_id requires a versioned sporting-identity remapping contract",
                    }
                )

        if chosen_name in existing_names:
            suggested_name = _suggest_unique_name(manifest.display_name, existing_names | {chosen_name})
            conflicts.append(
                {
                    "code": "display_name_conflict",
                    "message": f"Display name {chosen_name!r} is already used by another local career",
                    "suggested_display_name": suggested_name,
                }
            )

        can_import = not conflicts
        preview_payload = {
            **base_preview,
            "mode": mode,
            "target_display_name": chosen_name,
            "suggested_display_name": suggested_name,
            "conflicts": conflicts,
            "same_run_diff": same_run_diff,
            "can_import": can_import,
        }
        preview_fp = canonical_hash(
            [
                "gen2_portable_import_preview.v1",
                archive_digest,
                mode,
                chosen_name,
                same_run_diff["local_branch_heads"] if same_run_diff else None,
                can_import,
            ]
        )
        preview_payload["preview_fingerprint"] = preview_fp
        return manifest, preview_payload, chosen_name

    def import_preview(
        self,
        archive_source: Path | bytes,
        *,
        mode: Literal["new", "replace_existing", "independent_copy"] = "new",
        target_display_name: str | None = None,
        max_archive_bytes: int = _DEFAULT_MAX_ARCHIVE_BYTES,
    ) -> dict[str, Any]:
        with TemporaryDirectory(prefix="squash-gen2-imp-preview-") as temp:
            staging = Path(temp) / "staged.sqlite"
            _, preview, _ = self._evaluate_import(
                archive_source,
                staging,
                mode=mode,
                target_display_name=target_display_name,
                max_archive_bytes=max_archive_bytes,
            )
        return preview

    def import_confirm(
        self,
        archive_source: Path | bytes,
        *,
        command_id: str,
        expected_preview_fingerprint: str,
        explicit_confirmation: bool,
        mode: Literal["new", "replace_existing", "independent_copy"] = "new",
        target_display_name: str | None = None,
        before_replace: Callable[[str], None] | None = None,
        max_archive_bytes: int = _DEFAULT_MAX_ARCHIVE_BYTES,
    ) -> dict[str, Any]:
        if not explicit_confirmation:
            _fail("confirmation_required", "Import requires explicit confirmation")
        if _SAFE_ID.fullmatch(command_id) is None:
            _fail("invalid_command_id", "Invalid import command_id")
        if _HEX64.fullmatch(expected_preview_fingerprint) is None:
            _fail("invalid_preview_fingerprint", "Invalid expected_preview_fingerprint")
        if mode == "independent_copy":
            _fail(
                "independent_copy_remapping_unsupported",
                "Importing the same run_id as an independent copy with a new run_id requires a "
                "versioned sporting-identity remapping contract; Gen II L5 refuses to rewrite signed hashes.",
            )

        # Compute archive digest first for fast idempotent replay check.
        if isinstance(archive_source, Path):
            _, fast_digest = _sha256_file(archive_source.resolve(strict=True))
        else:
            fast_digest = _sha256_bytes(archive_source)

        # Fast path: check idempotent receipt before re-staging!
        norm_target: str | None = None
        if target_display_name is not None:
            try:
                norm_target = normalize_run_display_name(target_display_name)
            except ValueError as exc:
                raise PortableArchiveError("invalid_display_name", str(exc)) from exc
        prior = self._receipts.lookup(
            command_id=command_id,
            archive_digest=fast_digest,
            preview_fingerprint=expected_preview_fingerprint,
            mode=mode,
            target_display_name=norm_target,
        )
        if prior is not None:
            return prior

        with TemporaryDirectory(prefix=".gen2-imp-confirm-", dir=self._root) as temp:
            staging = Path(temp) / "staged.sqlite"
            manifest, preview, chosen_name = self._evaluate_import(
                archive_source,
                staging,
                mode=mode,
                target_display_name=target_display_name,
                max_archive_bytes=max_archive_bytes,
            )
            # Check idempotent receipt now that canonical chosen_name is known.
            prior = self._receipts.lookup(
                command_id=command_id,
                archive_digest=preview["archive_digest"],
                preview_fingerprint=expected_preview_fingerprint,
                mode=mode,
                target_display_name=chosen_name,
            )
            if prior is not None:
                return prior

            if preview["preview_fingerprint"] != expected_preview_fingerprint:
                _fail("stale_import_preview", "Import preview is stale; review the current archive and catalogue again")
            if not preview["can_import"]:
                first = preview["conflicts"][0]
                _fail(first["code"], first["message"])

            profile_key = _resolve_import_profile_key(manifest, chosen_name)
            safety_backup: dict[str, Any] | None = None

            if mode == "new":
                registered = self._registry.register_imported(
                    command_id=f"import-{command_id}",
                    name=chosen_name,
                    package_key=profile_key,
                    staged_path=staging,
                )
            else:
                if before_replace is not None:
                    before_replace(manifest.run_id)
                expected_local_heads = preview["same_run_diff"]["local_branch_heads"]

                def create_backup(existing_path: Path, existing_name: str) -> None:
                    nonlocal safety_backup
                    # Re-check local heads and clean draft under catalogue transaction lock!
                    live_summary = _read_existing_run_summary(existing_path, manifest.run_id)
                    if live_summary["has_unsaved_draft"]:
                        _fail("target_has_unsaved_changes", "Existing local career acquired unsaved changes; aborting replace")
                    live_heads = {
                        bid: [row["head_revision_id"], row["head_root"]]
                        for bid, row in live_summary["branches"].items()
                    }
                    if live_heads != expected_local_heads:
                        _fail("stale_import_preview", "Existing local career HEAD changed before replace; review again")
                    safety_backup = _create_verified_safety_backup(
                        self._backups,
                        existing_path,
                        run_id=manifest.run_id,
                        display_name=existing_name,
                        branch_heads=live_heads,
                        command_id=command_id,
                    )

                registered = self._registry.replace_imported(
                    run_id=manifest.run_id,
                    name=chosen_name,
                    package_key=profile_key,
                    staged_path=staging,
                    before_swap=create_backup,
                )

            receipt = {
                "schema_version": "gen2_portable_import_receipt.v1",
                "command_id": command_id,
                "mode": mode,
                "archive_digest": preview["archive_digest"],
                "archive_size_bytes": preview["archive_size_bytes"],
                "preview_fingerprint": expected_preview_fingerprint,
                "run_id": registered.run_id,
                "branch_id": registered.branch_id,
                "display_name": registered.display_name,
                "profile_key": registered.package_key,
                "restored_branch_ids": [b.branch_id for b in manifest.branches],
                "revision_count": manifest.revision_count,
                "safety_backup": safety_backup,
            }
            self._receipts.record(
                command_id=command_id,
                archive_digest=preview["archive_digest"],
                preview_fingerprint=expected_preview_fingerprint,
                mode=mode,
                target_display_name=chosen_name,
                receipt=receipt,
            )
            return receipt
