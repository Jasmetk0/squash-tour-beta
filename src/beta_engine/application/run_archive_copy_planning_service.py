"""Read-only namespace review for a future, explicitly confirmed archive copy.

This service produces identity-planning evidence only. A copy boundary, payload
remapping and durable exportable provenance are required before target writes.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from sqlalchemy import text

from beta_engine.domain.run_archive_copy_identity import (
    ArchiveCopyIdentityPlan,
    plan_archive_copy_identities,
)
from beta_engine.domain.run_branch_archive import Archive, digest, encode
from beta_engine.infrastructure.db.models import BranchWorkingDraftModel
from beta_engine.infrastructure.db.run_branch_archive import (
    conflicts,
    _spent_identity_conflicts,
    validate_in_isolated_database,
)

from beta_engine.infrastructure.db.run_restore_reservations import ReservedIdentity


@dataclass(frozen=True)
class CopyTargetConflict:
    code: str
    identity: str
    area: str | None = None

    def to_dict(self):
        result = {"code": self.code, "identity": self.identity}
        if self.area is not None:
            result["area"] = self.area
        return result


@dataclass(frozen=True)
class ArchiveCopyPlanningPreview:
    plan: ArchiveCopyIdentityPlan
    target_conflicts: tuple[CopyTargetConflict, ...]

    def _descriptor(self):
        return {
            "schema_version": "run_archive_copy_identity_preview.v1",
            "stage": "identity_planning_only",
            "plan": self.plan.to_dict(),
            "target_conflicts": [item.to_dict() for item in self.target_conflicts],
            "confirmation_available": False,
        }

    @property
    def fingerprint(self):
        return digest(encode(self._descriptor()))

    def to_dict(self):
        return {**self._descriptor(), "preview_fingerprint": self.fingerprint}


def _identity_rows(plan, kind, field):
    return tuple(
        SimpleNamespace(**{field: target_id})
        for target_id in plan.mapping_for(kind).values()
    )


def _conflict_inventory(plan):
    """Supply only namespace keys to the existing read-only conflict scanner."""
    return SimpleNamespace(
        run=SimpleNamespace(
            run_id=plan.target_id("run", plan.source_run_id),
            display_name=plan.target_display_name,
        ),
        branches=_identity_rows(plan, "branch", "branch_id"),
        revisions=_identity_rows(plan, "revision", "revision_id"),
        audits=_identity_rows(plan, "audit", "audit_event_id"),
        checkpoints=_identity_rows(plan, "checkpoint", "checkpoint_id"),
    )


def target_copy_conflicts(session, plan, *, prepared_archive=None):
    """Review all namespace keys, including a prepared copy's new boundary."""
    inventory = prepared_archive if prepared_archive is not None else _conflict_inventory(plan)
    rows = conflicts(session, inventory)
    # The existing scanner also checks fresh clean drafts that its importer
    # derives from target Branch IDs. Historical draft references have separate
    # mapped identities and must not collide with an existing mutable draft.
    for target_id in plan.mapping_for("draft").values():
        if session.get(BranchWorkingDraftModel, target_id) is not None:
            rows.append({
                "code": "planned_draft_identity_exists",
                "identity": target_id,
                "area": BranchWorkingDraftModel.__tablename__,
            })
    keys = {ReservedIdentity("branch_working_drafts", identity, inventory.run.run_id)
            for identity in plan.mapping_for("draft").values()}
    _spent_identity_conflicts(session, keys, rows)
    unique = {
        (row["code"], row["identity"], row.get("area")) for row in rows
    }
    return tuple(
        CopyTargetConflict(*row)
        for row in sorted(unique, key=lambda row: (row[0], row[1], row[2] or ""))
    )


@dataclass
class RunArchiveCopyPlanningService:
    repository: object

    def preview(self, raw, *, command_id, target_display_name):
        plan = plan_archive_copy_identities(
            raw, command_id=command_id, target_display_name=target_display_name,
        )
        # The pure identity kernel authenticates the closed archive graph.
        # Prove physical source installation using existing component/audit/
        # Viewer validators before querying the real target namespace.
        validate_in_isolated_database(Archive(plan.source_raw))
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            target_conflicts = target_copy_conflicts(session, plan)
        return ArchiveCopyPlanningPreview(plan, target_conflicts)
