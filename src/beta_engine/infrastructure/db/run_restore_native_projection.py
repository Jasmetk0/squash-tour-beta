"""Read the closed native Run projection and retain every live sporting row."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from beta_engine.domain.run_branch_archive import Archive, ArchiveError, decode, encode
from beta_engine.domain.run_restore_native_history import require_native, validate_native_history
from beta_engine.infrastructure.db.run_branch_archive import _validate_run_envelope
from beta_engine.infrastructure.db.run_branch_archive_components import capture_content, validate_components
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory
from beta_engine.infrastructure.db.run_restore_inventory_records import RawTable, SnapshotReader, no_check
from beta_engine.infrastructure.db.run_restore_inventory_registry import TABLE_COLUMNS
from beta_engine.infrastructure.db.run_restore_metadata_archive import archive_from_projection
from beta_engine.infrastructure.db.run_restore_native_prospects import require_retained_native_prospects
from beta_engine.infrastructure.db.run_restore_projection import (
    MetadataRestoreError, MetadataRunProjection, _ALLOWED_TABLES, _read_tables, _require_coverage, validate_projection,
)
from beta_engine.infrastructure.db.run_restore_projection_writer import validate_installed_history

# These are the observed live component families of the original Branch.
# Native fork state is the immutable Saved aggregate, not another live writer.
SPORTING_TABLES = (
    "calendar_player_sporting_checkpoints", "calendar_standalone_matches",
    "calendar_tour_authorities", "initial_world_states", "player_health_week_states",
    "player_lifecycle_week_states", "run_package_states",
)
RETAINED_NATIVE_TABLES = (*SPORTING_TABLES, "run_prospects", "run_package_application_receipts")
_ALLOWED_NATIVE_TABLES = _ALLOWED_TABLES | frozenset(RETAINED_NATIVE_TABLES)


@dataclass(frozen=True)
class NativeViewerProjection(MetadataRunProjection):
    retained: tuple[RawTable, ...]


def _check_scope(inventory):
    _require_coverage(inventory)
    for row in inventory.to_dict()["tables"]:
        require_native(not row["row_count"] or row["table"] in _ALLOWED_NATIVE_TABLES,
                       "Unsupported native live table: " + row["table"])


def _require_ordinary_owners(retained, original):
    for table in retained:
        if table.name in SPORTING_TABLES:
            require_native(all(row["branch_id"] == original for row in table.dictionaries()),
                           "Unexpected live component owner in " + table.name)


def _review_package_receipts(projection, archive, original, check):
    from beta_engine.application.run_package_service import RunPackageConflictError, _load_receipt_result

    by_id = {row.revision_id: row for row in archive.revisions}
    table = next(row for row in projection.retained if row.name == "run_package_application_receipts")
    for row in table.dictionaries():
        check()
        require_native(row["branch_id"] == original, "Unexpected Package receipt owner")
        try:
            _load_receipt_result(SimpleNamespace(**row), run_id=archive.run.run_id, branch_id=original)
        except RunPackageConflictError as exc:
            require_native(False, str(exc))
        preview = decode(row["payload_json"]).get("preview")
        require_native(type(preview) is dict and preview.get("run_id") == archive.run.run_id
                       and preview.get("branch_id") == original,
                       "Package receipt preview has unknown or foreign ownership")
        revision = by_id.get(preview.get("saved_head_revision_id"))
        require_native(revision is not None and revision.branch_id == original,
                       "Native recovery would remove a retained Package receipt source")


def read_native_viewer_projection(connection, run_id, *, check=None):
    checked = check if check is not None else no_check
    inventory = read_run_restore_inventory(connection, run_id, check=checked)
    _check_scope(inventory)
    tables = _read_tables(connection, run_id, checked)
    reader = SnapshotReader(connection, TABLE_COLUMNS, checked)
    retained = tuple(reader.owned(table, "run_id", run_id) for table in RETAINED_NATIVE_TABLES)
    try:
        raw = archive_from_projection(tables, checked)
        projection = NativeViewerProjection(run_id, inventory, tables, raw, retained)
        validate_projection(projection, checked)
        archive = projection.archive
        original = validate_native_history(archive, check=checked)
        _require_ordinary_owners(retained, original)
        require_retained_native_prospects(connection, archive, check=checked)
        _review_package_receipts(projection, archive, original, checked)
        return projection
    except (ArchiveError, MetadataRestoreError):
        raise
    except (KeyError, ValueError, TypeError) as exc:
        require_native(False, "Unsupported native physical projection: " + str(exc))


def validate_native_heads(repository, session, projection, archive, check):
    """Native aggregate authority is validated by the actual repository lineage."""
    original = validate_native_history(archive, check=check)
    _validate_run_envelope(archive)
    require_retained_native_prospects(session.connection().connection.driver_connection, archive, check=check)
    _review_package_receipts(projection, archive, original, check)
    by_id = {row.revision_id: row for row in archive.revisions}
    for revision in archive.revisions:
        check()
        validate_components(decode(revision.payload_json), run_id=archive.run.run_id, branch_id=revision.branch_id)
    ordinary = next(row for row in archive.branches if row.branch_id == original)
    head = by_id[ordinary.saved_head_revision_id]
    require_native(head.branch_id == original, "Original native Branch must own its Saved HEAD")
    payload = decode(head.payload_json)
    actual = capture_content(session, payload, run_id=archive.run.run_id, branch_id=original)
    require_native(encode(actual) == encode(payload["content"]),
                   "Original Branch live components differ from the authenticated Saved HEAD")
    # The repository authenticates the currently installed graph and original
    # native source dependencies. The incoming prefix has been independently
    # installed, and every retained revision/audit matches that actual graph.
    validate_installed_history(repository, session, projection.run_id, check=check)


def require_retained_unchanged(before, after, check):
    require_native(tuple(row.name for row in before.retained) == tuple(row.name for row in after.retained),
                   "Native retained table scope changed")
    for left, right in zip(before.retained, after.retained, strict=True):
        check()
        require_native(left.evidence("retained", check) == right.evidence("retained", check),
                       "Native retained raw rows changed: " + left.name)
