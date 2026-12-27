"""Standalone file-based export, validation, and cold import APIs for Gen II L5."""

from __future__ import annotations

import errno
import io
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal

from beta_engine.experiment_gen2.portable.archive_input import ArchiveSource
from beta_engine.experiment_gen2.portable.container import (
    preview_dict,
    stream_archive_with_digest,
)
from beta_engine.experiment_gen2.portable.fs_utils import (
    is_disk_full_error,
    require_disk_headroom,
    sync_path,
)
from beta_engine.experiment_gen2.portable.identity import (
    allocate_independent_copy_run_id,
    build_independent_copy_provenance,
)
from beta_engine.experiment_gen2.portable.models import (
    DEFAULT_MAX_ARCHIVE_BYTES,
    MIN_FREE_DISK_FLOOR,
    CancelCheck,
    ExportMode,
    PortableArchiveError,
    ProgressCallback,
    SourceSnapshot,
    check_cancelled,
    fail,
    report_progress,
)
from beta_engine.experiment_gen2.portable.snapshots import (
    collect_compact_snapshot,
    collect_custom_snapshot,
    collect_full_snapshot,
)
from beta_engine.experiment_gen2.portable.staging import (
    attach_independent_copy_to_staged_db,
    verify_and_stage_l5,
)


def _preview_from_snapshot(
    source_path: Path,
    snapshot: SourceSnapshot,
    *,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> dict[str, Any]:
    manifest, size, archive_digest = stream_archive_with_digest(
        source_path, snapshot, None, progress=progress, cancel_check=cancel_check
    )
    return preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size)


def _publish_fresh_file(staged: Path, destination: Path) -> None:
    try:
        sync_path(staged)
        # Check directory sync before creating a visible name.
        sync_path(destination.parent, directory=True)
        _create_only(staged, destination)
    except FileExistsError as exc:
        raise PortableArchiveError("destination_exists", f"Destination already exists: {destination.name}") from exc
    except OSError as exc:
        if is_disk_full_error(exc):
            raise PortableArchiveError("storage_full", "Insufficient disk space for archive publication") from exc
        if exc.errno in {errno.ENOTSUP, errno.EOPNOTSUPP, errno.EPERM, errno.EXDEV, errno.ENOSYS, errno.EINVAL}:
            raise PortableArchiveError(
                "publication_unsupported", "Destination storage does not support safe create-only publication"
            ) from exc
        raise PortableArchiveError("storage_unavailable", "Cannot publish the archive on destination storage") from exc
    try:
        sync_path(destination.parent, directory=True)
    except OSError as exc:
        # Another process can already own an open handle to the completed file.
        # Leave it in place and surface the durability uncertainty.
        raise PortableArchiveError(
            "publication_sync_failed", f"Published {destination.name}, but could not confirm directory durability"
        ) from exc


def _create_only(staged: Path, destination: Path) -> None:
    # Staging and destination are on the same volume. Both primitives refuse
    # to replace an existing destination, including a concurrently created one.
    if os.name == "nt":
        os.rename(staged, destination)
    else:
        os.link(staged, destination)


def _require_unused_import_target(target: Path) -> None:
    for suffix in ("", "-journal", "-wal", "-shm"):
        candidate = target.with_name(target.name + suffix)
        if candidate.exists() or candidate.is_symlink():
            fail("destination_exists", f"Import target already exists: {candidate.name}")


