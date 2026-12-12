"""Immutable, type-preserving evidence for physical Run ownership review."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import json
import sqlite3
from typing import Callable

Check = Callable[[], None]


class RunRestoreInventoryError(ValueError):
    """The caller cannot provide a stable, plain SQLite read snapshot."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def no_check() -> None:
    pass


def quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def canonical_bytes(value, check: Check = no_check) -> bytes:
    chunks = []
    encoder = json.JSONEncoder(
        ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False,
    )
    for chunk in encoder.iterencode(value):
        check()
        chunks.append(chunk.encode("ascii"))
    return b"".join(chunks)


def fingerprint(value, check: Check = no_check) -> str:
    return hashlib.sha256(canonical_bytes(value, check)).hexdigest()


def sqlite_cell(value) -> list:
    """Preserve SQLite storage classes, including BLOB and REAL vs INTEGER."""
    if value is None:
        return ["null", None]
    converters = {
        int: lambda item: ["integer", str(item)],
        float: lambda item: ["real", item.hex()],
        str: lambda item: ["text", item],
        bytes: lambda item: ["blob", base64.b64encode(item).decode("ascii")],
    }
    convert = converters.get(type(value))
    if convert is None:
        raise RunRestoreInventoryError(
            "unsupported_sqlite_value", "Use an unconverted sqlite3 connection",
        )
    return convert(value)


@dataclass(frozen=True)
class RawTable:
    name: str
    columns: tuple[str, ...]
    rows: tuple[tuple, ...]

    def dictionaries(self):
        for row in self.rows:
            yield dict(zip(self.columns, row, strict=True))

    def evidence(self, ownership: str, check: Check = no_check) -> dict:
        hashes = []
        for row in self.rows:
            check()
            hashes.append(fingerprint([sqlite_cell(value) for value in row], check))
        hashes.sort()
        return {
            "table": self.name, "ownership": ownership,
            "columns": list(self.columns), "row_count": len(hashes),
            "rows_fingerprint": fingerprint(hashes, check),
        }


@dataclass(frozen=True)
class RunRestoreInventory:
    """Physical coverage only; this is never replacement or replay authority."""

    _encoded: bytes
    fingerprint: str
    coverage_complete: bool
    target_exists: bool

    @classmethod
    def from_document(cls, document: dict, check: Check = no_check):
        return cls(
            canonical_bytes(document, check), document["fingerprint"],
            document["coverage_complete"], document["target_exists"],
        )

    def to_dict(self) -> dict:
        return json.loads(self._encoded)


@dataclass
class SnapshotReader:
    connection: sqlite3.Connection
    columns: dict[str, tuple[str, ...]]
    check: Check

    def read(self, table: str, where: str = "", parameters: tuple = ()) -> RawTable:
        self.check()
        names = self.columns[table]
        projection = ", ".join(quote_identifier(name) for name in names)
        cursor = self.connection.cursor()
        cursor.row_factory = None
        try:
            cursor.execute(
                f"SELECT {projection} FROM main.{quote_identifier(table)} {where}",
                parameters,
            )
            rows = self._fetch(cursor)
        finally:
            cursor.close()
        return RawTable(table, names, tuple(rows))

    def _fetch(self, cursor) -> list[tuple]:
        rows = []
        while batch := cursor.fetchmany(128):
            self.check()
            rows.extend(tuple(row) for row in batch)
        self.check()
        return rows

    def project(self, table: str, names: tuple[str, ...]) -> RawTable:
        reader = SnapshotReader(self.connection, {table: names}, self.check)
        return reader.read(table)

    def owned(self, table: str, owner: str, identity: str) -> RawTable:
        return self.read(table, f"WHERE {quote_identifier(owner)} = ?", (identity,))


def blocker(code: str, table: str, detail: str) -> dict:
    return {"code": code, "table": table, "detail": detail}
