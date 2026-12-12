"""Targeted native Viewer-prefix recovery: never rewrite sporting authority.

Only later ordinary Viewer Saved rows/audits, the Viewer pointer, Branch HEADs
and Working Draft metadata are changed. All immutable original sporting rows,
the native fork aggregate, prospect catalog, package receipts and preferences
stay physically in place. The outer command owns the verified backup, pinned
review, BEGIN IMMEDIATE, lease fencing and durable receipt.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import delete

from beta_engine.domain.run_branch_archive import ArchiveError
from beta_engine.domain.run_restore_native_history import require_native, require_native_viewer_prefix
from beta_engine.infrastructure.db.models import BranchRevisionAuditEventModel, BranchSavedRevisionModel
from beta_engine.infrastructure.db.run_restore_inventory_records import RawTable, no_check, quote_identifier
from beta_engine.infrastructure.db.run_restore_native_projection import (
    read_native_viewer_projection, require_retained_unchanged, validate_native_heads,
)
from beta_engine.infrastructure.db.run_restore_projection import MetadataRestoreError
from beta_engine.infrastructure.db.run_restore_projection_writer import _insert_raw, raw_connection
from beta_engine.infrastructure.db.run_restore_replacement import MetadataReplacement, _finish, _review_failure
from beta_engine.infrastructure.db.run_restore_replacement_review import (
    archive_keys, projection_keys, review_candidate, review_external_ids, review_return_keys,
)
from beta_engine.infrastructure.db.run_restore_reservations import (
    ensure_reservations, release_identities, reserve_identities,
)


@dataclass(frozen=True)
class NativeViewerReplacement(MetadataReplacement):
    """Keep the original timestamp and review-pin contract."""


def _preflight(repository, session, replacement, check):
    connection = raw_connection(session)
    current = read_native_viewer_projection(connection, replacement.archive.run.run_id, check=check)
    suffix = require_native_viewer_prefix(replacement.archive, current.archive, check=check)
    review_candidate(connection, current, replacement.archive, check=check)
    review_external_ids(connection, replacement.archive, check)
    validate_native_heads(repository, session, current, replacement.archive, check)
    return current, suffix


def review_native_viewer_replacement(repository, session, replacement, *, check=None):
    checked = check if check is not None else no_check
    try:
        projection, _ = _preflight(repository, session, replacement, checked)
    except (MetadataRestoreError, ArchiveError) as exc:
        return _review_failure(exc)
    return {"can_replace": True, "blockers": [], "target_fingerprint": projection.fingerprint}


def _remove_viewer_suffix(session, run_id, suffix):
    for revision_id in reversed(suffix):
        session.execute(delete(BranchRevisionAuditEventModel).where(
            BranchRevisionAuditEventModel.run_id == run_id,
            BranchRevisionAuditEventModel.saved_revision_id == revision_id,
        ), execution_options={"synchronize_session": "fetch"})
        session.execute(delete(BranchSavedRevisionModel).where(
            BranchSavedRevisionModel.run_id == run_id,
            BranchSavedRevisionModel.revision_id == revision_id,
        ), execution_options={"synchronize_session": "fetch"})


def _point_to_heads(session, archive):
    connection = session.connection()
    connection.exec_driver_sql("UPDATE main.runs SET official_branch_id=? WHERE run_id=?",
                               (archive.run.viewer_branch_id, archive.run.run_id))
    for branch in archive.branches:
        connection.exec_driver_sql(
            "UPDATE main.run_branches SET saved_head_revision_id=? WHERE run_id=? AND branch_id=?",
            (branch.saved_head_revision_id, archive.run.run_id, branch.branch_id),
        )


def _clean_drafts(session, archive, stamp, original):
    for row in original.table("branch_working_drafts").dictionaries():
        require_native(row["draft_version"] < 2**63 - 1, "Native Draft version cannot advance")
    for branch in archive.branches:
        session.connection().exec_driver_sql(
            "UPDATE main.branch_working_drafts SET base_revision_id=?, status='clean', "
            "change_count=0, changes_json='[]', draft_version=draft_version+1, updated_at=? "
            "WHERE run_id=? AND branch_id=?",
            (branch.saved_head_revision_id, stamp, archive.run.run_id, branch.branch_id),
        )


def _finish_native(repository, session, before, archive, check):
    session.expire_all()
    current = read_native_viewer_projection(raw_connection(session), before.run_id, check=check)
    require_retained_unchanged(before, current, check)
    require_native_viewer_prefix(archive, current.archive, check=check)
    require_native_viewer_prefix(current.archive, archive, check=check)
    require_native(current.archive.run.viewer_branch_id == archive.run.viewer_branch_id,
                   "Installed native Viewer differs from the reviewed archive")
    validate_native_heads(repository, session, current, archive, check)
    return _finish(repository, session, before.run_id, check=check)


def apply_native_viewer_replacement(repository, session, replacement, *, check=None):
    checked = check if check is not None else no_check
    current, suffix = _preflight(repository, session, replacement, checked)
    connection = raw_connection(session)
    ensure_reservations(connection, checked)
    reserve_identities(connection, projection_keys(current), checked)
    _remove_viewer_suffix(session, current.run_id, suffix)
    _point_to_heads(session, replacement.archive)
    _clean_drafts(session, replacement.archive, replacement.draft_updated_at, current)
    return _finish_native(repository, session, current, replacement.archive, checked)


def _return_preflight(repository, session, projection, check):
    connection = raw_connection(session)
    current = read_native_viewer_projection(connection, projection.run_id, check=check)
    suffix = require_native_viewer_prefix(current.archive, projection.archive, check=check)
    require_retained_unchanged(projection, current, check)
    review_candidate(connection, current, projection.archive, check=check)
    review_return_keys(connection, projection, check)
    validate_native_heads(repository, session, current, projection.archive, check)
    return current, suffix


def review_native_viewer_return(session, projection, *, check=None):
    checked = check if check is not None else no_check
    # The review uses the same immutable and physical gates. The actual
    # repository-lineage check runs again in the confirmed writer.
    try:
        connection = raw_connection(session)
        current = read_native_viewer_projection(connection, projection.run_id, check=checked)
        require_native_viewer_prefix(current.archive, projection.archive, check=checked)
        require_retained_unchanged(projection, current, checked)
        review_candidate(connection, current, projection.archive, check=checked)
        review_return_keys(connection, projection, check=checked)
    except (MetadataRestoreError, ArchiveError) as exc:
        failure = _review_failure(exc)
        return {"can_return": False, "blockers": failure["blockers"], "target_fingerprint": None}
    return {"can_return": True, "blockers": [], "target_fingerprint": current.fingerprint}


def _suffix_rows(projection, table_name, suffix):
    table = projection.table(table_name)
    index = table.columns.index("revision_id" if table_name == "branch_saved_revisions" else "saved_revision_id")
    rows = tuple(row for row in table.rows if row[index] in suffix)
    return RawTable(table.name, table.columns, rows)


def _restore_drafts(session, projection):
    table = projection.table("branch_working_drafts")
    for row in table.dictionaries():
        names = [name for name in table.columns if name not in {"draft_id", "run_id", "branch_id"}]
        assignments = ", ".join(quote_identifier(name) + "=?" for name in names)
        values = tuple(row[name] for name in names) + (row["run_id"], row["branch_id"], row["draft_id"])
        result = session.connection().exec_driver_sql(
            "UPDATE main.branch_working_drafts SET " + assignments
            + " WHERE run_id=? AND branch_id=? AND draft_id=?", values,
        )
        require_native(result.rowcount == 1, "Original native Working Draft identity changed")


def return_native_viewer_projection(repository, session, projection, *, check=None):
    checked = check if check is not None else no_check
    current, suffix = _return_preflight(repository, session, projection, checked)
    connection = raw_connection(session)
    ensure_reservations(connection, checked)
    required = {key for key in projection_keys(projection) - projection_keys(current)
                if key.namespace in {"branch_saved_revisions", "branch_revision_audit_events"}}
    release_identities(connection, required, checked)
    for table in ("branch_saved_revisions", "branch_revision_audit_events"):
        _insert_raw(session, _suffix_rows(projection, table, suffix), checked)
    _point_to_heads(session, projection.archive)
    _restore_drafts(session, projection)
    reserve_identities(connection, projection_keys(projection) | projection_keys(current), checked)
    return _finish_native(repository, session, current, projection.archive, checked)
