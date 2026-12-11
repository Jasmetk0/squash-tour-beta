"""Immutable evidence and cooperative controls for internal SQLite snapshots."""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from typing import Callable, ClassVar

DATABASE_FILENAME = "engine.db"
SNAPSHOT_FORMAT = "squash_engine_sqlite_safety_snapshot.v1"
SNAPSHOT_SCOPE = "whole_sqlite_database"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class SqliteSafetyBackupError(RuntimeError):
    """Refusal or uncertain publication; never an assertion of Run readiness."""

    def __init__(self, code: str, message: str, *, published: bool = False):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.published = published


def _invalid(message: str) -> None:
    raise SqliteSafetyBackupError("descriptor_invalid", message)


def _mapping(value: object, keys: set[str]) -> dict:
    if type(value) is not dict:
        _invalid("Descriptor objects must be plain JSON objects.")
    if set(value) != keys:
        _invalid("Descriptor fields do not match the supported format.")
    return value


def _integer(value: object, minimum: int | None = 0) -> int:
    if type(value) is not int:
        _invalid("SQLite counts and versions must be integers, not coerced values.")
    if minimum is not None and value < minimum:
        _invalid("SQLite counts and versions are outside their supported range.")
    return value


def _digest(value: object) -> str:
    if type(value) is not str:
        _invalid("A SHA-256 digest must be a lowercase hexadecimal string.")
    if _SHA256.fullmatch(value) is None:
        _invalid("A SHA-256 digest must contain exactly 64 hexadecimal characters.")
    return value


def _row_counts(value: object) -> tuple[tuple[str, int], ...]:
    if type(value) is not dict:
        _invalid("Table row counts must be a JSON object.")
    rows = []
    for name, count in value.items():
        if type(name) is not str or not name:
            _invalid("Each table count requires a nonempty table name.")
        rows.append((name, _integer(count)))
    return tuple(sorted(rows))


@dataclass(frozen=True)
class SqliteFacts:
    """Facts belonging to the file, with no runtime SQLite version or live clock."""

    schema_sha256: str
    page_size: int
    page_count: int
    user_version: int
    application_id: int
    table_row_counts: tuple[tuple[str, int], ...]

    def __post_init__(self) -> None:
        _digest(self.schema_sha256)
        _page_size(self.page_size)
        _integer(self.page_count, 1)
        _integer(self.user_version, None)
        _integer(self.application_id, None)
        _immutable_counts(self.table_row_counts)

    def to_dict(self) -> dict:
        return {
            "schema_sha256": self.schema_sha256,
            "page_size": self.page_size,
            "page_count": self.page_count,
            "user_version": self.user_version,
            "application_id": self.application_id,
            "table_row_counts": dict(self.table_row_counts),
        }

    @classmethod
    def from_dict(cls, value: object) -> SqliteFacts:
        data = _mapping(value, {
            "schema_sha256", "page_size", "page_count", "user_version",
            "application_id", "table_row_counts",
        })
        return cls(
            schema_sha256=data["schema_sha256"],
            page_size=data["page_size"],
            page_count=data["page_count"],
            user_version=data["user_version"],
            application_id=data["application_id"],
            table_row_counts=_row_counts(data["table_row_counts"]),
        )


def _page_size(value: object) -> None:
    size = _integer(value, 512)
    if size > 65536 or size & (size - 1):
        _invalid("The SQLite page size must be a supported power of two.")


def _immutable_counts(rows: object) -> None:
    if type(rows) is not tuple:
        _invalid("Table counts must be an immutable tuple.")
    observed = {}
    for row in rows:
        _count_row(row, observed)
    if tuple(sorted(observed.items())) != rows:
        _invalid("Table counts must be sorted and unique.")


def _count_row(row: object, observed: dict) -> None:
    if type(row) is not tuple or len(row) != 2:
        _invalid("Each immutable table count must have two values.")
    name, count = row
    if type(name) is not str or not name:
        _invalid("Each table count requires a nonempty table name.")
    if name in observed:
        _invalid("Table names must be unique.")
    observed[name] = _integer(count)


