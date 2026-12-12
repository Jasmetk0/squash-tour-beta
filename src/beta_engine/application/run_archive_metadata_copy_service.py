"""Read-only preparation of the first supported, independently restorable copy.

Preparation creates an in-memory archive, never a target Run or approval receipt.
Both source and candidate pass the production isolated installer before any
target namespace is queried. A later explicit-confirmation operation must bind
the candidate bytes, this review and the user-approved name/time.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text

from beta_engine.application.run_archive_copy_planning_service import (
    CopyTargetConflict,
    target_copy_conflicts,
)
from beta_engine.domain.run_archive_copy_identity import (
    ArchiveCopyIdentityPlan,
    plan_archive_copy_identities,
)
from beta_engine.domain.run_archive_copy_metadata import (
    ArchiveCopyCandidate,
    build_metadata_only_archive_copy,
)
from beta_engine.domain.run_branch_archive import Archive, digest, encode
from beta_engine.infrastructure.db.run_branch_archive import validate_in_isolated_database


@dataclass(frozen=True)
class MetadataArchiveCopy:
    """Pure candidate; production isolated validation is a separate required step."""

    plan: ArchiveCopyIdentityPlan
    candidate: ArchiveCopyCandidate


def build_metadata_copy(raw, *, command_id, target_display_name, created_at):
    plan = plan_archive_copy_identities(
        raw, command_id=command_id, target_display_name=target_display_name,
    )
    candidate = build_metadata_only_archive_copy(plan, created_at=created_at)
    return MetadataArchiveCopy(plan, candidate)


def validate_metadata_copy(copy):
    """Authenticate both original and derived activation without target writes."""
    validate_in_isolated_database(Archive(copy.plan.source_raw))
    validate_in_isolated_database(Archive(copy.candidate.raw))


@dataclass(frozen=True)
class PreparedMetadataArchiveCopy:
    plan: ArchiveCopyIdentityPlan
    candidate: ArchiveCopyCandidate
    target_conflicts: tuple[CopyTargetConflict, ...]

    def _descriptor(self):
        return {
            "schema_version": "run_archive_metadata_copy_preparation.v1",
            "stage": "metadata_copy_prepared",
            "plan": self.plan.to_dict(),
            "candidate": {
                "archive_digest": self.candidate.archive_digest,
                "archive_size_bytes": len(self.candidate.raw),
                "boundary_revision_id": self.candidate.boundary_revision_id,
                "boundary_audit_id": self.candidate.boundary_audit_id,
                "source_canonical_digest": self.candidate.source_canonical_digest,
                "origin_manifest_digest": self.candidate.origin_manifest_digest,
            },
            "target_conflicts": [item.to_dict() for item in self.target_conflicts],
            "confirmation_available": False,
        }

    @property
    def fingerprint(self):
        return digest(encode(self._descriptor()))

    def to_dict(self):
        return {**self._descriptor(), "preview_fingerprint": self.fingerprint}


@dataclass
class RunArchiveMetadataCopyService:
    repository: object

    def prepare(self, raw, *, command_id, target_display_name, created_at):
        copy = build_metadata_copy(
            raw, command_id=command_id, target_display_name=target_display_name,
            created_at=created_at,
        )
        validate_metadata_copy(copy)
        derived = Archive(copy.candidate.raw)
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            target_conflicts = target_copy_conflicts(
                session, copy.plan, prepared_archive=derived,
            )
        return PreparedMetadataArchiveCopy(copy.plan, copy.candidate, target_conflicts)
