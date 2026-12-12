"""Persistent spent metadata identities for selective Run recovery.

The extension is optional on old databases. Its table and every guard are one
closed DDL group, created only inside the confirmed writer transaction. Normal
INSERTs consume identities too; recovery releases only explicit same-Run keys
in that transaction and seals their union before commit.
"""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.infrastructure.db.run_restore_inventory_records import (
    RawTable, SnapshotReader, no_check, quote_identifier,
)

TABLE = "run_restore_identity_reservations"
COLUMNS = ("identity", "namespace", "run_id")
IDENTITIES = {
    "run_branches": "branch_id",
    "branch_states": "branch_id",
    "branch_saved_revisions": "revision_id",
    "branch_revision_audit_events": "audit_event_id",
    "branch_saved_revision_checkpoints": "checkpoint_id",
    "branch_working_drafts": "draft_id",
}
_PREFIX = "run_restore_reserved_"
_NAMESPACES_SQL = ", ".join("'" + name + "'" for name in IDENTITIES)
TABLE_SQL = (
    f"CREATE TABLE {TABLE} ("
    "namespace TEXT NOT NULL, identity TEXT NOT NULL, run_id TEXT NOT NULL, "
    "PRIMARY KEY (namespace, identity), "
    f"CHECK (namespace IN ({_NAMESPACES_SQL})), "
    "CHECK (typeof(identity) = 'text' AND length(identity) BETWEEN 1 AND 128), "
    "CHECK (typeof(run_id) = 'text' AND length(run_id) BETWEEN 1 AND 128))"
)


@dataclass(frozen=True, order=True)
class ReservedIdentity:
    namespace: str
    identity: str
    run_id: str


def _insert_guard(table: str, column: str) -> str:
    name = _PREFIX + table + "_insert"
    return (
        f"CREATE TRIGGER {name} BEFORE INSERT ON {table} "
        f"WHEN EXISTS (SELECT 1 FROM {TABLE} WHERE namespace = '{table}' "
        f"AND identity = NEW.{column}) "
        "BEGIN SELECT RAISE(ABORT, 'run_restore_identity_reserved'); END"
    )


def _owner_guard(table: str, column: str) -> str:
    name = _PREFIX + table + "_owner"
    return (
        f"CREATE TRIGGER {name} BEFORE UPDATE OF {column}, run_id ON {table} "
        f"WHEN NEW.{column} IS NOT OLD.{column} OR NEW.run_id IS NOT OLD.run_id "
        "BEGIN SELECT RAISE(ABORT, 'run_restore_identity_owner_immutable'); END"
    )


def _record_guard(table: str, column: str, action: str) -> str:
    name = _PREFIX + table + "_" + action.lower()
    row = "NEW" if action == "INSERT" else "OLD"
    return (
        f"CREATE TRIGGER {name}_record AFTER {action} ON {table} "
        f"BEGIN INSERT OR IGNORE INTO {TABLE} (namespace, identity, run_id) "
        f"VALUES ('{table}', {row}.{column}, {row}.run_id); END"
    )


def declared_objects() -> dict[tuple[str, str], str]:
    result = {("table", TABLE): TABLE_SQL}
    for table, column in IDENTITIES.items():
        statements = (
            _insert_guard(table, column), _owner_guard(table, column),
            _record_guard(table, column, "INSERT"), _record_guard(table, column, "DELETE"),
        )
        for statement in statements:
            result[("trigger", statement.split()[2])] = statement
    return result


def extension_present(catalog: list[tuple]) -> bool:
    names = {name for _kind, name in declared_objects()}
    return any(row[1] in names for row in catalog)


def exists(connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM main.sqlite_schema WHERE type='table' AND name=?", (TABLE,),
    ).fetchone() is not None


def read_reservations(connection, *, run_id=None, check=no_check) -> RawTable:
    reader = SnapshotReader(connection, {TABLE: COLUMNS}, check)
    if run_id is None:
        return reader.read(TABLE)
    return reader.owned(TABLE, "run_id", run_id)


def ensure_reservations(connection, check=no_check) -> None:
    """No implicit commit: every DDL statement belongs to the caller's writer."""
    from beta_engine.infrastructure.db.run_restore_inventory_schema import review_schema

    if not connection.in_transaction:
        raise ValueError("Reservation guards require an explicit writer transaction")
    schema = review_schema(connection, check)
    if schema.blockers:
        raise ValueError("Cannot create reservations over an unreviewed schema")
    if exists(connection):
        return
    for sql in declared_objects().values():
        check()
        connection.execute(sql)
    _seed_live_identities(connection, check)


