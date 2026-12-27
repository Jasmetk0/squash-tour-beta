"""Verify the archive preview against the authenticated Saved history."""

from __future__ import annotations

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

    branch_ids = {branch.branch_id for branch in manifest.branches}
    selected = {branch.branch_id for branch in manifest.branches if branch.role == "selected"}
    viewer = saved_viewer
    if manifest.format == COMPACT_SNAPSHOT_FORMAT:
        viewer = manifest.primary_branch_id
    elif saved_viewer not in branch_ids:
        viewer = manifest.primary_branch_id if not selected or manifest.primary_branch_id in selected else min(selected)
    if manifest.viewer_branch_id != viewer:
        fail("invalid_manifest", "Archive Viewer Branch differs from the Saved branch selection")