@dataclass(frozen=True)
class SqliteSnapshotDescriptor:
    """Portable byte/physical evidence; no Saved, bootstrap, or Run-ready claim."""

    size_bytes: int
    sha256: str
    facts: SqliteFacts
    directory_fsynced: bool
    format: ClassVar[str] = SNAPSHOT_FORMAT
    scope: ClassVar[str] = SNAPSHOT_SCOPE
    database_file: ClassVar[str] = DATABASE_FILENAME
    physical_verified: ClassVar[bool] = True

    def __post_init__(self) -> None:
        _integer(self.size_bytes, 1)
        _digest(self.sha256)
        if type(self.facts) is not SqliteFacts:
            _invalid("SQLite facts must use the immutable supported representation.")
        if self.size_bytes != self.facts.page_size * self.facts.page_count:
            _invalid("The file size must match the complete SQLite page count.")
        if type(self.directory_fsynced) is not bool:
            _invalid("Directory fsync evidence must be a boolean.")

    def to_dict(self) -> dict:
        return {
            "format": self.format,
            "scope": self.scope,
            "database_file": self.database_file,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "physical_verified": True,
            "sqlite": self.facts.to_dict(),
            "durability": {
                "file_fsynced": True,
                "directory_fsynced": self.directory_fsynced,
            },
        }

    @classmethod
    def from_dict(cls, value: object) -> SqliteSnapshotDescriptor:
        data = _descriptor_fields(value)
        facts = SqliteFacts.from_dict(data["sqlite"])
        return cls(
            size_bytes=data["size_bytes"],
            sha256=data["sha256"],
            facts=facts,
            directory_fsynced=_durability(data["durability"]),
        )

    def content_matches(self, other: SqliteSnapshotDescriptor) -> bool:
        """Publication durability is local evidence, not the snapshot identity."""
        return (self.size_bytes, self.sha256, self.facts) == (
            other.size_bytes, other.sha256, other.facts,
        )


def _descriptor_fields(value: object) -> dict:
    data = _mapping(value, {
        "format", "scope", "database_file", "size_bytes", "sha256",
        "physical_verified", "sqlite", "durability",
    })
    for name, expected in (
        ("format", SNAPSHOT_FORMAT), ("scope", SNAPSHOT_SCOPE),
        ("database_file", DATABASE_FILENAME),
    ):
        if type(data[name]) is not str or data[name] != expected:
            _invalid("The descriptor describes an unsupported snapshot format or scope.")
    if data["physical_verified"] is not True:
        _invalid("The descriptor must record completed physical verification.")
    return data


def _durability(value: object) -> bool:
    data = _mapping(value, {"file_fsynced", "directory_fsynced"})
    if data["file_fsynced"] is not True:
        _invalid("The descriptor must record the completed file fsync.")
    if type(data["directory_fsynced"]) is not bool:
        _invalid("Directory fsync evidence must be a boolean.")
    return data["directory_fsynced"]


@dataclass(frozen=True)
class BackupControl:
    """Cooperative deadline/cancellation, including SQLite BUSY/LOCKED retries.

    A blocking kernel I/O or fsync cannot be preempted by this Python control.
    The deadline starts when a create/restore operation starts.
    """

    timeout_seconds: float = 120.0
    cancelled: Callable[[], bool] | None = None

    def __post_init__(self) -> None:
        if type(self.timeout_seconds) not in (int, float):
            raise SqliteSafetyBackupError("invalid_control", "Timeout must be a finite positive number.")
        _finite_timeout(self.timeout_seconds)
        if self.cancelled is not None and not callable(self.cancelled):
            raise SqliteSafetyBackupError("invalid_control", "Cancellation must be a callable.")


def _finite_timeout(value: int | float) -> None:
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite or value <= 0:
        raise SqliteSafetyBackupError("invalid_control", "Timeout must be a finite positive number.")


@dataclass
class BackupBudget:
    """Per-operation state; never persisted or shared with a later operation."""

    control: BackupControl
    deadline: float = field(init=False)
    failure: BaseException | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.deadline = time.monotonic() + self.control.timeout_seconds
        self.check()

    def check(self) -> None:
        if self.failure is not None:
            raise self.failure
        if self.control.cancelled is not None:
            _check_cancelled(self.control.cancelled())
        if time.monotonic() >= self.deadline:
            raise SqliteSafetyBackupError("backup_timeout", "The cooperative backup deadline expired.")

    def backup_progress(self, _status: int, _remaining: int, _total: int) -> None:
        self.check()

    def sqlite_progress(self) -> int:
        try:
            self.check()
        except BaseException as exc:
            # sqlite3 swallows callback exceptions; re-raise the exact failure
            # after it interrupts the actual SQLite statement.
            self.failure = exc
            return 1
        return 0


def _check_cancelled(value: object) -> None:
    if type(value) is not bool:
        raise SqliteSafetyBackupError("invalid_control", "Cancellation must return a boolean.")
    if value:
        raise SqliteSafetyBackupError("backup_cancelled", "The backup operation was cancelled.")
