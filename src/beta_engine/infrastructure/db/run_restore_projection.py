"""Raw, immutable metadata projection retained by a verified SQLite backup.

The projection contains the original current Draft and preferences. It is not a
portable archive: it is used only for a scoped return to this same Run. The
ordinary full archive reconstructed from its Saved rows authenticates history;
it deliberately does not pretend the dirty Draft was Saved.
"""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.domain.run_branch_archive import Archive, ArchiveError, decode
from beta_engine.domain.run_revisions import (
    RUN_WORKING_DRAFT_SCHEMA_VERSION, SAVED_REVISION_FORK_WORKING_DRAFT_SCHEMA_VERSION,
    WORKING_DRAFT_SCHEMA_VERSION, viewer_branch_id_from_changes,
)
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    RawTable, RunRestoreInventory, SnapshotReader, blocker, no_check,
)
from beta_engine.infrastructure.db.run_restore_inventory_registry import TABLE_COLUMNS, TABLE_SCOPES

REPLACED_TABLES = (
    "branch_revision_audit_events", "branch_saved_revision_checkpoints",
    "branch_working_drafts", "branch_states", "branch_saved_revisions", "run_branches",
)
PREFERENCE_TABLES = ("run_follows", "run_notification_states")
RETAINED_TABLES = (
    "run_saved_storage_formats", "saved_revision_nodes",
    "run_package_identity_allocators", "saved_revision_branch_commands",
    "official_branch_selection_commands",
)
PROJECTION_TABLES = ("runs", *REPLACED_TABLES, *PREFERENCE_TABLES, *RETAINED_TABLES)
_ALLOWED_TABLES = frozenset({
    *PROJECTION_TABLES, "run_branch_archive_receipts", "run_restore_identity_reservations",
})
_DRAFT_SCHEMAS = frozenset({
    RUN_WORKING_DRAFT_SCHEMA_VERSION, SAVED_REVISION_FORK_WORKING_DRAFT_SCHEMA_VERSION,
    WORKING_DRAFT_SCHEMA_VERSION,
})


class MetadataRestoreError(ValueError):
    def __init__(self, code: str, message: str, *, blockers=()):
        super().__init__(message)
        self.code = code
        self.blockers = tuple(blockers)


def require_metadata(condition: bool, table: str, detail: str) -> None:
    if not condition:
        issue = blocker("unsupported_metadata_restore", table, detail)
        raise MetadataRestoreError(issue["code"], detail, blockers=(issue,))


@dataclass(frozen=True)
class MetadataRunProjection:
    run_id: str
    inventory: RunRestoreInventory
    tables: tuple[RawTable, ...]
    archive_raw: bytes

    @property
    def fingerprint(self) -> str:
        return self.inventory.fingerprint

    @property
    def archive(self) -> Archive:
        return Archive(self.archive_raw)

    def table(self, name: str) -> RawTable:
        return next(table for table in self.tables if table.name == name)


def _require_coverage(inventory: RunRestoreInventory) -> None:
    if not inventory.coverage_complete:
        raise MetadataRestoreError(
            "incomplete_restore_coverage", "Run ownership coverage is incomplete",
            blockers=inventory.to_dict()["blockers"],
        )


def _require_empty_runtime(inventory: RunRestoreInventory) -> None:
    for table in inventory.to_dict()["tables"]:
        if table["row_count"] and table["table"] not in _ALLOWED_TABLES:
            require_metadata(False, table["table"], "This target has unsupported non-metadata state")


def _run_fields(row: dict) -> None:
    require_metadata(row["storage_kind"] == "custom_local", "runs", "Run must be custom_local")
    require_metadata(type(row["read_only"]) is int and row["read_only"] == 0, "runs", "Protected Run cannot be replaced")
    fields = ("world_id", "world_package_fingerprint", "config_version", "config_fingerprint", "global_seed")
    require_metadata(all(row[key] is None for key in fields), "runs", "Global-backed Run is unsupported")


def _branch_fields(rows: RawTable) -> None:
    for row in rows.dictionaries():
        require_metadata(row["read_only"] == 0, rows.name, "Protected Branch cannot be replaced")
        fields = ("forked_from_checkpoint_id", "head_checkpoint_id", "legacy_simulation_run_id")
        require_metadata(all(row[key] is None for key in fields), rows.name, "Legacy/checkpoint Branch is unsupported")


