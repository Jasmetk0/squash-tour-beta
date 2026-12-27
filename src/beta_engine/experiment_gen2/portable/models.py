"""Constants, error types, manifest schemas, and progress hooks for Gen II portable archives."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from beta_engine.domain.run_containers import RUN_DISPLAY_NAME_MAX_LENGTH

FULL_ARCHIVE_FORMAT = "gen2_l5_full_archive.v1"
FULL_ARCHIVE_SCOPE = "full_saved_run"
CUSTOM_ARCHIVE_FORMAT = "gen2_l5_custom_archive.v1"
CUSTOM_ARCHIVE_SCOPE = "custom_saved_branches"
COMPACT_SNAPSHOT_FORMAT = "gen2_l5_compact_snapshot.v1"
COMPACT_SNAPSHOT_SCOPE = "compact_saved_branch_snapshot"
INDEPENDENT_COPY_SCHEMA = "gen2_l5_independent_copy.v1"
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

ZIP_DATE = (2000, 1, 1, 0, 0, 0)
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
MAX_METADATA_MEMBER_BYTES = 64 * 1024 * 1024
MAX_ZIP_DIRECTORY_BYTES = MAX_METADATA_MEMBER_BYTES
MAX_SINGLE_BLOB_BYTES = 256 * 1024 * 1024
DEFAULT_MAX_ARCHIVE_BYTES = 4 * 1024 * 1024 * 1024
MIN_FREE_DISK_FLOOR = 4 * 1024 * 1024
STREAM_CHUNK_BYTES = 64 * 1024

ExportMode = Literal["full_run", "custom_branches", "compact_snapshot"]
ImportMode = Literal["new", "replace_existing", "independent_copy"]
ArchiveFormat = Literal[
    "gen2_l5_full_archive.v1",
    "gen2_l5_custom_archive.v1",
    "gen2_l5_compact_snapshot.v1",
]
ArchiveScope = Literal[
    "full_saved_run",
    "custom_saved_branches",
    "compact_saved_branch_snapshot",
]

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")]

ProgressCallback = Callable[[str, int, int], None]
CancelCheck = Callable[[], bool]


class PortableArchiveError(ValueError):
    """Structured error safe to surface over HTTP, UI, or CLI."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def fail(code: str, message: str) -> None:
    raise PortableArchiveError(code, message)


def check_cancelled(cancel_check: CancelCheck | None) -> None:
    """Abort cooperatively at safe boundaries without mutating live careers."""
    if cancel_check is not None and cancel_check():
        fail("operation_cancelled", "Portable archive operation was cancelled by operator")


def report_progress(callback: ProgressCallback | None, stage: str, current: int, total: int) -> None:
    if callback is not None:
        callback(stage, current, total)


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


class IndependentCopyProvenance(_Closed):
    """Explicit separation between local career identity and immutable sporting history."""

    schema_version: Literal["gen2_l5_independent_copy.v1"] = INDEPENDENT_COPY_SCHEMA
    local_run_id: Identifier
    sporting_run_id: Identifier
    source_local_run_id: Identifier
    source_archive_format: ArchiveFormat
    source_archive_digest: Digest
    source_primary_branch_id: Identifier
    source_branch_heads: dict[str, list[str]]
    rng_identity_policy: Literal["preserve_sporting_run_id_no_implicit_reseed"] = (
        "preserve_sporting_run_id_no_implicit_reseed"
    )
    history_rewrite_policy: Literal["immutable_historical_hashes_preserved"] = (
        "immutable_historical_hashes_preserved"
    )


class PortableArchiveManifest(_Closed):
    format: ArchiveFormat
    minimum_engine: str = Field(min_length=1, max_length=128)
    scope: ArchiveScope
    l5_format: Literal["g2.ledger.l5.v1"]
    run_id: Identifier
    sporting_run_id: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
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
    independent_copy_provenance: IndependentCopyProvenance | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    entries: tuple[ManifestEntry, ...] = Field(min_length=3)
    blobs: tuple[ManifestBlobEntry, ...] = Field(min_length=1)

    @property
    def effective_sporting_run_id(self) -> str:
        return self.sporting_run_id or self.run_id


@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    archive_format: ArchiveFormat
    archive_scope: ArchiveScope
    local_run_id: str
    sporting_run_id: str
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
    revisions: tuple[tuple[str, str, int, str, str], ...]
    blob_digests: tuple[str, ...]
    package_provenance: dict[str, Any]
    rng_contract: dict[str, Any]
    source_heads: dict[str, tuple[str, str]]
    authenticated_blobs: frozenset[str] = frozenset()
    compact_source: dict[str, Any] | None = None
    independent_copy_provenance: IndependentCopyProvenance | None = None
