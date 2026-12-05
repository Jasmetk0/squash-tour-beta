"""Prove that no connection committed to one SQLite database between two points.

A Preview and the request that confirms it are separate HTTP requests with
separate transactions. A confirming writer may reuse what its Preview computed
only if the database it reads is the identical committed database that the
Preview read. This module gives exactly that proof and nothing else.

Each file-backed SQLite engine gets one dedicated read-only observer
connection. It never writes and never holds a transaction open. SQLite's
``PRAGMA data_version`` on that connection changes whenever ANY other
connection, in this or another process, commits to the database (WAL
checkpoints may change it too, which only causes a conservative miss).

A token is ``(observer, st_dev, st_ino, data_version)``. Two equal tokens, the first
read BEFORE a reader's snapshot began and the second read while the caller
holds ``BEGIN IMMEDIATE`` (so nobody else can commit afterwards), prove that
the caller's transaction sees exactly the committed state that the reader saw.
The device/inode pair rejects a replaced database file.

A token is never stored, signed or trusted as a sporting value, a content hash
or an authority. Missing support (non-SQLite, in-memory, unknown path, any
error) returns ``None``; ``None`` never equals a token, so callers run their
complete original path.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import weakref
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine

_registry_lock = threading.Lock()
_observers: weakref.WeakKeyDictionary[Engine, _Observer] = weakref.WeakKeyDictionary()
_UNSUPPORTED = object()


class _Observer:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self.connection: sqlite3.Connection | None = sqlite3.connect(
            path.as_uri() + "?mode=ro", uri=True, isolation_level=None, check_same_thread=False,
        )

    def token(self):
        with self.lock:
            if self.connection is None:
                return None
            stat = os.stat(self.path)
            version = self.connection.execute("PRAGMA data_version").fetchone()[0]
            # The observer itself (compared by identity) scopes the counter:
            # another observer of the same file has an unrelated counter.
            return (self, stat.st_dev, stat.st_ino, version)

    def close(self):
        with self.lock:
            connection, self.connection = self.connection, None
        if connection is not None:
            connection.close()


def _database_path(engine: Engine) -> Path | None:
    url = engine.url
    if url.get_backend_name() != "sqlite":
        return None
    database = url.database
    if not database or database == ":memory:" or database.startswith("file:") or url.query.get("mode") == "memory":
        return None
    path = Path(database).resolve()
    return path if path.is_file() else None


def _disposed(engine: Engine) -> None:
    # Release the file handle with the engine's pool (Windows temp cleanup);
    # a later use of the same engine opens a new observer with a new identity.
    with _registry_lock:
        observer = _observers.pop(engine, None)
    if isinstance(observer, _Observer):
        observer.close()


def _observer(engine: Engine):
    with _registry_lock:
        observer = _observers.get(engine)
        if observer is not None:
            return observer
        path = _database_path(engine)
        if path is None:
            observer = _UNSUPPORTED
        else:
            observer = _Observer(path)
            if not event.contains(engine, "engine_disposed", _disposed):
                event.listen(engine, "engine_disposed", _disposed)
            weakref.finalize(engine, observer.close)
        _observers[engine] = observer
        return observer


def commit_token(engine: Engine):
    """An opaque commit observation of ``engine``'s database, or None."""
    if not isinstance(engine, Engine):
        return None
    try:
        observer = _observer(engine)
        if observer is _UNSUPPORTED:
            return None
        return observer.token()
    except (OSError, sqlite3.Error):
        return None