def _export_from_snapshot(
    source_path: Path,
    snapshot: SourceSnapshot,
    destination: Path | None,
    *,
    expected_branch_heads: dict[str, list[str] | tuple[str, str]],
    expected_archive_digest: str,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[dict[str, Any], bytes | None]:
    actual_heads = {b.branch_id: [b.head_revision_id, b.head_root] for b in snapshot.branches}
    if actual_heads != {k: list(v) for k, v in expected_branch_heads.items()}:
        fail("stale_export_preview", "Saved branch HEADs changed since export preview; review again")

    if destination is not None:
        dest = Path(destination).absolute()
        if dest.exists() or dest.is_symlink():
            fail("destination_exists", f"Export destination already exists: {dest.name}")
        require_disk_headroom(dest.parent, Path(source_path).stat().st_size + MIN_FREE_DISK_FLOOR)
        with TemporaryDirectory(prefix=".gen2-export-", dir=dest.parent) as temp:
            staged = Path(temp) / "archive.sqg2"
            try:
                with open(staged, "wb") as handle:
                    manifest, size, archive_digest = stream_archive_with_digest(
                        source_path, snapshot, handle, progress=progress, cancel_check=cancel_check
                    )
            except PortableArchiveError:
                raise
            except BaseException as exc:
                if is_disk_full_error(exc):
                    raise PortableArchiveError("storage_full", "Insufficient disk space while writing archive") from exc
                raise
            if archive_digest != expected_archive_digest:
                fail("stale_export_preview", "Archive content changed since export preview; review again")
            check_cancelled(cancel_check)
            report_progress(progress, "committing", 1, 1)
            _publish_fresh_file(staged, dest)
        return preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size), None

    buffer = io.BytesIO()
    manifest, size, archive_digest = stream_archive_with_digest(
        source_path, snapshot, buffer, progress=progress, cancel_check=cancel_check
    )
    raw = buffer.getvalue()
    if archive_digest != expected_archive_digest:
        fail("stale_export_preview", "Archive content changed since export preview; review again")
    return preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size), raw


@dataclass(frozen=True, slots=True)
class ExportSource:
    """Inputs for one export operation. Always collect a fresh Saved snapshot."""

    path: Path
    display_name: str | None
    profile_key: str | None
    has_live_unsaved_draft: bool
    progress: ProgressCallback | None
    cancel_check: CancelCheck | None

    def _options(self) -> dict[str, Any]:
        return {
            "display_name_override": self.display_name,
            "profile_key": self.profile_key,
            "has_live_unsaved_draft": self.has_live_unsaved_draft,
            "progress": self.progress,
            "cancel_check": self.cancel_check,
        }

    def full(self) -> SourceSnapshot:
        return collect_full_snapshot(self.path, **self._options())

    def custom(self, selected_branch_ids: Sequence[str]) -> SourceSnapshot:
        return collect_custom_snapshot(self.path, selected_branch_ids, **self._options())

    def compact(self, branch_id: str | None) -> SourceSnapshot:
        return collect_compact_snapshot(self.path, branch_id=branch_id, **self._options())

    def select(
        self, mode: ExportMode, selected_branch_ids: Sequence[str] | None, branch_id: str | None,
    ) -> SourceSnapshot:
        if mode == "full_run":
            return self.full()
        if mode == "custom_branches":
            return self.custom(selected_branch_ids or ())
        if mode == "compact_snapshot":
            return self.compact(branch_id)
        fail("unsupported_export_mode", f"Unsupported export mode: {mode!r}")

    def preview(self, snapshot: SourceSnapshot) -> dict[str, Any]:
        return _preview_from_snapshot(self.path, snapshot, progress=self.progress, cancel_check=self.cancel_check)

    def export(
        self,
        snapshot: SourceSnapshot,
        destination: Path | None,
        *,
        expected_branch_heads: dict[str, list[str] | tuple[str, str]],
        expected_archive_digest: str,
    ) -> tuple[dict[str, Any], bytes | None]:
        return _export_from_snapshot(
            self.path, snapshot, destination,
            expected_branch_heads=expected_branch_heads,
            expected_archive_digest=expected_archive_digest,
            progress=self.progress, cancel_check=self.cancel_check,
        )


