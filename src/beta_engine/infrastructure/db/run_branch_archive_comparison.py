"""Read-only comparison of validated archive and local Saved histories.

A partial archive can carry only a dependency Branch's historical prefix. Its
missing future is unknown, never evidence that the local suffix should disappear.
This is not a comparison of Working Drafts, live state, audits or whole Run data.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from beta_engine.domain.run_branch_archive import FULL_RUN_SCOPE
from beta_engine.infrastructure.db.models import RunBranchModel, RunContainerModel


def _branch_summary(branch, revisions):
    return {
        "display_name": branch.display_name,
        "status": branch.status,
        "saved_head_revision_id": branch.saved_head_revision_id,
        "forked_from_branch_id": branch.forked_from_branch_id,
        "forked_from_saved_revision_id": branch.forked_from_saved_revision_id,
        "revision_count": len(revisions),
    }


def _revision_summary(revision):
    return {
        name: getattr(revision, name)
        for name in (
            "branch_id",
            "sequence",
            "parent_revision_id",
            "kind",
            "payload_schema_version",
            "content_hash_algorithm",
            "content_hash",
            "created_at",
        )
    }


@dataclass(frozen=True)
class _BranchHistory:
    """One side's Branch metadata and its authenticated reachable history."""

    branch: object | None
    revisions: dict

    def summary(self):
        if self.branch is None:
            return None
        return _branch_summary(self.branch, self.revisions)


def _archive_lineage(branch, revisions):
    result = {}
    revision_id = branch.saved_head_revision_id
    # Archive construction already authenticated this closed lineage, including
    # shared pre-fork ancestry. Import preview also validates isolated installation.
    while revision_id is not None:
        revision = revisions[revision_id]
        result[revision_id] = revision
        revision_id = revision.parent_revision_id
    return result


def _revision_order(revision_id, archived, target):
    left, right = archived.get(revision_id), target.get(revision_id)
    sequence = left.sequence if left is not None else right.sequence
    if right is not None:
        sequence = min(sequence, right.sequence)
    return sequence, revision_id


def _revision_verdict(left, right, *, missing_archive_is_unknown):
    if left is None:
        if missing_archive_is_unknown:
            return "unknown", "archive_scope_omits_revision"
        return "different", "target_only"
    if right is None:
        return "different", "archive_only"
    if left == right:
        return "match", "revision_matches"
    return "different", "revision_differs"


def _revision_row(revision_id, archived, target, *, missing_archive_is_unknown):
    left = _revision_summary(archived) if archived is not None else None
    right = _revision_summary(target) if target is not None else None
    status, reason = _revision_verdict(
        left, right, missing_archive_is_unknown=missing_archive_is_unknown,
    )
    return {
        "revision_id": revision_id,
        "status": status,
        "reason": reason,
        "archive": left,
        "target": right,
    }


def _revision_rows(archived, target, *, missing_archive_is_unknown):
    revision_ids = sorted(
        archived.keys() | target.keys(),
        key=lambda revision_id: _revision_order(revision_id, archived, target),
    )
    return [
        _revision_row(
            revision_id, archived.get(revision_id), target.get(revision_id),
            missing_archive_is_unknown=missing_archive_is_unknown,
        )
        for revision_id in revision_ids
    ]


def _archive_branch_coverage(branch, complete):
    if complete:
        return "complete"
    if branch is None:
        return "omitted"
    if branch.role == "dependency":
        return "dependency_prefix"
    return "complete"


def _branch_verdict(left, right, revisions, coverage):
    if left is None:
        if coverage == "omitted":
            return "unknown", "archive_scope_omits_branch"
        return "different", "target_only"
    if right is None:
        return "different", "archive_only"
    if any(row["status"] == "different" for row in revisions):
        return "different", "saved_history_differs"
    if coverage == "dependency_prefix":
        # The source's actual HEAD and live metadata need not be represented by
        # this retained ancestor. Do not compare it as a complete Branch state.
        return "unknown", "archive_dependency_prefix"
    if left != right:
        return "different", "saved_history_differs"
    return "match", "available_history_matches"


def _branch_row(archived, target, complete):
    coverage = _archive_branch_coverage(archived.branch, complete)
    revisions = _revision_rows(
        archived.revisions, target.revisions,
        missing_archive_is_unknown=coverage != "complete",
    )
    left, right = archived.summary(), target.summary()
    status, reason = _branch_verdict(left, right, revisions, coverage)
    owner = archived.branch if archived.branch is not None else target.branch
    return {
        "branch_id": owner.branch_id,
        "status": status,
        "reason": reason,
        "archive": left,
        "target": right,
        "revisions": revisions,
    }


def _target_branch_roster(session, run_id):
    return {
        branch.branch_id: branch
        for branch in session.scalars(
            select(RunBranchModel).where(RunBranchModel.run_id == run_id)
        )
    }


def _target_lineage(repository, session, branch):
    if branch is None:
        return {}
    # Uses the existing v1/v2 hash, owner and lineage verifier. No clean
    # draft/export requirement and no writes or target installation.
    lineage = repository._validated_branch_revision_lineage_in_session(
        session=session, branch=branch, payload_revision_ids=frozenset(),
    )
    return {revision.revision_id: revision for revision in lineage}


def _compared_branches(repository, session, archive):
    archived_branches = {branch.branch_id: branch for branch in archive.branches}
    archived_revisions = {revision.revision_id: revision for revision in archive.revisions}
    target_branches = _target_branch_roster(session, archive.run.run_id)
    complete = archive.envelope.scope == FULL_RUN_SCOPE
    rows = []
    for branch_id in sorted(archived_branches.keys() | target_branches.keys()):
        archived, target = archived_branches.get(branch_id), target_branches.get(branch_id)
        archived_history = _archive_lineage(archived, archived_revisions) if archived else {}
        rows.append(_branch_row(
            _BranchHistory(archived, archived_history),
            _BranchHistory(target, _target_lineage(repository, session, target)),
            complete,
        ))
    return rows


def _comparison_status(branches, complete):
    statuses = {branch["status"] for branch in branches}
    if "different" in statuses:
        return "different"
    if not complete or "unknown" in statuses:
        return "unknown"
    return "match"


def compare_same_run(repository, session, archive):
    """Compare only an exact Run identity, in the caller's read transaction.

    A name collision is never permission to read another Run's history. Existing
    target integrity failures propagate through the normal API error boundary;
    unknown is reserved for information the archive deliberately does not carry.
    """
    run = session.get(RunContainerModel, archive.run.run_id)
    if run is None:
        return None
    complete = archive.envelope.scope == FULL_RUN_SCOPE
    branches = _compared_branches(repository, session, archive)
    return {
        "schema_version": "run_archive_same_run_comparison.v1",
        "run_id": run.run_id,
        "archive_display_name": archive.run.display_name,
        "target_display_name": run.display_name,
        "archive_scope_complete": complete,
        "status": _comparison_status(branches, complete),
        "branches": branches,
    }
