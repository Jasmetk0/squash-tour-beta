"""Versioned standalone archive conversion, shared by construction and proof."""

from __future__ import annotations

from beta_engine.domain.run_archive_copy_metadata import (
    ArchiveCopyCandidate, _authenticated_plan,
)
from beta_engine.domain.run_archive_copy_metadata_transform import (
    REVISION_FIELDS, CopySnapshotBasis, copy_snapshot_with_history,
    copy_boundary, mapped_revision, saved_row,
)
from beta_engine.domain.run_archive_copy_origin import (
    STANDALONE_ADAPTER_VERSION, make_origin_manifest,
)
from beta_engine.domain.run_archive_copy_standalone_content import (
    remap_standalone_copy_content,
)
from beta_engine.domain.run_archive_copy_standalone_records import CopyOwners, Owner
from beta_engine.domain.run_archive_copy_standalone_source import (
    STANDALONE_SAVED_KIND, validate_standalone_copy_source,
)
from beta_engine.domain.run_branch_archive import Archive, decode, digest, encode, pack


def _converted_content(payload, plan, source_branch_id):
    owners = CopyOwners(
        source=Owner(run_id=plan.source_run_id, branch_id=source_branch_id),
        target=Owner(
            run_id=plan.target_run_id,
            branch_id=plan.target_id("branch", source_branch_id),
        ),
    )
    return remap_standalone_copy_content(payload, owners=owners)


def _converted_saved_row(row, payload, summary):
    return saved_row(
        {key: row[key] for key in REVISION_FIELDS},
        payload, summary, row["created_at"],
    )


def _copied_revision(revision, plan, origin_id):
    row = mapped_revision(revision, plan, origin_id)
    payload = decode(row["payload_json"])
    payload["content"] = _converted_content(
        decode(revision.payload_json), plan, revision.branch_id,
    )
    summary = decode(row["change_summary_json"])
    if revision.kind == STANDALONE_SAVED_KIND:
        summary["simulation_fingerprint"] = payload["content"]["simulation_slot_match_state"]["fingerprint"]
    return _converted_saved_row(row, payload, summary)


def _copied_boundary(source, plan, manifest):
    row = copy_boundary(source, plan, manifest)
    branch = source.branches[0]
    parent = next(revision for revision in source.revisions
                  if revision.revision_id == branch.saved_head_revision_id)
    payload = decode(row["payload_json"])
    payload["content"] = _converted_content(
        decode(parent.payload_json), plan, branch.branch_id,
    )
    return _converted_saved_row(row, payload, decode(row["change_summary_json"]))


def copied_standalone_snapshot(source, plan, manifest, manifest_digest):
    basis = CopySnapshotBasis(source, plan, manifest, manifest_digest)
    return copy_snapshot_with_history(
        basis, revision_mapper=_copied_revision, boundary_factory=_copied_boundary,
    )


def build_standalone_archive_copy(plan, *, created_at):
    """Copy the exact supported history and add an explicit current-name boundary."""
    _authenticated_plan(plan)
    source = Archive(plan.source_raw)
    validate_standalone_copy_source(source)
    manifest = make_origin_manifest(
        source, plan, created_at=created_at,
        adapter_version=STANDALONE_ADAPTER_VERSION,
    )
    manifest_digest = digest(encode(manifest))
    raw = pack(**copied_standalone_snapshot(source, plan, manifest, manifest_digest))
    derived = Archive(raw)
    return ArchiveCopyCandidate(
        raw=raw,
        archive_digest=derived.raw_digest,
        boundary_revision_id=manifest["copy_revision_id"],
        boundary_audit_id=manifest["copy_audit_id"],
        source_canonical_digest=manifest["source_canonical_digest"],
        origin_manifest_digest=manifest_digest,
    )
