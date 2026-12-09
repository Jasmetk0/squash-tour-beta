"""A real engine server process that kills itself at one transaction phase.

Usage (child process only): ``python -m tests.support.crash_server DB_URL PORT
PHASE PATH_SUFFIX ID_START``. The first POST whose path ends with PATH_SUFFIX
arms the hook; the process then ends with ``os._exit(CRASH_EXIT_CODE)`` (no
cleanup, no rollback, no flush: the same as a kill or an OOM termination) at:

* ``first_write``   - the first INSERT/UPDATE/DELETE of the armed request;
* ``before_commit`` - after all its writes, immediately before the DBAPI COMMIT;
* ``after_commit``  - immediately after that COMMIT returned, before any reply.

``none`` never kills (an ordinary second engine instance). Read-only
transactions never trigger a phase.
"""

from __future__ import annotations

import itertools
import os
import sys
from types import SimpleNamespace

CRASH_EXIT_CODE = 86
_WRITES = ("INSERT", "UPDATE", "DELETE", "REPLACE")


class _CrashHooks:
    """Ends the process at one phase of the first armed write transaction."""

    def __init__(self, phase: str):
        self.phase = phase
        self.armed = False
        self.wrote = False
        self.committing = False

    def _crash_at(self, phase: str) -> None:
        if self.phase == phase:
            sys.stdout.flush()
            os._exit(CRASH_EXIT_CODE)

    def before_cursor_execute(self, _conn, _cursor, statement, *_args):
        if not self.armed or not statement.lstrip().upper().startswith(_WRITES):
            return
        self._crash_at("first_write")
        self.wrote = True

    def commit(self, _conn):
        if not (self.armed and self.wrote):
            return
        self._crash_at("before_commit")
        self.committing = True

    def after_commit(self, _session):
        if self.committing:
            self._crash_at("after_commit")

    def arms(self, method: str, path: str, suffix: str) -> bool:
        return self.phase != "none" and method == "POST" and path.endswith(suffix)


def main(argv):
    database_url, port, phase, suffix, id_start = argv[1], int(argv[2]), argv[3], argv[4], int(argv[5])

    import uvicorn
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    from sqlalchemy.orm import Session

    import beta_engine.api.deps as deps
    from beta_engine.main import create_app

    counter = itertools.count(id_start)
    deps.uuid4 = lambda: SimpleNamespace(hex=f"{next(counter):032x}")
    hooks = _CrashHooks(phase)
    event.listen(Engine, "before_cursor_execute", hooks.before_cursor_execute)
    event.listen(Engine, "commit", hooks.commit)
    event.listen(Session, "after_commit", hooks.after_commit)

    app = create_app(database_url=database_url)

    @app.middleware("http")
    async def _arm(request, call_next):
        if hooks.arms(request.method, request.url.path, suffix):
            hooks.armed = True
        return await call_next(request)

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="error")


if __name__ == "__main__":
    main(sys.argv)
