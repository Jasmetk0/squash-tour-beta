"""Read-only comparison of validated archive and local Saved histories.

A partial archive can carry only a dependency Branch's historical prefix. Its
missing future is unknown, never evidence that the local suffix should disappear.
This is not a comparison of Working Drafts, live state, audits or whole Run data.
"""

from __future__ import annotations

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


def _branch_verdict(
    left, right, *, complete, dependency_prefix, has_revision_difference,
):
    if left is None:
        if complete:
            return "different", "target_only"
        return "unknown", "archive_scope_omits_branch"
    if right is None:
        return "different", "archive_only"
    if has_revision_difference:
        return "different", "saved_history_differs"
    if dependency_prefix:
        # The source's actual HEAD and live metadata need not be represented by
        # this retained ancestor. Do not compare it as a complete Branch state.
        return "unknown", "archive_dependency_prefix"
    if left != right:
        return "different", "saved_history_differs"
    return "match", "available_history_matches"


def _branch_row(branch_id, archived, target, archived_history, target_history, complete):
    dependency_prefix = archived is not None and archived.role == "dependency" and not complete
    missing_archive_is_unknown = dependency_prefix or (archived is None and not complete)
    revisions = _revision_rows(
        archived_history, target_history,
        missing_archive_is_unknown=missing_archive_is_unknown,
    )
    left = _branch_summary(archived, archived_history) if archived is not None else None
    right = _branch_summary(target, target_history) if target is not None else None
    status, reason = _branch_verdict(
        left, right, complete=complete, dependency_prefix=dependency_prefix,
        has_revision_difference=any(row["status"] == "different" for row in revisions),
    )
    return {
        "branch_id": branch_id,
        "status": status,
        "reason": reason,
        "archive": left,
        "target": right,
        "revisions": revisions,
    }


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
    archived_branches = {branch.branch_id: branch for branch in archive.branches}
    archived_revisions = {revision.revision_id: revision for revision in archive.revisions}
    target_branches = {
        branch.branch_id: branch
        for branch in session.scalars(
            select(RunBranchModel).where(RunBranchModel.run_id == run.run_id)
        )
    }
    branches = []
    for branch_id in sorted(archived_branches.keys() | target_branches.keys()):
        archived, target = archived_branches.get(branch_id), target_branches.get(branch_id)
        archived_history = _archive_lineage(archived, archived_revisions) if archived else {}
        target_history = {}
        if target is not None:
            # Uses the existing v1/v2 hash, owner and lineage verifier. No clean
            # draft/export requirement and no writes or target installation.
            lineage = repository._validated_branch_revision_lineage_in_session(
                session=session, branch=target, payload_revision_ids=frozenset(),
            )
            target_history = {revision.revision_id: revision for revision in lineage}
        branches.append(_branch_row(
            branch_id, archived, target, archived_history, target_history, complete,
        ))
    statuses = {branch["status"] for branch in branches}
    status = (
        "different" if "different" in statuses
        else "unknown" if not complete or "unknown" in statuses
        else "match"
    )
    return {
        "schema_version": "run_archive_same_run_comparison.v1",
        "run_id": run.run_id,
        "archive_display_name": archive.run.display_name,
        "target_display_name": run.display_name,
        "archive_scope_complete": complete,
        "status": status,
        "branches": branches,
    }
