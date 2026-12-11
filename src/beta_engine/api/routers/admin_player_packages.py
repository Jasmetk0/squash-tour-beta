"""Global Player sources and explicit, isolated staging; no implicit Run writes."""
from __future__ import annotations

import base64
import binascii
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.application.player_package_source_service import PlayerPackageSourceService

router = APIRouter(prefix="/admin/player-packages", tags=["admin-player-packages"])
MAX_UPLOAD_BYTES = 8 * 1024 * 1024


def source_service(runtime: ApiRuntime = Depends(get_runtime)):
    return PlayerPackageSourceService(runtime.repository)


def _error(exc: ValueError) -> HTTPException:
    code = getattr(exc, "code", "player_package_invalid")
    return HTTPException(
        404 if code in {"source_not_found", "stage_not_found"} else 409,
        {"code": code, "message": str(exc)},
    )


class StageUpload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["json", "csv", "xlsx"]
    content_base64: str = Field(max_length=4 * ((MAX_UPLOAD_BYTES + 2) // 3))


class StageRevision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=1, strict=True)
    document: dict[str, Any]


class StageSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected_entity_ids: list[str] | None = None
    allow_drafts: bool = False


class StagePublication(StageSelection):
    expected_revision: int = Field(ge=1, strict=True)
    expected_preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    command_id: str = Field(min_length=1, max_length=128)
    explicit_confirmation: Literal[True]


@router.get("")
def list_sources(service: PlayerPackageSourceService = Depends(source_service)):
    return {"packages": service.list_packages()}


@router.post("/stages", status_code=201)
def create_stage(request: StageUpload, service: PlayerPackageSourceService = Depends(source_service)):
    try:
        data = base64.b64decode(request.content_base64, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(422, {"code": "invalid_base64", "message": "Invalid file encoding"}) from exc
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, {"code": "file_too_large", "message": "File exceeds 8 MiB"})
    try:
        return service.create_stage(data, request.format)
    except ValueError as exc:
        raise _error(exc) from exc


@router.get("/stages/{stage_id}")
def get_stage(stage_id: str, service: PlayerPackageSourceService = Depends(source_service)):
    try:
        return service.get_stage(stage_id)
    except ValueError as exc:
        raise _error(exc) from exc


@router.put("/stages/{stage_id}")
def revise_stage(stage_id: str, request: StageRevision,
                 service: PlayerPackageSourceService = Depends(source_service)):
    try:
        return service.revise_stage(stage_id, request.expected_revision, document=request.document)
    except ValueError as exc:
        raise _error(exc) from exc


@router.post("/stages/{stage_id}/preview")
def preview_stage(stage_id: str, request: StageSelection,
                  service: PlayerPackageSourceService = Depends(source_service)):
    try:
        return service.preview_stage(stage_id, selected_entity_ids=request.selected_entity_ids,
                                     allow_drafts=request.allow_drafts)
    except ValueError as exc:
        raise _error(exc) from exc


@router.post("/stages/{stage_id}/confirm")
def publish_stage(stage_id: str, request: StagePublication,
                  service: PlayerPackageSourceService = Depends(source_service)):
    try:
        return service.publish_stage(
            stage_id, request.expected_revision, request.expected_preview_fingerprint,
            request.selected_entity_ids, request.command_id, allow_drafts=request.allow_drafts,
        )
    except ValueError as exc:
        raise _error(exc) from exc


@router.get("/{package_id}/versions")
def list_versions(package_id: str, service: PlayerPackageSourceService = Depends(source_service)):
    try:
        return {"versions": service.list_versions(package_id)}
    except ValueError as exc:
        raise _error(exc) from exc


@router.get("/{package_id}/versions/{source_version}")
def get_version(package_id: str, source_version: int,
                service: PlayerPackageSourceService = Depends(source_service)):
    try:
        return service.get_version(package_id, source_version)
    except ValueError as exc:
        raise _error(exc) from exc


@router.get("/{package_id}/versions/{source_version}/export")
def export_version(package_id: str, source_version: int, format: Literal["json", "csv", "xlsx"] = "json",
                   service: PlayerPackageSourceService = Depends(source_service)):
    try:
        content = service.export_version(package_id, source_version, format)
        version = service.get_version(package_id, source_version)
        safe_id = version["package_id"]
        media = {"json": "application/json", "csv": "text/csv; charset=utf-8",
                 "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}[format]
        return Response(content, media_type=media,
                        headers={"Content-Disposition": f'attachment; filename="{safe_id}-v{source_version}.{format}"'})
    except ValueError as exc:
        raise _error(exc) from exc
