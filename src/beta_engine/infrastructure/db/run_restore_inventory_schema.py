"""Compare the actual persistent schema without creating or migrating anything."""

from __future__ import annotations

from dataclasses import dataclass
import re

from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects.sqlite import dialect
from sqlalchemy.schema import CreateIndex, CreateTable

from beta_engine.infrastructure.db.models import Base
from beta_engine.infrastructure.db.run_branch_archive import RunBranchArchiveReceiptModel
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    blocker, fingerprint, no_check, quote_identifier,
)
from beta_engine.infrastructure.db.run_restore_inventory_registry import TABLE_COLUMNS, TABLE_SCOPES
from beta_engine.infrastructure.db import run_restore_reservations as reservations

# Importing the receipt's declaration registers its table. No engine/session is
# opened here. The closed column catalogue below still gates every declaration.
_ARCHIVE_RECEIPT_TABLE = RunBranchArchiveReceiptModel.__table__

_INTERNAL_TABLES = {
    "sqlite_sequence": "CREATE TABLE sqlite_sequence(name,seq)",
    "sqlite_stat1": "CREATE TABLE sqlite_stat1(tbl,idx,stat)",
    "sqlite_stat4": "CREATE TABLE sqlite_stat4(tbl,idx,neq,nlt,ndlt,sample)",
}
_TOKEN = re.compile(r"""(?:"(?:[^"]|"")*"|'(?:[^']|'')*'|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|[^\s])""")
_OPTIONAL_CREATE = re.compile(
    r"^(\s*CREATE\s+(?:UNIQUE\s+)?(?:TABLE|INDEX|TRIGGER))\s+IF\s+NOT\s+EXISTS\b",
    re.IGNORECASE,
)


def sql_tokens(sql: str) -> tuple[str, ...]:
    sql = _OPTIONAL_CREATE.sub(r"\1", sql)
    return tuple(token for token in _TOKEN.findall(sql) if token != ";")


def _trigger_sql() -> dict[str, str]:
    result = {}
    for table in ("run_saved_storage_formats", "saved_revision_nodes"):
        for action in ("UPDATE", "DELETE"):
            name = f"{table}_no_{action.lower()}"
            result[name] = (
                f"CREATE TRIGGER {name} BEFORE {action} ON {table} "
                f"BEGIN SELECT RAISE(ABORT, '{table} is insert-only'); END"
            )
    return result


def _declared_objects() -> dict[tuple[str, str], str]:
    expected = {}
    compiler = dialect()
    for name in TABLE_COLUMNS:
        table = Base.metadata.tables[name]
        expected[("table", name)] = str(CreateTable(table).compile(dialect=compiler))
        for index in table.indexes:
            expected[("index", index.name)] = str(CreateIndex(index).compile(dialect=compiler))
    expected.update({("trigger", name): sql for name, sql in _trigger_sql().items()})
    return expected


def _plain_catalog(connection) -> list[tuple]:
    cursor = connection.cursor()
    cursor.row_factory = None
    try:
        return cursor.execute(
            "SELECT type, name, tbl_name, sql FROM main.sqlite_schema "
            "ORDER BY type, name"
        ).fetchall()
    finally:
        cursor.close()


def _is_internal(row: tuple) -> bool:
    kind, name, table, sql = row
    if kind == "index" and sql is None:
        return table in {*TABLE_COLUMNS, reservations.TABLE} and name.startswith(f"sqlite_autoindex_{table}_")
    expected = _INTERNAL_TABLES.get(name)
    if kind != "table" or expected is None:
        return False
    return type(sql) is str and sql_tokens(sql) == sql_tokens(expected)


def _object_issue(row: tuple, expected: dict) -> dict | None:
    kind, name, table, sql = row
    declared = expected.get((kind, name))
    if declared is None:
        return blocker("unknown_schema_object", table, f"{kind}:{name}")
    if not isinstance(sql, str) or sql_tokens(sql) != sql_tokens(declared):
        return blocker("changed_schema_object", table, f"{kind}:{name}")
    return None


def _column_names(connection, name: str) -> tuple[str, ...]:
    rows = connection.execute(f"PRAGMA main.table_xinfo({quote_identifier(name)})")
    return tuple(sorted(row[1] for row in rows))


def _known_columns(connection, catalog: list[tuple], check) -> tuple[dict, list]:
    columns, issues = {}, []
    for kind, name, _table, _sql in catalog:
        if kind != "table" or name not in TABLE_COLUMNS:
            continue
        check()
        actual = _column_names(connection, name)
        if actual != tuple(TABLE_COLUMNS[name]):
            issues.append(blocker("unknown_or_missing_columns", name, ",".join(actual)))
        else:
            columns[name] = actual
    return columns, issues


@dataclass(frozen=True)
class SchemaReview:
    fingerprint: str
    columns: dict[str, tuple[str, ...]]
    blockers: tuple[dict, ...]
    internal_tables: tuple[str, ...]


def review_schema(connection, check=no_check) -> SchemaReview:
    check()
    catalog = _plain_catalog(connection)
    expected = _declared_objects()
    if reservations.extension_present(catalog):
        expected.update(reservations.declared_objects())
    relevant = [row for row in catalog if not _is_internal(row)]
    present = {(row[0], row[1]) for row in relevant}
    issues = _schema_issues(relevant, expected)
    for kind, name in sorted(set(expected) - present):
        issues.append(blocker("missing_schema_object", name, kind))
    columns, column_issues = _known_columns(connection, relevant, check)
    issues.extend(column_issues)
    bad_tables = {item["table"] for item in issues if item["detail"].startswith("table:")}
    safe_columns = {name: names for name, names in columns.items() if name not in bad_tables}
    internal = tuple(sorted(row[1] for row in catalog if row[1] in _INTERNAL_TABLES))
    return SchemaReview(
        fingerprint(relevant, check), safe_columns, tuple(issues), internal,
    )


def _schema_issues(catalog: list[tuple], expected: dict) -> list:
    issues = []
    for row in catalog:
        issue = _object_issue(row, expected)
        if issue is not None:
            issues.append(issue)
    return issues


def _unique_keys(table) -> set[tuple[str, ...]]:
    keys = {tuple(column.name for column in table.primary_key.columns)}
    keys.update(
        tuple(column.name for column in constraint.columns)
        for constraint in table.constraints if isinstance(constraint, UniqueConstraint)
    )
    keys.update(
        tuple(column.name for column in index.columns)
        for index in table.indexes if index.unique
    )
    return keys - {()}


def global_key_columns(name: str) -> tuple[tuple[str, ...], ...]:
    """Unique identities without a Run owner prefix remain globally reserved."""
    owner = TABLE_SCOPES[name]
    if owner == "legacy_mapping":
        owner = "run_id"
    keys = _unique_keys(Base.metadata.tables[name])
    if name != "runs":
        keys = {columns for columns in keys if owner not in columns}
    return tuple(sorted(keys))
