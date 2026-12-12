"""Closed recovery adapters selected from the verified source's Saved history.

The metadata adapter keeps its original validation and writer path. Selecting a
standalone adapter is not permission to replace sporting state: its DB preflight
also proves the same original match, ordinary Branch roster and live runtime.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from beta_engine.domain.run_archive_copy_standalone_history_source import (
    validate_standalone_history_copy_source,
)
from beta_engine.domain.run_archive_copy_standalone_source import STANDALONE_SAVED_KIND
from beta_engine.domain.run_branch_archive import Archive, ArchiveError, fail
from beta_engine.domain.run_restore_command_receipt import (
    NATIVE_VIEWER_PROFILE, PROFILE, STANDALONE_SAME_MATCH_PROFILE,
)
from beta_engine.domain.run_restore_native_history import NATIVE_SCHEMA, validate_native_history
from beta_engine.infrastructure.db.run_restore_native_viewer import (
    NativeViewerReplacement, apply_native_viewer_replacement, read_native_viewer_projection,
    return_native_viewer_projection, review_native_viewer_replacement, review_native_viewer_return,
)
from beta_engine.infrastructure.db.run_restore_projection import read_metadata_projection
from beta_engine.infrastructure.db.run_restore_replacement import (
    MetadataReplacement, apply_metadata_replacement, return_metadata_projection,
    review_metadata_replacement, review_metadata_return,
)
from beta_engine.infrastructure.db.run_restore_standalone import (
    StandaloneSameMatchReplacement, apply_standalone_replacement, read_standalone_projection,
    return_standalone_projection, review_standalone_replacement, review_standalone_return,
)

RunRestoreReplacement = MetadataReplacement | StandaloneSameMatchReplacement | NativeViewerReplacement


@dataclass(frozen=True)
class RunRestoreAdapter:
    profile: str
    scope_label: str
    replacement_type: type
    read_projection: Callable
    review_replacement: Callable
    apply_replacement: Callable
    review_return: Callable
    return_projection: Callable


METADATA_RESTORE_ADAPTER = RunRestoreAdapter(
    profile=PROFILE,
    scope_label="metadata recovery",
    replacement_type=MetadataReplacement,
    read_projection=read_metadata_projection,
    review_replacement=review_metadata_replacement,
    apply_replacement=apply_metadata_replacement,
    review_return=review_metadata_return,
    return_projection=return_metadata_projection,
)
_STANDALONE_RESTORE_ADAPTER = RunRestoreAdapter(
    profile=STANDALONE_SAME_MATCH_PROFILE,
    scope_label="same-match standalone recovery",
    replacement_type=StandaloneSameMatchReplacement,
    read_projection=read_standalone_projection,
    review_replacement=review_standalone_replacement,
    apply_replacement=apply_standalone_replacement,
    review_return=review_standalone_return,
    return_projection=return_standalone_projection,
)


_NATIVE_VIEWER_ADAPTER = RunRestoreAdapter(
    profile=NATIVE_VIEWER_PROFILE,
    scope_label="same-sporting native Viewer recovery",
    replacement_type=NativeViewerReplacement,
    read_projection=read_native_viewer_projection,
    review_replacement=review_native_viewer_replacement,
    apply_replacement=apply_native_viewer_replacement,
    review_return=review_native_viewer_return,
    return_projection=return_native_viewer_projection,
)


def select_run_restore_adapter(archive: Archive) -> RunRestoreAdapter:
    """No client selector or fallback may turn an invalid history into permission."""
    if any(row.payload_schema_version == NATIVE_SCHEMA for row in archive.revisions):
        validate_native_history(archive)
        return _NATIVE_VIEWER_ADAPTER
    if not any(row.kind == STANDALONE_SAVED_KIND for row in archive.revisions):
        return METADATA_RESTORE_ADAPTER
    try:
        validate_standalone_history_copy_source(archive)
    except ArchiveError as exc:
        fail("unsupported_restore_profile", str(exc))
    return _STANDALONE_RESTORE_ADAPTER
