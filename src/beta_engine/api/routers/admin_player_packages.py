"""Global Player sources and explicit, isolated staging; no implicit Run writes."""
from __future__ import annotations

import base64
import binascii
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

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
    document: dict[str, Any] | None = None
    document_json: str | None = Field(default=None, max_length=MAX_UPLOAD_BYTES)
    edits: list[dict[str, Any]] | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def one_revision_kind(self):
        if sum(value is not None for value in (self.document, self.document_json, self.edits)) != 1:
            raise ValueError("Choose exactly one revision representation")
        return self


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
        if request.edits is not None:
            return service.revise_stage_fields(stage_id, request.expected_revision, edits=request.edits)
        if request.document_json is not None:
            return service.revise_stage_json(stage_id, request.expected_revision, document_json=request.document_json)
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


# This surface adds only the Player application intent. The actual writes,
# monotonic identities, CAS, receipt and Save ownership stay in Package authority.
from beta_engine.application.player_package_run_review import PlayerApplicationIntent
from beta_engine.application.run_package_service import (
    RunPackageService, RunPackageConflictError, RunPackageNotFoundError,
)
from beta_engine.domain.run_packages import CanonicalPackageDocument

run_router = APIRouter(
    prefix="/admin/runs/{run_id}/branches/{branch_id}/player-packages",
    tags=["admin-player-packages"],
)


class PlayerSourceSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    package_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    source_version: int = Field(ge=1)
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class PlayerRunPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document: CanonicalPackageDocument | None = None
    source: PlayerSourceSelection | None = None
    application: PlayerApplicationIntent

    @model_validator(mode="after")
    def one_source(self):
        if (self.document is None) == (self.source is None):
            raise ValueError("Choose exactly one immutable source or explicit document")
        return self

    def source_document(self, repository):
        if self.document is not None:
            return self.document
        source = PlayerPackageSourceService(repository).get_version(
            self.source.package_id, self.source.source_version,
        )
        if source["source_fingerprint"] != self.source.source_fingerprint:
            raise ValueError("Immutable Player source fingerprint differs from reviewed source")
        return CanonicalPackageDocument.model_validate(source["document"])


class PlayerRunConfirmRequest(PlayerRunPreviewRequest):
    expected_head_revision_id: str = Field(min_length=1)
    expected_draft_version: int = Field(ge=0, strict=True)
    expected_state_fingerprint: str | None
    expected_preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    explicit_confirmation: Literal[True]


@run_router.post("/preview")
def preview_run_players(
    run_id: str, branch_id: str, request: PlayerRunPreviewRequest,
    runtime: ApiRuntime = Depends(get_runtime),
):
    try:
        preview = RunPackageService(runtime.repository).preview(
            run_id=run_id, branch_id=branch_id, document=request.source_document(runtime.repository),
            player_application=request.application.model_dump(mode="json"),
        )
        return {**preview.model_dump(mode="json"), "preview_fingerprint": preview.preview_fingerprint}
    except RunPackageNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@run_router.post("/confirm")
def confirm_run_players(
    run_id: str, branch_id: str, request: PlayerRunConfirmRequest,
    runtime: ApiRuntime = Depends(get_runtime),
):
    try:
        intent = request.application
        result = RunPackageService(runtime.repository).confirm(
            run_id=run_id, branch_id=branch_id, document=request.source_document(runtime.repository),
            player_application=intent.model_dump(mode="json"),
            command_id=intent.command_id,
            selected_entities=tuple(intent.selected_entities),
            conflict_resolutions=intent.conflict_resolutions,
            expected_head_revision_id=request.expected_head_revision_id,
            expected_draft_version=request.expected_draft_version,
            expected_state_fingerprint=request.expected_state_fingerprint,
            expected_preview_fingerprint=request.expected_preview_fingerprint,
        )
        return {
            "state": result.state.model_dump(mode="json") if result.state else None,
            "state_fingerprint": result.state.fingerprint if result.state else None,
            "draft_version": result.draft_version,
            "already_applied": result.already_applied, "command_id": result.command_id,
        }
    except RunPackageNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (RunPackageConflictError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc
