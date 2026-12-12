"""Strict Admin HTTP adapter for server-owned reviewed Run recovery operations."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from beta_engine.api.deps import get_run_restore_operations_service
from beta_engine.application.run_restore_operations_service import (
    RunRestoreOperationError, RunRestoreOperationsService,
)
from beta_engine.domain.run_branch_archive import ArchiveError, MAX_ARCHIVE_BYTES, decode

router = APIRouter(prefix="/admin/run-archives/restore", tags=["admin-run-archives"])
MAX_CONTROL_BYTES = 16 * 1024
Digest = Annotated[str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]
CommandId = Annotated[
    str, Field(min_length=97, max_length=97, pattern=r"^[0-9a-f]{64}\.[0-9a-f]{32}$"),
]
Service = Annotated[RunRestoreOperationsService, Depends(get_run_restore_operations_service)]


class StrictFields(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class PrepareFields(StrictFields):
    target_run_id: str = Field(min_length=1, max_length=128)
    prepare_request_id: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    )


class OperationIdentity(StrictFields):
    operation_id: Digest


class ReviewFields(StrictFields):
    preparation_fingerprint: Digest
    expected_preview_fingerprint: Digest


class ConsentFields(ReviewFields):
    command_id: CommandId
    explicit_confirmation: bool = False
    operator_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)


class ConfirmFields(ConsentFields):
    reviewed_at: str = Field(
        min_length=19, max_length=19,
        pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$",
    )


class ReturnPreviewFields(ReviewFields):
    replacement_command_id: CommandId
    expected_current_fingerprint: Digest


class ReturnFields(ConsentFields):
    replacement_command_id: CommandId
    expected_current_fingerprint: Digest


def _request_error(code, message, *, status=400, operation_id=None):
    raise HTTPException(status, {
        "code": code, "message": message, "operation_id": operation_id,
        "published": False, "blockers": [],
    })


def _invalid(message, operation_id=None):
    _request_error("invalid_restore_request", message, operation_id=operation_id)


def _validated(model, value, operation_id=None):
    try:
        return model.model_validate(value).model_dump()
    except ValidationError:
        _invalid("Unknown, missing or invalid restore fields.", operation_id)


def _prepare_query(request):
    pairs = request.query_params.multi_items()
    values = dict(pairs)
    if len(pairs) != len(values):
        _invalid("Each preparation query field must occur exactly once.")
    return _validated(PrepareFields, values)


async def _body(request, maximum, operation_id=None):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > maximum:
            _request_error(
                "restore_request_too_large", "Request exceeds this operation's parser budget.",
                status=413, operation_id=operation_id,
            )
        data.extend(chunk)
    return bytes(data)


async def _json_fields(request, model, operation_id):
    if request.query_params:
        _invalid("This operation accepts control fields only in its JSON body.", operation_id)
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        _request_error(
            "invalid_restore_content_type", "A JSON control body is required.",
            status=415, operation_id=operation_id,
        )
    raw = await _body(request, MAX_CONTROL_BYTES, operation_id)
    try:
        value = decode(raw)
    except ArchiveError:
        _invalid("The control body must be finite JSON with unique object keys.", operation_id)
    return _validated(model, value, operation_id)


async def _invoke(action, *args, **kwargs):
    try:
        return await run_in_threadpool(action, *args, **kwargs)
    except RunRestoreOperationError as exc:
        raise HTTPException(exc.http_status, {
            "code": exc.code, "message": str(exc), "operation_id": exc.operation_id,
            "published": exc.published, "blockers": exc.blockers,
        }) from exc


async def _operation(request, action, model):
    operation_id = _validated(OperationIdentity, request.path_params)["operation_id"]
    fields = await _json_fields(request, model, operation_id)
    return await _invoke(action, operation_id, **fields)


@router.post("/prepare", status_code=201)
async def prepare(request: Request, service: Service):
    fields = _prepare_query(request)
    raw = await _body(request, MAX_ARCHIVE_BYTES)
    return await _invoke(service.prepare, raw, **fields)


@router.post("/operations/{operation_id}/review")
async def review(request: Request, service: Service):
    return await _operation(request, service.review, ReviewFields)


@router.post("/operations/{operation_id}/confirm", status_code=201)
async def confirm(request: Request, service: Service):
    return await _operation(request, service.confirm, ConfirmFields)


@router.post("/operations/{operation_id}/return-preview")
async def preview_return(request: Request, service: Service):
    return await _operation(request, service.preview_return, ReturnPreviewFields)


@router.post("/operations/{operation_id}/return", status_code=201)
async def return_to_backup(request: Request, service: Service):
    return await _operation(request, service.return_to_backup, ReturnFields)
