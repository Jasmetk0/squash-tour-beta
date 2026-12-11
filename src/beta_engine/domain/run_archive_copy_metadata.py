"""Prepare an installable metadata-only copy; this function never writes a DB.

Callers must authenticate production source replay, check target collisions and
validate the returned candidate through the production isolated installer. A
prepared candidate is not an approval token or a confirmed copy operation.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from beta_engine.domain.run_archive_copy_identity import (
    ArchiveCopyIdentityPlan, plan_archive_copy_identities,
)
from beta_engine.domain.run_archive_copy_metadata_source import (
    require, validate_metadata_copy_source,
)
from beta_engine.domain.run_archive_copy_metadata_transform import copied_snapshot
from beta_engine.domain.run_archive_copy_origin import make_origin_manifest
from beta_engine.domain.run_branch_archive import Archive, digest, encode, pack


@dataclass(frozen=True)
class ArchiveCopyCandidate:
    raw: bytes = field(repr=False)
    archive_digest: str
    boundary_revision_id: str
    boundary_audit_id: str
    source_canonical_digest: str
    origin_manifest_digest: str


def _authenticated_plan(plan):
    require(isinstance(plan, ArchiveCopyIdentityPlan),
            "Copy conversion requires an immutable identity plan",
            code="invalid_copy_identity_plan")
    rebuilt = plan_archive_copy_identities(
        plan.source_raw,
        command_id=plan.command_id,
        target_display_name=plan.target_display_name,
    )
    require(plan == rebuilt, "Copy plan differs from its actual source bytes",
            code="invalid_copy_identity_plan")


def build_metadata_only_archive_copy(plan, *, created_at):
    """Preserve historical metadata and append one explicit current-name boundary."""
    _authenticated_plan(plan)
    source = Archive(plan.source_raw)
    validate_metadata_copy_source(source)
    manifest = make_origin_manifest(source, plan, created_at=created_at)
    manifest_digest = digest(encode(manifest))
    raw = pack(**copied_snapshot(source, plan, manifest, manifest_digest))
    # Includes the new schema, graph and actual origin checks; never bypass them.
    derived = Archive(raw)
    return ArchiveCopyCandidate(
        raw=raw,
        archive_digest=derived.raw_digest,
        boundary_revision_id=manifest["copy_revision_id"],
        boundary_audit_id=manifest["copy_audit_id"],
        source_canonical_digest=manifest["source_canonical_digest"],
        origin_manifest_digest=manifest_digest,
    )
