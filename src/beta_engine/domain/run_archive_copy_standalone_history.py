"""Versioned copy of one standalone match and its complete shared history.

The existing one-match v1 record transform stays the authority for sporting
owners and historical command evidence. This v2 history adapter adds ordinary
shared empty ancestry and Viewer-selection Saves without rewriting either v1.
"""

from __future__ import annotations

from beta_engine.domain.run_archive_copy_metadata import (
    ArchiveCopyCandidate, _authenticated_plan,
)
from beta_engine.domain.run_archive_copy_metadata_transform import (
    CopySnapshotBasis, copy_boundary, copy_snapshot_with_history,
)
from beta_engine.domain.run_archive_copy_origin import (
    STANDALONE_HISTORY_ADAPTER_VERSION, make_origin_manifest,
)
from beta_engine.domain.run_archive_copy_standalone import (
    _converted_content, _converted_saved_row, _copied_revision,
)
from beta_engine.domain.run_archive_copy_standalone_history_source import (
    validate_standalone_history_copy_source,
)
from beta_engine.domain.run_branch_archive import Archive, decode, digest, encode, pack


def _viewer_copy_boundary(source, plan, manifest):
    # The common boundary takes Run metadata from the activation witness, but
    # content from the actual Viewer HEAD. Their owners may be different.
    row = copy_boundary(source, plan, manifest)
    viewer = next(branch for branch in source.branches
                  if branch.branch_id == source.run.viewer_branch_id)
    parent = next(revision for revision in source.revisions
                  if revision.revision_id == viewer.saved_head_revision_id)
    payload = decode(row["payload_json"])
    payload["content"] = _converted_content(
        decode(parent.payload_json), plan, viewer.branch_id,
    )
    return _converted_saved_row(row, payload, decode(row["change_summary_json"]))


def copied_standalone_history_snapshot(source, plan, manifest, manifest_digest):
    basis = CopySnapshotBasis(source, plan, manifest, manifest_digest)
    return copy_snapshot_with_history(
        basis, revision_mapper=_copied_revision, boundary_factory=_viewer_copy_boundary,
    )


def build_standalone_history_archive_copy(plan, *, created_at):
    """Preserve the complete supported DAG and add the current-Viewer boundary."""
    _authenticated_plan(plan)
    source = Archive(plan.source_raw)
    validate_standalone_history_copy_source(source)
    manifest = make_origin_manifest(
        source, plan, created_at=created_at,
        adapter_version=STANDALONE_HISTORY_ADAPTER_VERSION,
    )
    manifest_digest = digest(encode(manifest))
    raw = pack(**copied_standalone_history_snapshot(
        source, plan, manifest, manifest_digest,
    ))
    derived = Archive(raw)
    return ArchiveCopyCandidate(
        raw=raw,
        archive_digest=derived.raw_digest,
        boundary_revision_id=manifest["copy_revision_id"],
        boundary_audit_id=manifest["copy_audit_id"],
        source_canonical_digest=manifest["source_canonical_digest"],
        origin_manifest_digest=manifest_digest,
    )
