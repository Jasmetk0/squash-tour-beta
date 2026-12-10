"""Production SQLite connections never pay a second physical write for freed pages.

Ubuntu's system SQLite is compiled with SECURE_DELETE (``secure_delete=1``):
each page freed inside a transaction is zero-filled and written to the WAL,
then copied into the main file by the checkpoint. A changed-length UPDATE of
a large live row (Tour authority, sporting checkpoint) therefore wrote its old
overflow chain once more. The production engine selects ``secure_delete=FAST``.
"""
from __future__ import annotations

import sqlite3
import struct
from pathlib import Path

import pytest
from sqlalchemy import text

from beta_engine.infrastructure.db.engine import DatabaseSettings, create_sqlite_engine

pytestmark = pytest.mark.pr_critical

ROW_CHARS = 2_000_000  # ~489 overflow pages of 4 KiB


def _wal_frames(database: Path) -> int:
    """mxFrame of the wal-index header (native byte order, first copy)."""
    raw = Path(str(database) + "-shm").read_bytes()[:48]
    return struct.unpack_from("<I", raw, 16)[0]


def _changed_length_update_frames(execute, database: Path) -> int:
    execute("CREATE TABLE IF NOT EXISTS big (k INTEGER PRIMARY KEY, v TEXT NOT NULL)")
    execute("INSERT INTO big VALUES (1, :v)", {"v": "a" * ROW_CHARS})
    execute("PRAGMA wal_checkpoint(TRUNCATE)")
    execute("UPDATE big SET v = :v WHERE k = 1", {"v": "b" * (ROW_CHARS + 4096)})
    return _wal_frames(database)


def test_every_production_connection_uses_fast_secure_delete(tmp_path):
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'p.db'}"))
    try:
        connections = [engine.connect() for _ in range(3)]
        try:
            for connection in connections:
                assert connection.execute(text("PRAGMA secure_delete")).scalar_one() == 2
                # The other connection PRAGMAs are unchanged.
                assert connection.execute(text("PRAGMA journal_mode")).scalar_one() == "wal"
                assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
        finally:
            for connection in connections:
                connection.close()
    finally:
        engine.dispose()


def test_large_row_rewrite_writes_its_pages_once(tmp_path):
    # Baseline on a raw connection with secure_delete forced ON (the Ubuntu
    # compile default): the freed old chain is written again.
    baseline_db = tmp_path / "secure.db"
    raw = sqlite3.connect(baseline_db, isolation_level=None)
    raw.execute("PRAGMA journal_mode=WAL")
    raw.execute("PRAGMA secure_delete=1")
    secure_frames = _changed_length_update_frames(lambda sql, p=None: raw.execute(sql, p or {}), baseline_db)
    raw.close()

    database = tmp_path / "production.db"
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{database}"))
    try:
        with engine.connect() as connection:
            def execute(sql, params=None):
                connection.execute(text(sql), params or {})
                connection.commit()

            fast_frames = _changed_length_update_frames(execute, database)
            value = connection.execute(text("SELECT v FROM big WHERE k = 1")).scalar_one()
            assert value == "b" * (ROW_CHARS + 4096)
            assert connection.execute(text("PRAGMA integrity_check")).scalar_one() == "ok"
            freelist = connection.execute(text("PRAGMA freelist_count")).scalar_one()
    finally:
        engine.dispose()

    new_pages = (ROW_CHARS + 4096) // 4092 + 1
    assert new_pages <= fast_frames <= new_pages + 16
    assert secure_frames >= fast_frames + new_pages - 16  # old chain zeroed too
    assert freelist >= ROW_CHARS // 4096 - 16  # the old chain is free, unwritten

    # A fresh process-equivalent engine reads the same committed value.
    reopened = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{database}"))
    try:
        with reopened.connect() as connection:
            assert connection.execute(text("SELECT length(v) FROM big")).scalar_one() == ROW_CHARS + 4096
            assert connection.execute(text("PRAGMA quick_check")).scalar_one() == "ok"
    finally:
        reopened.dispose()


def test_database_written_with_secure_delete_stays_compatible(tmp_path):
    database = tmp_path / "existing.db"
    raw = sqlite3.connect(database, isolation_level=None)
    raw.execute("PRAGMA journal_mode=WAL")
    raw.execute("PRAGMA secure_delete=1")
    raw.execute("CREATE TABLE big (k INTEGER PRIMARY KEY, v TEXT NOT NULL)")
    raw.execute("INSERT INTO big VALUES (1, ?)", ("x" * ROW_CHARS,))
    raw.execute("UPDATE big SET v = ? WHERE k = 1", ("y" * (ROW_CHARS // 2),))
    raw.close()

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{database}"))
    try:
        with engine.begin() as connection:
            assert connection.execute(text("SELECT v FROM big")).scalar_one() == "y" * (ROW_CHARS // 2)
            connection.execute(text("UPDATE big SET v = :v"), {"v": "z" * ROW_CHARS})
        with engine.connect() as connection:
            assert connection.execute(text("SELECT v FROM big")).scalar_one() == "z" * ROW_CHARS
            assert connection.execute(text("PRAGMA integrity_check")).scalar_one() == "ok"
    finally:
        engine.dispose()