def preview_full_export(
    source_path: Path,
    *,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> dict[str, Any]:
    source = ExportSource(source_path, display_name, profile_key, has_live_unsaved_draft, progress, cancel_check)
    return source.preview(source.full())


def export_full_archive(
    source_path: Path,
    destination: Path | None = None,
    *,
    expected_branch_heads: dict[str, list[str] | tuple[str, str]],
    expected_archive_digest: str,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[dict[str, Any], bytes | None]:
    source = ExportSource(source_path, display_name, profile_key, has_live_unsaved_draft, progress, cancel_check)
    return source.export(
        source.full(), destination,
        expected_branch_heads=expected_branch_heads, expected_archive_digest=expected_archive_digest,
    )


def preview_custom_export(
    source_path: Path,
    *,
    selected_branch_ids: Sequence[str],
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> dict[str, Any]:
    source = ExportSource(source_path, display_name, profile_key, has_live_unsaved_draft, progress, cancel_check)
    return source.preview(source.custom(selected_branch_ids))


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
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[dict[str, Any], bytes | None]:
    source = ExportSource(source_path, display_name, profile_key, has_live_unsaved_draft, progress, cancel_check)
    return source.export(
        source.custom(selected_branch_ids), destination,
        expected_branch_heads=expected_branch_heads, expected_archive_digest=expected_archive_digest,
    )


def preview_compact_snapshot(
    source_path: Path,
    *,
    branch_id: str | None = None,
    display_name: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> dict[str, Any]:
    source = ExportSource(source_path, display_name, profile_key, has_live_unsaved_draft, progress, cancel_check)
    return source.preview(source.compact(branch_id))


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
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[dict[str, Any], bytes | None]:
    source = ExportSource(source_path, display_name, profile_key, has_live_unsaved_draft, progress, cancel_check)
    return source.export(
        source.compact(branch_id), destination,
        expected_branch_heads=expected_branch_heads, expected_archive_digest=expected_archive_digest,
    )


def validate_archive_file(
    archive_source: ArchiveSource,
    *,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> dict[str, Any]:
    """Deep-validate an archive without writing to any target installation."""
    with TemporaryDirectory(prefix="squash-gen2-validate-") as temp:
        staged = Path(temp) / "staged.sqlite"
        manifest, archive_digest, size = verify_and_stage_l5(
            archive_source,
            staged,
            max_archive_bytes=max_archive_bytes,
            progress=progress,
            cancel_check=cancel_check,
        )
    return preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size)


def import_standalone_archive(
    archive_source: ArchiveSource,
    target_sqlite: Path,
    *,
    expected_archive_digest: str | None = None,
    mode: Literal["new", "independent_copy"] = "new",
    local_run_id: str | None = None,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> dict[str, Any]:
    """Cold-import a verified archive atomically into a fresh SQLite target path."""
    if mode not in ("new", "independent_copy"):
        fail("invalid_import_mode", "Unsupported standalone import mode")
    target = Path(target_sqlite).absolute()
    _require_unused_import_target(target)
    target.parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(prefix=".gen2-import-", dir=target.parent) as temp:
        staged = Path(temp) / "staged.sqlite"
        manifest, archive_digest, size = verify_and_stage_l5(
            archive_source,
            staged,
            max_archive_bytes=max_archive_bytes,
            progress=progress,
            cancel_check=cancel_check,
        )
        if expected_archive_digest is not None and archive_digest != expected_archive_digest:
            fail("stale_import_preview", "Archive digest does not match expected_archive_digest")

        copy_prov = manifest.independent_copy_provenance
        effective_local_id = manifest.run_id
        if mode == "independent_copy":
            effective_local_id = allocate_independent_copy_run_id(
                command_id=f"standalone-{target.name}",
                archive_digest=archive_digest,
                preview_fingerprint=archive_digest,
                existing_ids={manifest.run_id, manifest.effective_sporting_run_id},
                explicit_local_run_id=local_run_id,
            )
            copy_prov = build_independent_copy_provenance(
                manifest, archive_digest=archive_digest, local_run_id=effective_local_id
            )
            attach_independent_copy_to_staged_db(staged, copy_prov)

        check_cancelled(cancel_check)
        report_progress(progress, "committing", 1, 1)
        _require_unused_import_target(target)
        _publish_fresh_file(staged, target)

    return {
        "schema_version": "gen2_portable_import_receipt.v1",
        "mode": mode,
        "archive_digest": archive_digest,
        "archive_size_bytes": size,
        "run_id": effective_local_id,
        "sporting_run_id": manifest.effective_sporting_run_id,
        "primary_branch_id": manifest.primary_branch_id,
        "viewer_branch_id": manifest.viewer_branch_id,
        "display_name": manifest.display_name,
        "restored_branch_ids": [b.branch_id for b in manifest.branches],
        "revision_count": manifest.revision_count,
        "blob_count": manifest.blob_count,
        "target_path": str(target),
        "independent_copy_provenance": copy_prov.model_dump(mode="json") if copy_prov is not None else None,
    }
