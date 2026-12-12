"""Complete original Saved history plus immutable raw same-match return rows."""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.domain.run_branch_archive import Archive, ArchiveError
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory
from beta_engine.infrastructure.db.run_restore_inventory_records import RawTable, no_check
from beta_engine.infrastructure.db.run_restore_metadata_archive import archive_from_projection
from beta_engine.infrastructure.db.run_restore_projection import (
    MetadataRestoreError, MetadataRunProjection, _ALLOWED_TABLES, _read_tables,
    _require_coverage, _validate_physical_metadata, validate_projection,
)
from beta_engine.infrastructure.db.run_restore_standalone_runtime import (
    RUNTIME_TABLES, read_runtime_tables, require_standalone,
    validate_runtime_tables, validate_standalone_source,
)

_ALLOWED_STANDALONE_TABLES = _ALLOWED_TABLES | frozenset(RUNTIME_TABLES)


@dataclass(frozen=True)
class StandaloneSameMatchProjection(MetadataRunProjection):
    runtime_tables: tuple[RawTable, ...]


def _runtime_scope(inventory) -> None:
    for table in inventory.to_dict()["tables"]:
        if table["row_count"]:
            require_standalone(table["table"] in _ALLOWED_STANDALONE_TABLES,
                               table["table"], "This Run has runtime outside the same-match recovery profile")


def _supported_archive(tables, check) -> bytes:
    _validate_physical_metadata(tables)
    raw = archive_from_projection(tables, check)
    validate_standalone_source(Archive(raw))
    check()
    return raw


def validate_standalone_projection(projection, check=no_check) -> None:
    validate_projection(projection, check)
    raw = _supported_archive(projection.tables, check)
    require_standalone(raw == projection.archive_raw, "branch_saved_revisions",
                       "The original raw projection differs from its authenticated full history")
    validate_runtime_tables(projection.runtime_tables, Archive(raw), check)


def read_standalone_projection(connection, run_id: str, *, check=None) -> StandaloneSameMatchProjection:
    """Read an explicit SQLite snapshot without bootstrap or target mutation."""
    checked = check if check is not None else no_check
    inventory = read_run_restore_inventory(connection, run_id, check=checked)
    _require_coverage(inventory)
    _runtime_scope(inventory)
    tables = _read_tables(connection, run_id, checked)
    runtime = read_runtime_tables(connection, run_id, checked)
    try:
        raw = _supported_archive(tables, checked)
        validate_runtime_tables(runtime, Archive(raw), checked)
    except MetadataRestoreError:
        raise
    except (ArchiveError, ValueError, TypeError, KeyError) as exc:
        require_standalone(False, "runs", "Unsupported standalone history or physical runtime: " + str(exc))
    return StandaloneSameMatchProjection(run_id, inventory, tables, raw, runtime)
