"""Admin-only, read-only physical storage health of the running engine."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.concurrency import run_in_threadpool

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.infrastructure.db.storage_health import inspect_storage

router = APIRouter(prefix="/admin/storage", tags=["admin-storage"])


@router.get("/health")
async def storage_health(
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    integrity: Annotated[Literal["none", "quick", "full"], Query()] = "none",
):
    """Free space, file sizes, journal mode and an optional SQLite integrity check.

    Opens a separate read-only connection: no write, checkpoint or repair, and in
    WAL mode it never blocks a writer. ``full`` reads every page and can take a
    while on a long Run; it runs in the thread pool.
    """
    database = runtime.repository._engine.url.database
    if not database or database == ":memory:":
        raise HTTPException(
            status_code=409,
            detail={"code": "storage_health_unsupported", "message": "Only a file SQLite database has physical storage health"},
        )
    return await run_in_threadpool(inspect_storage, database, integrity=integrity)
