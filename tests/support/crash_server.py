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
    state = {"armed": False, "wrote": False, "committing": False}

    def crash():
        sys.stdout.flush()
        os._exit(CRASH_EXIT_CODE)

    @event.listens_for(Engine, "before_cursor_execute")
    def _write(_conn, _cursor, statement, *_args):
        if state["armed"] and statement.lstrip().upper().startswith(_WRITES):
            if phase == "first_write":
                crash()
            state["wrote"] = True

    @event.listens_for(Engine, "commit")
    def _before_commit(_conn):
        if state["armed"] and state["wrote"]:
            if phase == "before_commit":
                crash()
            state["committing"] = True

    @event.listens_for(Session, "after_commit")
    def _after_commit(_session):
        if state["committing"] and phase == "after_commit":
            crash()

    app = create_app(database_url=database_url)

    @app.middleware("http")
    async def _arm(request, call_next):
        if phase != "none" and request.method == "POST" and request.url.path.endswith(suffix):
            state["armed"] = True
        return await call_next(request)

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="error")


if __name__ == "__main__":
    main(sys.argv)