def _seed_live_identities(connection, check) -> None:
    for table, column in IDENTITIES.items():
        check()
        connection.execute(
            f"INSERT INTO main.{TABLE} (namespace, identity, run_id) "
            f"SELECT ?, {quote_identifier(column)}, run_id FROM main.{quote_identifier(table)}",
            (table,),
        )


def keys_from_tables(tables: tuple[RawTable, ...]) -> frozenset[ReservedIdentity]:
    result = set()
    for table in tables:
        column = IDENTITIES.get(table.name)
        if column is None:
            continue
        for row in table.dictionaries():
            result.add(ReservedIdentity(table.name, row[column], row["run_id"]))
    return frozenset(result)


def foreign_reservations(connection, keys, check=no_check) -> list[ReservedIdentity]:
    if not exists(connection):
        return []
    conflicts = []
    for key in sorted(keys):
        check()
        owner = connection.execute(
            f"SELECT run_id FROM main.{TABLE} WHERE namespace=? AND identity=?",
            (key.namespace, key.identity),
        ).fetchone()
        if owner is not None and owner[0] != key.run_id:
            conflicts.append(key)
    return conflicts


def reserve_identities(connection, keys, check=no_check) -> None:
    for key in sorted(keys):
        check()
        _reserve_one(connection, key)


def _reserve_one(connection, key: ReservedIdentity) -> None:
    connection.execute(
        f"INSERT OR IGNORE INTO main.{TABLE} (namespace, identity, run_id) VALUES (?, ?, ?)",
        (key.namespace, key.identity, key.run_id),
    )
    owner = connection.execute(
        f"SELECT run_id FROM main.{TABLE} WHERE namespace=? AND identity=?",
        (key.namespace, key.identity),
    ).fetchone()
    if owner is None or owner[0] != key.run_id:
        raise ValueError("A spent identity belongs to another Run")


def release_identities(connection, keys, check=no_check) -> None:
    """Release only reviewed identities owned by their explicit target Run."""
    if foreign_reservations(connection, keys, check):
        raise ValueError("Cannot release another Run's spent identity")
    for key in sorted(keys):
        check()
        connection.execute(
            f"DELETE FROM main.{TABLE} WHERE namespace=? AND identity=? AND run_id=?",
            (key.namespace, key.identity, key.run_id),
        )


def reservation_rows(connection):
    """None means the entire optional extension is absent; partial is an error."""
    from beta_engine.infrastructure.db.run_restore_inventory_schema import sql_tokens

    catalog = connection.execute(
        "SELECT type, name, tbl_name, sql FROM main.sqlite_schema ORDER BY type, name"
    ).fetchall()
    if not extension_present(catalog):
        return None
    actual = {(row[0], row[1]): row[3] for row in catalog}
    for key, statement in declared_objects().items():
        stored = actual.get(key)
        if type(stored) is not str or sql_tokens(stored) != sql_tokens(statement):
            raise ValueError("Incomplete or changed Run restore identity guards")
    return read_reservations(connection)


def spent_identities(connection, keys, check=no_check) -> list[ReservedIdentity]:
    rows = reservation_rows(connection)
    if rows is None:
        return []
    spent = {(row["namespace"], row["identity"]) for row in rows.dictionaries()}
    result = []
    for key in sorted(keys):
        check()
        if (key.namespace, key.identity) in spent:
            result.append(key)
    return result


def retired_immutable_identities(connection, keys, check=no_check) -> list[ReservedIdentity]:
    spent = spent_identities(connection, keys, check)
    result = []
    for key in spent:
        check()
        if key.namespace in {"branch_working_drafts", "branch_states"}:
            continue
        column = IDENTITIES[key.namespace]
        live = connection.execute(
            f"SELECT 1 FROM main.{quote_identifier(key.namespace)} WHERE {quote_identifier(column)}=?",
            (key.identity,),
        ).fetchone()
        if live is None:
            result.append(key)
    return result


def live_identity_conflicts(connection, keys, check=no_check) -> list[ReservedIdentity]:
    conflicts = []
    for key in sorted(keys):
        check()
        column = IDENTITIES[key.namespace]
        row = connection.execute(
            f"SELECT run_id FROM main.{quote_identifier(key.namespace)} "
            f"WHERE {quote_identifier(column)}=?",
            (key.identity,),
        ).fetchone()
        if row is not None and row[0] != key.run_id:
            conflicts.append(key)
    return conflicts
