"""Verify the archive preview against the authenticated Saved history."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from beta_engine.experiment_gen2.l5store import COMPACT_SNAPSHOT_BASE, L5Store
from beta_engine.experiment_gen2.portable.blobs import extract_branch_info, extract_provenance_and_rng
from beta_engine.experiment_gen2.portable.fs_utils import dumps_canonical
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_SNAPSHOT_FORMAT,
    ManifestBranchEntry,
    PortableArchiveManifest,
    fail,
)


def require_w52_ancestry(native_origin: dict[str, Any]) -> None:
    """Apply the same W52 eligibility rule to export and incoming compact bases."""
    from beta_engine.experiment_gen2.managed_atp_templates import template_for
    from beta_engine.experiment_gen2.managed_w52_campaign import CHRONOLOGICAL_SOURCE, SOURCE

    if not isinstance(native_origin, dict):
        fail("invalid_manifest", "The compact base lacks verified native creation facts")
    package = native_origin.get("edition_package")
    if isinstance(package, dict) and (
        package.get("source_fingerprint") in (SOURCE, CHRONOLOGICAL_SOURCE) or template_for(package)
    ):
        fail(
            "compact_snapshot_requires_saved_ancestry",
            "The synthetic ATP W52 schedule requires its original Saved history even before the first "
            "Edition. Use a Full or Custom archive of the original career.",
        )


def check_w52_archive_root(root: dict[str, Any]) -> None:
    """A later Full or Custom export cannot restore missing Compact ancestry."""
    if root["kind"] == COMPACT_SNAPSHOT_BASE:
        require_w52_ancestry(root["change_summary"]["compact_snapshot_origin"]["native_creation"])


def verify_saved_branch_metadata(
    store: L5Store,
    manifest: PortableArchiveManifest,
    branch: ManifestBranchEntry,
    chain: list[tuple[str, str, dict[str, Any]]],
) -> None:
    root = chain[-1][2]
    head = chain[0][2]
    if root["branch_id"] != manifest.primary_branch_id:
        fail("invalid_manifest", "Archive primary branch differs from the Saved history root")
    if head["payload_schema_version"] != manifest.payload_schema_version:
        fail("invalid_manifest", "Archive payload_schema_version differs from the Saved branch")
    if len(chain) != branch.revision_count:
        fail("invalid_manifest", f"Branch {branch.branch_id} revision count differs from manifest")

    if manifest.format == COMPACT_SNAPSHOT_FORMAT:
        _verify_compact_origin(manifest, head)
    elif branch != extract_branch_info(manifest.primary_branch_id, branch.branch_id, chain, role=branch.role):
        fail("invalid_manifest", f"Branch {branch.branch_id} metadata differs from Saved history")

    if branch.branch_id == manifest.primary_branch_id:
        _verify_representative_metadata(store, manifest, root, head)
        check_w52_archive_root(root)


def _verify_compact_origin(manifest: PortableArchiveManifest, head: dict[str, Any]) -> None:
    if head["kind"] != COMPACT_SNAPSHOT_BASE:
        fail("invalid_manifest", "Compact snapshot archive must contain a compact snapshot base revision")
    origin = head["change_summary"]["compact_snapshot_origin"]
    declared = manifest.compact_source or {}
    for field in ("source_branch_id", "source_revision_id", "source_root", "source_sequence"):
        if dumps_canonical(declared.get(field)) != dumps_canonical(origin[field]):
            fail("invalid_manifest", f"Archive compact_source {field} differs from Saved snapshot origin")
    if declared.get("dropped_branch_ids") != list(manifest.omitted_branch_ids):
        fail("invalid_manifest", "Archive compact_source disagrees with the omitted branch list")


def _verify_representative_metadata(
    store: L5Store,
    manifest: PortableArchiveManifest,
    root: dict[str, Any],
    head: dict[str, Any],
) -> None:
    # Display name and profile key may be supplied by the exporting installation.
    _, saved_viewer, calendar, packages, rng = extract_provenance_and_rng(store, root, head)
    expected = {"run_calendar": calendar, "package_provenance": packages, "rng_contract": rng}
    for field, value in expected.items():
        if dumps_canonical(getattr(manifest, field)) != dumps_canonical(value):
            fail("invalid_manifest", f"Archive {field} differs from verified Saved state")

    if manifest.viewer_branch_id != _expected_archive_viewer(manifest, saved_viewer):
        fail("invalid_manifest", "Archive Viewer Branch differs from the Saved branch selection")


def _expected_archive_viewer(manifest: PortableArchiveManifest, saved_viewer: str) -> str:
    if manifest.format == COMPACT_SNAPSHOT_FORMAT:
        return manifest.primary_branch_id
    return archive_viewer_branch(saved_viewer, manifest.primary_branch_id, manifest.branches)


def archive_viewer_branch(saved_viewer: str, primary: str, branches: Sequence[ManifestBranchEntry]) -> str:
    """Use the Saved Viewer selection if retained, otherwise apply the v1 export fallback."""
    if any(branch.branch_id == saved_viewer for branch in branches):
        return saved_viewer
    selected = {branch.branch_id for branch in branches if branch.role == "selected"}
    return min(selected) if selected and primary not in selected else primary
