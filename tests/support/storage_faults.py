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

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from sqlalchemy import event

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


def compact_copy(source: Path, target: Path) -> None:
    """Online-backup copy without free pages, so writes must grow the file."""
    with closing(sqlite3.connect(source)) as origin, closing(sqlite3.connect(target)) as copy:
        origin.backup(copy)
    connection = sqlite3.connect(target)
    try:
        connection.execute("VACUUM")
    finally:
        connection.close()


def logical_dump(path: Path) -> dict[str, list[tuple]]:
    """Every row of every table, ordered; independent of physical layout."""
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        tables = [
            name for (name,) in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        return {
            name: sorted(map(repr, connection.execute(f'SELECT * FROM "{name}"').fetchall()))
            for name in tables
        }
    finally:
        connection.close()


def integrity(path: Path) -> list[tuple]:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return connection.execute("PRAGMA integrity_check").fetchall()
    finally:
        connection.close()


def changed_tables(before: dict, after: dict) -> set[str]:
    return {name for name in set(before) | set(after) if before.get(name) != after.get(name)}
