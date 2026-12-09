"""Explicit SQLite durability for every engine connection.

A Save or command acknowledged to the operator must survive a power loss or
OS crash, not only a process kill. In WAL mode that requires
``synchronous=FULL``: with ``NORMAL`` the most recent committed transactions
may roll back after power loss (the database stays consistent, but an already
acknowledged Saved Revision can disappear). The engine previously inherited
the value compiled into the SQLite library. CPython's bundled builds and
Ubuntu's library use FULL, but ``SQLITE_DEFAULT_WAL_SYNCHRONOUS`` is a build
option, so this pins the guarantee instead of relying on the platform.

On builds that already default to FULL this changes nothing: same file
format, same journal mode, same I/O.
"""

from __future__ import annotations

import sqlite3

from sqlalchemy import Engine, event

SYNCHRONOUS_FULL = 2


def install_durability_pragmas(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _durable_commits(dbapi_connection: object, _connection_record: object) -> None:
        if not isinstance(dbapi_connection, sqlite3.Connection):
            return
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA synchronous=FULL")
        finally:
            cursor.close()
