"""Whether the current request has already committed a write transaction.

A storage fault classifier can only promise "rolled back, nothing changed" if
no write of the same request reached COMMIT before the failure. Several
commands commit and then keep reading (Save reloads its audit trail and Run
state) or build a large response. A memory, I/O or lock failure at that point
must not tell the Admin to repeat an operation that already took effect.

``request_write_tracker()`` opens one request-scoped record; the engine
listeners count every successful COMMIT of a transaction that executed a
write statement. A COMMIT that itself fails is not counted: SQLite did not
commit it. The record is a plain mutable dict, so it is visible from the
thread pool that runs synchronous endpoints (their context is copied).
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event
from sqlalchemy.engine import Engine

_WRITES = ("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER")
_CURRENT: ContextVar[dict | None] = ContextVar("beta_engine_request_writes", default=None)
_WROTE = "beta_engine_wrote"
_COMMITTING = "beta_engine_committing_writes"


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


def _before_cursor_execute(conn, _cursor, statement, *_execution):
    if statement.lstrip()[:7].upper().startswith(_WRITES):
        conn.info[_WROTE] = True


def _commit(conn):
    tracker = _CURRENT.get()
    wrote = conn.info.pop(_WROTE, False)
    if tracker is not None and wrote:
        # Counted now; handle_error takes it back if the DBAPI COMMIT fails.
        tracker["committed_writes"] += 1
        conn.info[_COMMITTING] = tracker


def _rollback(conn):
    conn.info.pop(_WROTE, None)
    conn.info.pop(_COMMITTING, None)


def _handle_error(context):
    connection = context.connection
    if connection is None or context.statement is not None:
        return  # a statement failure, not a failed COMMIT
    tracker = connection.info.pop(_COMMITTING, None)
    if tracker is not None:
        tracker["committed_writes"] -= 1


def _checkin_clear(conn):
    conn.info.pop(_COMMITTING, None)


def install_commit_tracking(engine: Engine) -> None:
    event.listen(engine, "before_cursor_execute", _before_cursor_execute)
    event.listen(engine, "commit", _commit)
    event.listen(engine, "rollback", _rollback)
    event.listen(engine, "handle_error", _handle_error)
    event.listen(engine, "begin", _checkin_clear)