def _state_fields(rows: RawTable, branches: dict) -> None:
    require_metadata(len(rows.rows) == len(branches), rows.name, "Each Branch must have its current state row")
    for row in rows.dictionaries():
        fields = ("head_checkpoint_id", "current_season", "current_week", "current_event_id", "current_event_sequence")
        require_metadata(all(row[key] is None for key in fields), rows.name, "Simulation state is unsupported")
        require_metadata(row["state_schema_version"] == "branch_state_v1", rows.name, "Unknown Branch state schema")
        require_metadata(row["status"] == "active", rows.name, "Inactive Branch state is unsupported")
        require_metadata(decode(row["metadata_json"]) == {}, rows.name, "Unknown Branch state metadata")


def _draft_changes(row: dict, branches: dict) -> None:
    changes = decode(row["changes_json"])
    require_metadata(type(changes) is list, "branch_working_drafts", "Draft changes must be a list")
    require_metadata(row["change_count"] == len(changes), "branch_working_drafts", "Draft change count differs")
    expected = "dirty" if changes else "clean"
    require_metadata(row["status"] == expected, "branch_working_drafts", "Draft status differs from its changes")
    if changes:
        viewer = viewer_branch_id_from_changes(changes)
        require_metadata(viewer in branches, "branch_working_drafts", "Draft Viewer is missing")


def _draft_fields(rows: RawTable, branches: dict) -> None:
    require_metadata(len(rows.rows) == len(branches), rows.name, "Each Branch must have one current Draft")
    for row in rows.dictionaries():
        require_metadata(row["draft_schema_version"] in _DRAFT_SCHEMAS, rows.name, "Unknown Draft schema")
        require_metadata(type(row["draft_version"]) is int and row["draft_version"] >= 0, rows.name, "Invalid Draft version")
        branch = branches[row["branch_id"]]
        require_metadata(row["base_revision_id"] == branch["saved_head_revision_id"], rows.name, "Draft base is not current HEAD")
        _draft_changes(row, branches)


def _validate_physical_metadata(tables: tuple[RawTable, ...]) -> None:
    by_name = {table.name: table for table in tables}
    _run_fields(next(by_name["runs"].dictionaries()))
    _branch_fields(by_name["run_branches"])
    branches = {row["branch_id"]: row for row in by_name["run_branches"].dictionaries()}
    _state_fields(by_name["branch_states"], branches)
    _draft_fields(by_name["branch_working_drafts"], branches)
    require_metadata(not by_name["branch_saved_revision_checkpoints"].rows,
                     "branch_saved_revision_checkpoints", "Restore checkpoints need another adapter")


def _read_tables(connection, run_id: str, check) -> tuple[RawTable, ...]:
    reader = SnapshotReader(connection, TABLE_COLUMNS, check)
    return tuple(
        reader.owned(table, TABLE_SCOPES[table], run_id) for table in PROJECTION_TABLES
    )


def validate_projection(projection: MetadataRunProjection, check=no_check) -> None:
    require_metadata(tuple(table.name for table in projection.tables) == PROJECTION_TABLES,
                     "runs", "Projection has an unknown table set")
    for table in projection.tables:
        check()
        require_metadata(table.columns == TABLE_COLUMNS[table.name], table.name, "Projection columns changed")
        owner = TABLE_SCOPES[table.name]
        require_metadata(all(row[owner] == projection.run_id for row in table.dictionaries()),
                         table.name, "Projection contains a foreign Run row")
    _validate_physical_metadata(projection.tables)


def read_metadata_projection(connection, run_id: str, *, check=None) -> MetadataRunProjection:
    """Read one existing explicit transaction; no bootstrap or target writes."""
    from beta_engine.infrastructure.db.run_restore_metadata_archive import metadata_archive

    checked = check if check is not None else no_check
    inventory = read_run_restore_inventory(connection, run_id, check=checked)
    _require_coverage(inventory)
    _require_empty_runtime(inventory)
    tables = _read_tables(connection, run_id, checked)
    try:
        _validate_physical_metadata(tables)
        raw = metadata_archive(tables, checked)
    except MetadataRestoreError:
        raise
    except (ArchiveError, ValueError, KeyError, TypeError) as exc:
        raise MetadataRestoreError(
            "unsupported_metadata_restore", "Target Saved metadata or Draft is unsupported",
            blockers=(blocker("unsupported_metadata_restore", "runs", str(exc)),),
        ) from exc
    return MetadataRunProjection(run_id, inventory, tables, raw)
