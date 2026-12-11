"""Whether the current request has already committed a write transaction.

A storage fault classifier can only promise "rolled back, nothing changed" if
no write of the same request reached COMMIT before the failure. Several
commands commit and then keep reading (Save reloads its audit trail and Run
state) or build a large response. A memory, I/O or lock failure at that point
must not tell the Admin to repeat an operation that already took effect.

``request_write_tracker()`` opens one request-scoped record; the engine
listeners count every successful COMMIT of a transaction that changed the
database. A COMMIT that itself fails is not counted: SQLite did not commit
it. The record is a plain mutable dict, so it is visible from the thread pool
that runs synchronous endpoints (their context is copied).

"Changed" is decided by SQLite itself: the connection's ``total_changes``
counter (every row inserted, updated or deleted, including through a raw
driver cursor, a ``WITH ... INSERT`` or a trigger) moved during the
transaction, or a schema statement ran. Statement text alone missed writes
that did not start with a DML verb (V3). A disposable engine (for example
the isolated archive validation database) is excluded: its commits are not
the request's writes.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event
from sqlalchemy.engine import Engine

_SCHEMA = ("CREATE", "DROP", "ALTER")
_WRITES = ("INSERT", "UPDATE", "DELETE", "REPLACE", *_SCHEMA)
_CURRENT: ContextVar[dict | None] = ContextVar("beta_engine_request_writes", default=None)
_WROTE = "beta_engine_wrote"
_COMMITTING = "beta_engine_committing_writes"
_CHANGES = "beta_engine_total_changes_at_begin"


def new_tracker() -> dict:
    return {"committed_writes": 0}


@contextmanager
def request_write_tracker(tracker: dict):
    token = _CURRENT.set(tracker)
    try:
        yield tracker
    finally:
        _CURRENT.reset(token)


def committed_writes(tracker: dict | None) -> int:
    return 0 if tracker is None else int(tracker.get("committed_writes", 0))


def note_committed_write() -> None:
    """Record a durable non-SQLite publish (an atomic file rename) of this request.

    After it, a fault in the same request may no longer be reported as a
    rollback: the new file is already the one every reader sees.
    """
    tracker = _CURRENT.get()
    if tracker is not None:
        tracker["committed_writes"] += 1


def _total_changes(conn):
    try:
        return conn.connection.driver_connection.total_changes
    except Exception:  # noqa: BLE001 - a non-SQLite or closed driver: rely on statement text
        return None


def _before_cursor_execute(conn, _cursor, statement, *_execution):
    if statement.lstrip()[:7].upper().startswith(_WRITES):
        conn.info[_WROTE] = True


def _changed(conn) -> bool:
    at_begin = conn.info.pop(_CHANGES, None)
    now = _total_changes(conn)
    moved = at_begin is not None and now is not None and now != at_begin
    return bool(conn.info.pop(_WROTE, False)) or moved


def _commit(conn):
    tracker = _CURRENT.get()
    wrote = _changed(conn)
    if tracker is not None and wrote:
        # Counted now; handle_error takes it back if the DBAPI COMMIT fails.
        tracker["committed_writes"] += 1
        conn.info[_COMMITTING] = tracker


def _rollback(conn):
    conn.info.pop(_WROTE, None)
    conn.info.pop(_CHANGES, None)
    conn.info.pop(_COMMITTING, None)


def _handle_error(context):
    connection = context.connection
    if connection is None or context.statement is not None:
        return  # a statement failure, not a failed COMMIT
    tracker = connection.info.pop(_COMMITTING, None)
    if tracker is not None:
        tracker["committed_writes"] -= 1


def _begin(conn):
    conn.info.pop(_COMMITTING, None)
    conn.info[_CHANGES] = _total_changes(conn)


_LISTENERS = (
    ("before_cursor_execute", _before_cursor_execute),
    ("commit", _commit),
    ("rollback", _rollback),
    ("handle_error", _handle_error),
    ("begin", _begin),
)


def install_commit_tracking(engine: Engine) -> None:
    for name, listener in _LISTENERS:
        event.listen(engine, name, listener)


def exclude_from_request_tracking(engine: Engine) -> None:
    """A disposable engine whose commits never count as the request's own writes."""
    for name, listener in _LISTENERS:
        if event.contains(engine, name, listener):
            event.remove(engine, name, listener)
