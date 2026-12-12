"""Atomic same-Run history replacement while retaining its identical match.

The caller owns BEGIN IMMEDIATE, current lease fencing, the pinned review,
verified whole-database backup, operation receipt and commit/rollback. This
profile shares metadata identity reservations without broadening the existing
metadata-only installer or introducing any sporting writer.
"""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.domain.run_branch_archive import ArchiveError
from beta_engine.infrastructure.db.models import RunContainerModel
from beta_engine.infrastructure.db.run_branch_archive import install_same_match_history
from beta_engine.infrastructure.db.run_restore_inventory_records import no_check
from beta_engine.infrastructure.db.run_restore_projection import MetadataRestoreError
from beta_engine.infrastructure.db.run_restore_projection_writer import (
    raw_connection, restore_projection_rows, stamp_clean_drafts, validate_installed_history,
)
from beta_engine.infrastructure.db.run_restore_replacement import (
    MetadataReplacement, _finish, _prepare_delete, _review_failure,
)
from beta_engine.infrastructure.db.run_restore_replacement_review import (
    archive_keys, projection_keys, review_candidate, review_external_ids, review_return_keys,
)
from beta_engine.infrastructure.db.run_restore_reservations import reserve_identities
from beta_engine.infrastructure.db.run_restore_standalone_projection import (
    StandaloneSameMatchProjection, read_standalone_projection, validate_standalone_projection,
)
from beta_engine.infrastructure.db.run_restore_standalone_runtime import (
    read_runtime_tables, require_runtime_unchanged, require_same_match,
    validate_live_heads, validate_standalone_source,
)

STANDALONE_RESTORE_PROFILE = "standalone_same_match_existing_run_restore.v1"


@dataclass(frozen=True)
class StandaloneSameMatchReplacement(MetadataReplacement):
    """Same exact reviewed Draft timestamp contract as metadata replacement."""


def _preflight(repository, session, replacement, check):
    connection = raw_connection(session)
    validate_standalone_source(replacement.archive)
    projection = read_standalone_projection(connection, replacement.archive.run.run_id, check=check)
    previous = projection.archive
    require_same_match(previous, replacement.archive)
    review_candidate(connection, projection, replacement.archive, check=check)
    review_external_ids(connection, replacement.archive, check)
    validate_installed_history(repository, session, projection.run_id, check=check)
    validate_live_heads(session, previous, check)
    validate_live_heads(session, replacement.archive, check)
    return projection


def review_standalone_replacement(repository, session, replacement, *, check=None) -> dict:
    checked = check if check is not None else no_check
    try:
        projection = _preflight(repository, session, replacement, checked)
    except (MetadataRestoreError, ArchiveError) as exc:
        return _review_failure(exc)
    return {"can_replace": True, "blockers": [], "target_fingerprint": projection.fingerprint}


def _finish_retained(repository, session, original, check):
    session.flush()
    current = read_runtime_tables(raw_connection(session), original.run_id, check)
    require_runtime_unchanged(original.runtime_tables, current, check)
    return _finish(repository, session, original.run_id, check=check)


def apply_standalone_replacement(repository, session, replacement, *, check=None):
    """Only metadata/history is replaced; all seven sporting tables stay intact."""
    checked = check if check is not None else no_check
    current = _preflight(repository, session, replacement, checked)
    required = archive_keys(replacement.archive)
    _prepare_delete(session, current, required, checked)
    run = session.get(RunContainerModel, current.run_id)
    install_same_match_history(repository, session, replacement.archive, existing_run=run)
    stamp_clean_drafts(session, current.run_id, replacement.draft_updated_at)
    reserve_identities(raw_connection(session), projection_keys(current) | required, checked)
    return _finish_retained(repository, session, current, checked)


def _return_preflight(session, projection, check):
    connection = raw_connection(session)
    validate_standalone_projection(projection, check)
    current = read_standalone_projection(connection, projection.run_id, check=check)
    original_archive = projection.archive
    require_same_match(current.archive, original_archive)
    review_candidate(connection, current, original_archive, check=check)
    review_return_keys(connection, projection, check)
    require_runtime_unchanged(projection.runtime_tables, current.runtime_tables, check)
    validate_live_heads(session, original_archive, check)
    return current


def review_standalone_return(session, projection: StandaloneSameMatchProjection, *, check=None) -> dict:
    checked = check if check is not None else no_check
    try:
        current = _return_preflight(session, projection, checked)
    except (MetadataRestoreError, ArchiveError) as exc:
        failure = _review_failure(exc)
        return {"can_return": False, "blockers": failure["blockers"], "target_fingerprint": None}
    return {"can_return": True, "blockers": [], "target_fingerprint": current.fingerprint}


def return_standalone_projection(repository, session, projection: StandaloneSameMatchProjection, *, check=None):
    """Restore the pinned original metadata projection without rewriting runtime."""
    checked = check if check is not None else no_check
    current = _return_preflight(session, projection, checked)
    required = projection_keys(projection)
    _prepare_delete(session, current, required, checked)
    restore_projection_rows(session, current, projection, check=checked)
    reserve_identities(raw_connection(session), projection_keys(current) | required, checked)
    validate_live_heads(session, projection.archive, checked)
    return _finish_retained(repository, session, current, checked)
