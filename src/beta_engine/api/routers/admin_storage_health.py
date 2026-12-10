"""Admin-only, read-only physical storage health of the running engine."""

from __future__ import annotations

from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.concurrency import run_in_threadpool

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.infrastructure.db.storage_health import inspect_storage

router = APIRouter(prefix="/admin/storage", tags=["admin-storage"])

# An integrity check holds one read snapshot for its whole duration; while it
# is open SQLite cannot reset the WAL, which then grows with every write of a
# running simulation. Online checks are therefore bounded in time and one at a
# time per server; the unbounded check is the offline CLI.
ONLINE_INTEGRITY_BUDGET_SECONDS = 30.0
_integrity_check = Lock()


def _bounded_inspection(database, integrity):
    return inspect_storage(database, integrity=integrity, budget_seconds=ONLINE_INTEGRITY_BUDGET_SECONDS)


@router.get("/health")
async def storage_health(
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    integrity: Annotated[Literal["none", "quick", "full"], Query()] = "none",
):
    """Free space, file sizes, journal mode and an optional SQLite integrity check.

    Opens a separate read-only connection: no write, checkpoint or repair, and in
    WAL mode it never blocks a writer. An integrity check is limited to
    ``ONLINE_INTEGRITY_BUDGET_SECONDS`` and to one at a time; beyond the budget
    it is interrupted and reported as incomplete (use the offline CLI).
    """
    database = runtime.repository._engine.url.database
    if not database or database == ":memory:":
        raise HTTPException(
            status_code=409,
            detail={"code": "storage_health_unsupported", "message": "Only a file SQLite database has physical storage health"},
        )
    if integrity == "none":
        return await run_in_threadpool(inspect_storage, database)
    if not _integrity_check.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "storage_check_in_progress",
                "message": "An integrity check is already running on this server; wait for its result.",
                "message_cs": "Na tomto serveru už běží kontrola integrity; počkejte na její výsledek.",
            },
        )
    try:
        return await run_in_threadpool(_bounded_inspection, database, integrity)
    finally:
        _integrity_check.release()


@router.get("/preflight")
async def operational_preflight(runtime: Annotated[ApiRuntime, Depends(get_runtime)]):
    """Advisory, read-only checks before continuing a simulation; never blocks anything."""
    from beta_engine.application.operational_preflight import operational_preflight as preflight

    database = runtime.repository._engine.url.database
    file_database = database if database and database != ":memory:" else None
    return await run_in_threadpool(preflight, runtime.repository._session_factory, file_database)
