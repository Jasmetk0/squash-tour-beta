"""Reproducible storage fault injection for isolated test databases only.

Disk exhaustion is produced by SQLite itself: while enabled, every statement
on an engine connection first lowers ``PRAGMA max_page_count`` to the current
page count, so any growth fails with the real ``SQLITE_FULL`` ("database or
disk is full") exactly where an exhausted volume would stop it. Writer-lock
expiry uses the real ``SQLITE_BUSY`` path with a short per-connection
``busy_timeout``. Nothing ever fills a real disk; the limits disappear when
switched off and never outlive the disposable database.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from sqlalchemy import event

from tests.support.sqlite_reader import read_only_database
from tests.support.sqlite_seed import SQLiteSeed, _require_standalone

UNLIMITED_PAGES = 4294967294


class StorageFaultInjector:
    def __init__(self, engine):
        self.engine = engine
        self.disk_full = False
        self.busy_timeout_ms: int | None = None
        self._limited: set[int] = set()
        self._short_wait: set[int] = set()
        event.listen(engine, "before_cursor_execute", self._before)

    def remove(self) -> None:
        event.remove(self.engine, "before_cursor_execute", self._before)

    def _before(self, conn, *_execution):
        driver = conn.connection.driver_connection
        self._apply_page_limit(driver, id(driver))
        self._apply_writer_wait(driver, id(driver))

    def _apply_page_limit(self, driver, key) -> None:
        if self.disk_full:
            pages = driver.execute("PRAGMA page_count").fetchone()[0]
            driver.execute(f"PRAGMA max_page_count={pages}")
            self._limited.add(key)
        elif key in self._limited:
            driver.execute(f"PRAGMA max_page_count={UNLIMITED_PAGES}")
            self._limited.discard(key)

    def _apply_writer_wait(self, driver, key) -> None:
        if self.busy_timeout_ms is not None:
            driver.execute(f"PRAGMA busy_timeout={self.busy_timeout_ms}")
            self._short_wait.add(key)
        elif key in self._short_wait:
            driver.execute("PRAGMA busy_timeout=30000")
            self._short_wait.discard(key)

    @contextmanager
    def full_disk(self):
        self.disk_full = True
        try:
            yield self
        finally:
            self.disk_full = False

    @contextmanager
    def short_writer_wait(self, milliseconds=200):
        self.busy_timeout_ms = milliseconds
        try:
            yield self
        finally:
            self.busy_timeout_ms = None


def engine_of(server):
    return server.app.state.runtime.repository._engine


def _check_storage_seed(connection):
    """Require the W6 fixture's own calendar and storage mode on the private copy."""
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.infrastructure.db.saved_v2_hooks import resolve_new_run_storage

    (metadata,), = connection.execute("SELECT metadata_json FROM runs WHERE run_id='run'").fetchall()
    calendar = RunCalendar.from_metadata(json.loads(metadata)["run_calendar"])
    if calendar != RunCalendar(6, 1, 2030, 2):
        raise AssertionError("Storage faults require the W6 calendar")
    required = resolve_new_run_storage(None)
    formats = connection.execute(
        "SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'"
    ).fetchall()
    if formats != ([(required,)] if required else []):
        raise AssertionError("Storage fault seed differs from the requested Saved format")
    if connection.execute("PRAGMA freelist_count").fetchone() != (0,):
        raise AssertionError("SQLite fault injection requires a compacted database")


def _open_copy(target: Path):
    return closing(sqlite3.connect(target.resolve(strict=True).as_uri() + "?mode=rw", uri=True))


def _backup_live(source: Path, target: Path) -> None:
    # A per-test Working Draft may have committed pages in its WAL. Never
    # create a missing origin or overwrite evidence from an earlier attempt.
    with read_only_database(source) as origin:
        if origin.execute("PRAGMA page_count").fetchone() == (0,):
            raise ValueError("Empty SQLite fault source")
        _require_standalone(target)
        with target.open("xb"):
            pass
        _require_standalone(target)
        with _open_copy(target) as copy:
            origin.backup(copy)


def compact_copy(source: Path | SQLiteSeed, target: Path) -> None:
    """Copy and compact every private fault target so writes must grow the file."""
    target = Path(target)
    if isinstance(source, SQLiteSeed):
        source.clone(target)
    else:
        _backup_live(source, target)
    _require_standalone(target)
    with _open_copy(target) as connection:
        connection.execute("VACUUM")
        if isinstance(source, SQLiteSeed):
            _check_storage_seed(connection)


def logical_dump(path: Path) -> dict[str, list[tuple]]:
    """Every row of every table, ordered; independent of physical layout."""
    with read_only_database(path) as connection:
        tables = [
            name for (name,) in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        return {
            name: sorted(map(repr, connection.execute(f'SELECT * FROM "{name}"').fetchall()))
            for name in tables
        }


def integrity(path: Path) -> list[tuple]:
    with read_only_database(path) as connection:
        return connection.execute("PRAGMA integrity_check").fetchall()


def changed_tables(before: dict, after: dict) -> set[str]:
    return {name for name in set(before) | set(after) if before.get(name) != after.get(name)}
