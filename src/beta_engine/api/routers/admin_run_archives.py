"""Binary archive endpoints; no uploaded path, SQL or source registry is used."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.application.run_archive_copy_command_service import (
    CopyConfirmRequest, CopyPreviewRequest, RunArchiveCopyCommandService,
)
from beta_engine.application.run_branch_archive_service import (
    RunBranchArchiveService,
    validate_compact_snapshot,
)
from beta_engine.domain.run_branch_archive import ID, MAX_ARCHIVE_BYTES, MAX_CUSTOM_BRANCHES, ArchiveError

router = APIRouter(prefix="/admin/run-archives", tags=["admin-run-archives"])
COMPACT_MEDIA_TYPE = "application/vnd.squash.compact-snapshot+json"


class ExportSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(min_length=1, max_length=128)
    branch_id: str = Field(min_length=1, max_length=128)
    mode: Literal["branch", "full_run", "custom", "compact"] = "branch"
    selected_branch_ids: list[ID] = Field(default_factory=list, max_length=MAX_CUSTOM_BRANCHES)

    @model_validator(mode="after")
    def validate_selection(self):
        if self.mode == "custom":
            ids = set(self.selected_branch_ids)
            if len(ids) < 2 or len(ids) != len(self.selected_branch_ids) or self.branch_id not in ids:
                raise ValueError("Custom export requires two or more unique Branches including branch_id")
        elif self.selected_branch_ids:
            raise ValueError("selected_branch_ids is only valid for custom export")
        return self

    def compact_arguments(self):
        return self.model_dump(exclude={"mode", "selected_branch_ids"})

    def export_arguments(self):
        return {
            **self.model_dump(exclude={"mode", "selected_branch_ids"}),
            "full_run": self.mode == "full_run",
            "custom_branch_ids": tuple(sorted(self.selected_branch_ids)),
        }


class ExportRequest(ExportSelection):
    expected_head_revision_id: str = Field(min_length=1, max_length=128)
    expected_archive_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


def _error(exc):
    code = exc.code if isinstance(exc, ArchiveError) else "archive_validation_failed"
    raise HTTPException(409, {"code": code, "message": str(exc)}) from exc


async def _read(request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_ARCHIVE_BYTES:
            raise HTTPException(
                413,
                {
                    "code": "archive_request_too_large",
                    "message": "Archive exceeds this operation's parser budget",
                },
            )
        data.extend(chunk)
    return bytes(data)


@router.post("/export/preview")
def export_preview(
    payload: ExportSelection, runtime: Annotated[ApiRuntime, Depends(get_runtime)]
):
    try:
        service = RunBranchArchiveService(runtime.repository)
        if payload.mode == "compact":
            return service.compact_preview(**payload.compact_arguments())
        return service.export_preview(**payload.export_arguments())
    except (ValueError, TypeError, KeyError) as exc:
        _error(exc)


@router.post("/export")
def export(
    payload: ExportRequest, runtime: Annotated[ApiRuntime, Depends(get_runtime)]
):
    try:
        service = RunBranchArchiveService(runtime.repository)
        if payload.mode == "compact":
            return Response(
                service.compact_export(**payload.compact_arguments()),
                media_type=COMPACT_MEDIA_TYPE,
                headers={
                    "Content-Disposition": 'attachment; filename="compact-snapshot-v1.sqsnap"'
                },
            )
        raw = service.export(**payload.export_arguments())
        filename = {
            "full_run": "full-run-v1.sqbranch",
            "custom": "custom-run-v1.sqbranch",
            "branch": "saved-branch-v1.sqbranch",
        }[payload.mode]
        return Response(
            raw,
            media_type="application/vnd.squash.saved-branch+json",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            },
        )
    except (ValueError, TypeError, KeyError) as exc:
        _error(exc)


@router.post("/compact/validate")
async def compact_validate(request: Request):
    """Validate uploaded Compact snapshot bytes alone; no database is opened."""
    raw = await _read(request)
    from starlette.concurrency import run_in_threadpool

    try:
        return await run_in_threadpool(validate_compact_snapshot, raw)
    except (ValueError, TypeError, KeyError) as exc:
        _error(exc)


@router.post("/import/preview")
async def import_preview(
    request: Request, runtime: Annotated[ApiRuntime, Depends(get_runtime)]
):
    raw = await _read(request)
    # The heavy parser/replay runs in the thread pool, like the normal synchronous
    # command routes; it must not block unrelated ASGI requests.
    from starlette.concurrency import run_in_threadpool

    try:
        return await run_in_threadpool(
            RunBranchArchiveService(runtime.repository).import_preview, raw
        )
    except (ValueError, TypeError, KeyError) as exc:
        _error(exc)


@router.post("/import/confirm", status_code=201)
async def import_confirm(
    request: Request,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    command_id: str = Query(min_length=1, max_length=128),
    expected_preview_fingerprint: str = Query(pattern=r"^[0-9a-f]{64}$"),
    explicit_confirmation: bool = False,
    operator_label: str = Query(default="", max_length=160),
    audit_reason: str = Query(default="", max_length=1000),
):
    raw = await _read(request)
    from starlette.concurrency import run_in_threadpool

    try:
        return await run_in_threadpool(
            RunBranchArchiveService(runtime.repository).confirm,
            raw,
            command_id=command_id,
            expected_preview_fingerprint=expected_preview_fingerprint,
            explicit_confirmation=explicit_confirmation,
            operator_label=operator_label,
            audit_reason=audit_reason,
        )
    except (ValueError, TypeError, KeyError) as exc:
        _error(exc)


class CopyPreviewQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command_id: str = Field(min_length=1, max_length=128)
    target_display_name: str | None = Field(default=None, max_length=256)
    created_at: str | None = Field(default=None, min_length=19, max_length=32)


class CopyConfirmQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command_id: str = Field(min_length=1, max_length=128)
    target_display_name: str = Field(min_length=1, max_length=256)
    created_at: str = Field(min_length=19, max_length=32)
    expected_source_archive_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_candidate_archive_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_plan_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    explicit_confirmation: bool = False
    operator_label: str = Field(default="", max_length=160)
    audit_reason: str = Field(default="", max_length=1000)


@router.post("/import/copy/preview")
async def import_copy_preview(
    request: Request,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    query: Annotated[CopyPreviewQuery, Query()],
):
    raw = await _read(request)
    from starlette.concurrency import run_in_threadpool

    try:
        return await run_in_threadpool(
            RunArchiveCopyCommandService(runtime.repository).preview,
            raw, request=CopyPreviewRequest(**query.model_dump()),
        )
    except (ValueError, TypeError, KeyError) as exc:
        _error(exc)


@router.post("/import/copy/confirm", status_code=201)
async def import_copy_confirm(
    request: Request,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    query: Annotated[CopyConfirmQuery, Query()],
):
    raw = await _read(request)
    from starlette.concurrency import run_in_threadpool

    try:
        return await run_in_threadpool(
            RunArchiveCopyCommandService(runtime.repository).confirm,
            raw, request=CopyConfirmRequest(**query.model_dump()),
        )
    except (ValueError, TypeError, KeyError) as exc:
        _error(exc)
