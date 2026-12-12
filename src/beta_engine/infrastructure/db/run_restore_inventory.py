"""Read-only physical inventory for a future existing-Run restore review.

The caller supplies one plain sqlite3 connection already inside an explicit
read transaction, normally on the independently verified safety snapshot.
Nothing here opens an engine, bootstraps a schema, migrates, decodes Saved v2,
or writes. Coverage completeness means physical ownership coverage only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import sqlite3

from beta_engine.domain.run_restore_command_receipt import RECEIPT_SCHEMA as OPERATION_SCHEMA
from beta_engine.infrastructure.db import run_restore_reservations as reservations
from beta_engine.infrastructure.db.run_restore_inventory_dependencies import (
    DependencyScan, ordered_evidence,
)
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    RawTable, RunRestoreInventory, RunRestoreInventoryError, SnapshotReader,
    blocker, fingerprint, no_check, sqlite_cell,
)
from beta_engine.infrastructure.db.run_restore_inventory_registry import (
    LEGACY_REFERENCES, PRESERVED_GLOBAL_TABLES, TABLE_SCOPES,
)
from beta_engine.infrastructure.db.run_restore_inventory_schema import (
    SchemaReview, global_key_columns, review_schema,
)
from beta_engine.infrastructure.db.run_restore_receipt_ownership import (
    ArchiveReceiptOwnershipError, archive_receipt_ownership,
    validate_archive_receipt_references,
)

from beta_engine.infrastructure.db.run_restore_native_prospects import OWNERSHIP as NATIVE_PROSPECT_OWNERSHIP

FORMAT = "run_restore_inventory.v1"
GLOBAL_FORMAT = "run_restore_global_state.v1"
_RECEIPTS = "run_branch_archive_receipts"
_LEASES = "full_simulation_execution_leases"
_ALLOCATORS = "run_package_identity_allocators"


@dataclass
class _InventoryBuilder:
    reader: SnapshotReader
    run_id: str
    schema: SchemaReview
    issues: list = field(default_factory=list)

    def target_tables(self) -> tuple[list, dict]:
        evidence, legacy_seeds = [], {}
        for table, scope in sorted(TABLE_SCOPES.items()):
            owner = _owner_column(scope)
            if owner is None or table not in self.reader.columns:
                continue
            rows = self.reader.owned(table, owner, self.run_id)
            evidence.append(rows.evidence(scope, self.reader.check))
            if set(rows.columns) & (LEGACY_REFERENCES | {"simulation_run_id"}):
                legacy_seeds[table] = rows
        return evidence, legacy_seeds

    def archive_receipts(self) -> tuple[RawTable | None, dict | None]:
        if _RECEIPTS not in self.reader.columns:
            return None, None
        rows = self.reader.read(_RECEIPTS)
        owned = []
        indexes = self._receipt_indexes()
        for values in rows.rows:
            self.reader.check()
            row = dict(zip(rows.columns, values, strict=True))
            if self._archive_owner(row, indexes) == self.run_id:
                owned.append(values)
        target = RawTable(rows.name, rows.columns, tuple(owned))
        return rows, target.evidence("receipt_result_run_id", self.reader.check)

    def _archive_owner(self, row: dict, indexes: dict) -> str | None:
        try:
            ownership = archive_receipt_ownership(row)
            validate_archive_receipt_references(ownership, indexes)
            if ownership.schema_version == OPERATION_SCHEMA:
                return None
            return ownership.run_id
        except ArchiveReceiptOwnershipError as exc:
            self.issues.append(blocker(
                "unknown_archive_receipt_ownership", _RECEIPTS,
                f"command_id={row['command_id']!r}: {exc}",
            ))
            return None

    def _receipt_indexes(self) -> dict:
        references = {
            "run": ("runs", "run_id"),
            "branch": ("run_branches", "branch_id"),
            "revision": ("branch_saved_revisions", "revision_id"),
            "audit": ("branch_revision_audit_events", "audit_event_id"),
        }
        indexes = {}
        for kind, (table, identity) in references.items():
            if table in self.reader.columns:
                rows = self.reader.project(table, (identity, "run_id"))
                indexes[kind] = dict(rows.rows)
        return indexes

    def target_exists(self) -> bool:
        if "runs" not in self.reader.columns:
            return False
        return bool(self.reader.owned("runs", "run_id", self.run_id).rows)

    def global_state(self, receipts: RawTable | None) -> dict:
        tables = []
        if receipts is not None:
            tables.append(receipts.evidence("global_command_namespace", self.reader.check))
        _global_reservations(self, tables)
        lease = self._lease_state(tables)
        floor = self._allocator_floor(tables)
        state = {
            "format": GLOBAL_FORMAT, "tables": tables,
            "reservations": self._reservations(), "allocator_floors": floor,
            "execution_leases": lease,
            "preserved_tables": sorted(PRESERVED_GLOBAL_TABLES | set(self.schema.internal_tables)),
        }
        state["fingerprint"] = fingerprint(state, self.reader.check)
        return state

    def _lease_state(self, tables: list) -> dict | None:
        if _LEASES not in self.reader.columns:
            return None
        lease = self.reader.read(_LEASES)
        tables.append(lease.evidence("global_execution_lease", self.reader.check))
        return _explicit_rows(lease, self.reader.check)

    def _allocator_floor(self, tables: list) -> dict:
        result = {"run_id": self.run_id, "policy": "never_decrease", "stored_values": []}
        if _ALLOCATORS not in self.reader.columns:
            return result
        rows = self.reader.read(_ALLOCATORS)
        tables.append(rows.evidence("preserve_all_allocator_floors", self.reader.check))
        for row in rows.dictionaries():
            self.reader.check()
            if row["run_id"] == self.run_id:
                result["stored_values"].append(sqlite_cell(row["next_run_local_id"]))
        return result

    def _reservations(self) -> list:
        reservations = []
        for table in sorted(self.reader.columns):
            for columns in global_key_columns(table):
                self.reader.check()
                rows = self.reader.project(table, columns)
                proof = rows.evidence("preserve_spent_namespace", self.reader.check)
                reservations.append({
                    "table": table, "columns": list(columns),
                    "key_count": proof["row_count"],
                    "keys_fingerprint": proof["rows_fingerprint"],
                })
        return reservations


def _reservation_evidence(builder: _InventoryBuilder) -> dict | None:
    if builder.schema.blockers or not reservations.exists(builder.reader.connection):
        return None
    rows = reservations.read_reservations(
        builder.reader.connection, run_id=builder.run_id, check=builder.reader.check,
    )
    return rows.evidence("preserve_target_spent_identities", builder.reader.check)


def _global_reservations(builder: _InventoryBuilder, tables: list) -> None:
    if builder.schema.blockers or not reservations.exists(builder.reader.connection):
        return
    rows = reservations.read_reservations(builder.reader.connection, check=builder.reader.check)
    tables.append(rows.evidence("global_spent_metadata_identities", builder.reader.check))


def _explicit_rows(rows: RawTable, check) -> dict:
    values = []
    for row in rows.rows:
        check()
        values.append([sqlite_cell(value) for value in row])
    values.sort(key=lambda row: fingerprint(row, check))
    return {"columns": list(rows.columns), "rows": values}


def _owner_column(scope: str) -> str | None:
    if scope == "legacy_mapping":
        return "run_id"
    if scope in {"run_id", "product_run_id"}:
        return scope
    return None


def _read_preconditions(connection, run_id: str) -> None:
    if type(run_id) is not str or not run_id or len(run_id) > 128:
        raise RunRestoreInventoryError("invalid_run_id", "A nonempty Run ID up to 128 characters is required")
    if not connection.in_transaction:
        raise RunRestoreInventoryError("read_transaction_required", "Begin an explicit read transaction before inventory")
    if connection.text_factory is not str:
        raise RunRestoreInventoryError("unsupported_sqlite_connection", "The inventory requires plain SQLite text values")


def _dependency_evidence(builder: _InventoryBuilder, seeds: dict, tables: list) -> list:
    scan = DependencyScan(builder.reader, builder.run_id, seeds)
    references, reference_issues = scan.references()
    legacy, legacy_issues = scan.legacy()
    builder.issues.extend(reference_issues)
    builder.issues.extend(legacy_issues)
    if scan.native_prospects is not None:
        tables.append(scan.native_prospects.evidence(NATIVE_PROSPECT_OWNERSHIP, builder.reader.check))
    return ordered_evidence(references + legacy, builder.reader.check)


def _document(builder: _InventoryBuilder) -> dict:
    tables, seeds = builder.target_tables()
    receipts, target_receipts = builder.archive_receipts()
    if target_receipts is not None:
        tables.append(target_receipts)
    reservation_evidence = _reservation_evidence(builder)
    if reservation_evidence is not None:
        tables.append(reservation_evidence)
    dependencies = _dependency_evidence(builder, seeds, tables)
    exists = builder.target_exists()
    if not exists:
        builder.issues.append(blocker("target_run_missing", "runs", builder.run_id))
    target = {
        "format": FORMAT, "run_id": builder.run_id, "target_exists": exists,
        "schema_fingerprint": builder.schema.fingerprint,
        "tables": ordered_evidence(tables, builder.reader.check),
        "dependencies": dependencies,
    }
    global_state = builder.global_state(receipts)
    target["blockers"] = ordered_evidence(
        list(builder.schema.blockers) + builder.issues, builder.reader.check,
    )
    target["coverage_complete"] = not target["blockers"]
    target["fingerprint"] = fingerprint(target, builder.reader.check)
    target["global_state"] = global_state
    return target


def read_run_restore_inventory(connection: sqlite3.Connection, run_id: str, *, check=None) -> RunRestoreInventory:
    """Bind the physical target snapshot; never claim it can already be replaced.

    check is a cooperative cancellation/deadline callback. The caller also
    controls SQLite's progress handler for long SQL reads. The read transaction
    stays open; caller commit/rollback ownership is unchanged.
    """
    _read_preconditions(connection, run_id)
    checked = check if check is not None else no_check
    checked()
    schema = review_schema(connection, checked)
    reader = SnapshotReader(connection, schema.columns, checked)
    document = _document(_InventoryBuilder(reader, run_id, schema))
    return RunRestoreInventory.from_document(document, checked)
