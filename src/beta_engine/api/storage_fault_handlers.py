"""HTTP diagnostics for critical operational storage failures.

Without these handlers an exhausted disk, an I/O error or an expired writer
wait reached the Admin as an unstructured text ``500 Internal Server Error``.
They now return one structured JSON ``detail`` (``code``, CS/EN message,
retryability and what is known about the failed operation). Every other error
keeps exactly its previous response: these handlers add no retry, no repair
and no state change.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from beta_engine.infrastructure.db.commit_tracking import (
    committed_writes,
    new_tracker,
    request_write_tracker,
)
from beta_engine.infrastructure.db.storage_faults import (
    ROLLED_BACK,
    STORAGE_BUSY,
    StorageFault,
    classify_storage_error,
)

_LOG = logging.getLogger("beta_engine.storage_faults")
RETRY_AFTER_SECONDS = "5"
_TRACKER_KEY = "beta_engine.request_writes"


class RequestWriteTrackingMiddleware:
    """Pure ASGI: records whether this request committed a write transaction.

    The record lives in the ASGI scope, so the outermost 500 handler (which
    runs outside every user middleware) still sees it.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        tracker = scope.setdefault(_TRACKER_KEY, new_tracker())
        with request_write_tracker(tracker):
            await self.app(scope, receive, send)


def _known_fault(request: Request, fault: StorageFault) -> StorageFault:
    # Only a rollback promise can be wrong after a commit. A fault that already
    # asks for verification (the owner rule for raw OS/memory failures and
    # multi-transaction operations, #2040) keeps its own wording.
    if fault.failed_operation == ROLLED_BACK and committed_writes(request.scope.get(_TRACKER_KEY)) > 0:
        return fault.after_committed_write()
    return fault


def storage_fault_response(request: Request, fault: StorageFault) -> JSONResponse:
    fault = _known_fault(request, fault)
    _LOG.error(
        "Critical storage fault %s (%s) during %s %s; failed operation: %s",
        fault.kind, fault.source, request.method, request.url.path, fault.failed_operation,
    )
    headers = {"Retry-After": RETRY_AFTER_SECONDS} if fault.kind == STORAGE_BUSY and fault.retryable else None
    return JSONResponse(status_code=fault.http_status, content={"detail": fault.detail()}, headers=headers)


def install_storage_fault_handlers(app: FastAPI) -> None:
    app.add_middleware(RequestWriteTrackingMiddleware)

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(request: Request, exc: StarletteHTTPException):
        # Several routers convert unexpected failures into a generic 5xx. Keep
        # their response unless its actual cause is a classified storage fault.
        if exc.status_code >= 500:
            fault = classify_storage_error(exc)
            if fault is not None:
                return storage_fault_response(request, fault)
        return await http_exception_handler(request, exc)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        # Starlette still re-raises the exception after this response, so the
        # server log keeps the complete traceback exactly as before.
        fault = classify_storage_error(exc)
        if fault is not None:
            return storage_fault_response(request, fault)
        return PlainTextResponse("Internal Server Error", status_code=500)
