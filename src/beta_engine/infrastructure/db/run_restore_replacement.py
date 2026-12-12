"""Confirmed, transaction-owned metadata Run replacement and scoped return.

The application owns BEGIN IMMEDIATE, current lease fencing, the pinned review,
durable safety backup, receipt replay and commit/rollback. This adapter does no
bootstrap or implicit commit. It never replaces another Run or global journals.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from beta_engine.domain.run_archive_copy_metadata_source import validate_metadata_copy_source
from beta_engine.domain.run_branch_archive import Archive, ArchiveError
from beta_engine.infrastructure.db.models import RunContainerModel
from beta_engine.infrastructure.db.run_branch_archive import install_archive
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory
from beta_engine.infrastructure.db.run_restore_inventory_records import blocker, no_check
from beta_engine.infrastructure.db.run_restore_projection import (
    MetadataRestoreError, MetadataRunProjection, read_metadata_projection, validate_projection,
)
from beta_engine.infrastructure.db.run_restore_projection_writer import (
    delete_metadata, raw_connection, restore_projection_rows, stamp_clean_drafts,
    validate_installed_history,
)
from beta_engine.infrastructure.db.run_restore_replacement_review import (
    archive_keys, projection_keys, review_candidate, review_external_ids, review_return_keys,
)
from beta_engine.infrastructure.db.run_restore_reservations import (
    ensure_reservations, release_identities, reserve_identities,
)


@dataclass(frozen=True)
class MetadataReplacement:
    archive: Archive
    draft_updated_at: str

    def __post_init__(self):
        try:
            value = datetime.strptime(self.draft_updated_at, "%Y-%m-%d %H:%M:%S")
            valid = value.strftime("%Y-%m-%d %H:%M:%S") == self.draft_updated_at
        except (ValueError, TypeError):
            valid = False
        if not valid:
            raise MetadataRestoreError("invalid_restore_time", "Use the exact reviewed UTC Draft timestamp")


def _check_callback(check):
    return no_check if check is None else check


def _preflight(repository, session, replacement: MetadataReplacement, check):
    connection = raw_connection(session)
    validate_metadata_copy_source(replacement.archive)
    projection = read_metadata_projection(connection, replacement.archive.run.run_id, check=check)
    review_candidate(connection, projection, replacement.archive, check=check)
    review_external_ids(connection, replacement.archive, check)
    validate_installed_history(repository, session, projection.run_id, check=check)
    return projection


def _review_failure(exc) -> dict:
    issues = getattr(exc, "blockers", ())
    if not issues:
        issues = (blocker(getattr(exc, "code", "unsupported_metadata_restore"), "runs", str(exc)),)
    return {"can_replace": False, "blockers": list(issues), "target_fingerprint": None}


def review_metadata_replacement(repository, session, replacement, *, check=None) -> dict:
    """Read-only in the caller's exact snapshot; no guards or schema are created."""
    checked = _check_callback(check)
    try:
        projection = _preflight(repository, session, replacement, checked)
    except (MetadataRestoreError, ArchiveError) as exc:
        return _review_failure(exc)
    return {"can_replace": True, "blockers": [], "target_fingerprint": projection.fingerprint}


def _prepare_delete(session, current, required, check) -> None:
    connection = raw_connection(session)
    ensure_reservations(connection, check)
    reserve_identities(connection, projection_keys(current), check)
    delete_metadata(session, current.run_id, check)
    # DELETE guards intentionally re-seal old identities. Release after DELETE,
    # and only the explicit same-Run keys needed by this checked operation.
    release_identities(connection, required, check)


def _finish(repository, session, run_id, *, check):
    session.flush()
    validate_installed_history(repository, session, run_id, check=check)
    inventory = read_run_restore_inventory(raw_connection(session), run_id, check=check)
    if not inventory.coverage_complete:
        raise MetadataRestoreError(
            "incomplete_restore_coverage", "Installed metadata lost ownership coverage",
            blockers=inventory.to_dict()["blockers"],
        )
    return inventory


def apply_metadata_replacement(repository, session, replacement, *, check=None):
    """Apply the checked archive; any error must roll back this whole transaction."""
    checked = _check_callback(check)
    current = _preflight(repository, session, replacement, checked)
    required = archive_keys(replacement.archive)
    _prepare_delete(session, current, required, checked)
    run = session.get(RunContainerModel, current.run_id)
    install_archive(repository, session, replacement.archive, existing_run=run)
    stamp_clean_drafts(session, current.run_id, replacement.draft_updated_at)
    reserve_identities(raw_connection(session), projection_keys(current) | required, checked)
    return _finish(repository, session, current.run_id, check=checked)


def _return_preflight(session, projection: MetadataRunProjection, check):
    connection = raw_connection(session)
    validate_projection(projection, check)
    current = read_metadata_projection(connection, projection.run_id, check=check)
    review_candidate(connection, current, projection.archive, check=check)
    review_return_keys(connection, projection, check)
    return current


def review_metadata_return(session, projection: MetadataRunProjection, *, check=None) -> dict:
    """Check the same live return gates without deleting, installing or reserving."""
    checked = _check_callback(check)
    try:
        current = _return_preflight(session, projection, checked)
    except (MetadataRestoreError, ArchiveError) as exc:
        failure = _review_failure(exc)
        return {
            "can_return": False, "blockers": failure["blockers"],
            "target_fingerprint": None,
        }
    return {"can_return": True, "blockers": [], "target_fingerprint": current.fingerprint}


def return_metadata_projection(repository, session, projection: MetadataRunProjection, *, check=None):
    """Restore original raw target rows; other Runs and spent namespaces survive."""
    checked = _check_callback(check)
    current = _return_preflight(session, projection, checked)
    required = projection_keys(projection)
    _prepare_delete(session, current, required, checked)
    restore_projection_rows(session, current, projection, check=checked)
    reserve_identities(raw_connection(session), projection_keys(current) | required, checked)
    return _finish(repository, session, current.run_id, check=checked)
