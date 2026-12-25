"""Dedicated Managed Gen II Admin HTTP routes for streaming portable career export/import & jobs."""

from __future__ import annotations

import re
import shutil
from collections.abc import Awaitable, Callable, Iterator
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from beta_engine.experiment_gen2.managed_registry import (
    ManagedConflictError,
    ManagedNotFoundError,
    ManagedRegistryError,
)
from beta_engine.experiment_gen2.portable import (
    ARCHIVE_FILENAME,
    ARCHIVE_MEDIA_TYPE,
    COMPACT_SNAPSHOT_FILENAME,
    CUSTOM_ARCHIVE_FILENAME,
    ManagedPortableArchiveService,
    PortableArchiveError,
    PortableArchiveJobManager,
)
from beta_engine.experiment_gen2.portable.models import STREAM_CHUNK_BYTES

ID = r"[A-Za-z0-9_-]{1,128}"
ARCHIVE_BASE = "/admin/gen2/archives"
ARCHIVE_UPLOAD_ROUTES = frozenset(
    {
        ARCHIVE_BASE + "/import/preview",
        ARCHIVE_BASE + "/import/confirm",
        ARCHIVE_BASE + "/jobs/import/preview",
        ARCHIVE_BASE + "/jobs/import/confirm",
    }
)
ARCHIVE_UPLOAD_TYPES = frozenset({ARCHIVE_MEDIA_TYPE, "application/octet-stream"})
MAX_ARCHIVE_UPLOAD_BYTES = 512 * 1024 * 1024
EXPORT_MODES = frozenset({"full_run", "custom_branches", "compact_snapshot"})
IMPORT_MODES = frozenset({"new", "replace_existing", "independent_copy"})


class ArchiveExportPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(strict=True, pattern=rf"^{ID}$")
    mode: str = Field(default="full_run", strict=True)
    selected_branch_ids: list[str] | None = None
    branch_id: str | None = Field(default=None, strict=True, pattern=rf"^{ID}$")


class ArchiveExportRequest(ArchiveExportPreviewRequest):
    expected_branch_heads: dict[str, list[str]]
    expected_archive_digest: str = Field(strict=True, pattern=r"^[a-f0-9]{64}$")


def _export_filename(mode: str) -> str:
    if mode == "custom_branches":
        return CUSTOM_ARCHIVE_FILENAME
    if mode == "compact_snapshot":
        return COMPACT_SNAPSHOT_FILENAME
    return ARCHIVE_FILENAME


def _raise_archive_http_error(exc: Exception) -> None:
    if isinstance(exc, PortableArchiveError):
        status = 404 if exc.code == "run_not_found" else (413 if exc.code == "archive_too_large" else 409)
        raise HTTPException(status, {"code": exc.code, "message": str(exc)}) from exc
    if isinstance(exc, ManagedNotFoundError):
        raise HTTPException(404, {"code": "run_not_found", "message": str(exc)}) from exc
    if isinstance(exc, ManagedConflictError):
        raise HTTPException(409, {"code": "managed_conflict", "message": str(exc)}) from exc
    raise HTTPException(409, {"code": "archive_failed", "message": str(exc)}) from exc


async def _stream_upload_to_file(request: Request, target_path: Path) -> int:
    """Stream HTTP upload directly to disk without buffering the whole archive in RAM."""
    written = 0
    with target_path.open("wb") as handle:
        async for chunk in request.stream():
            if not chunk:
                continue
            written += len(chunk)
            if written > MAX_ARCHIVE_UPLOAD_BYTES:
                raise HTTPException(
                    413, {"code": "archive_too_large", "message": "Archive exceeds supported upload budget"}
                )
            handle.write(chunk)
    return written


def _iter_file_and_cleanup(file_path: Path, cleanup_dir: Path | None) -> Iterator[bytes]:
    try:
        with file_path.open("rb") as handle:
            while chunk := handle.read(STREAM_CHUNK_BYTES):
                yield chunk
    finally:
        if cleanup_dir is not None:
            shutil.rmtree(cleanup_dir, ignore_errors=True)


def _validate_mode(mode: str, allowed: frozenset[str], code: str) -> None:
    if mode not in allowed:
        raise HTTPException(422, {"code": code, "message": f"Unsupported mode: {mode}"})


def project_local_run_envelope(value: Any, *, local_run_id: str, sporting_run_id: str) -> Any:
    """Expose local_run_id as HTTP routing envelope while preserving immutable sporting_run_id."""
    if local_run_id == sporting_run_id or not isinstance(value, dict):
        return value
    projected = dict(value)
    if projected.get("run_id") == sporting_run_id:
        projected["run_id"] = local_run_id
    for nested_key in ("saved_revision", "saved_projection", "selected"):
        nested = projected.get(nested_key)
        if isinstance(nested, dict) and nested.get("run_id") == sporting_run_id:
            projected[nested_key] = {**nested, "run_id": local_run_id}
    projected["sporting_run_id"] = sporting_run_id
    return projected


async def forward_child_app(
    child: FastAPI,
    child_scope: dict[str, Any],
    receive: Any,
    send: Any,
    *,
    local_run_id: str,
    sporting_run_id: str,
    snapshot_header_fn: Callable[[], tuple[bytes, bytes]] | None,
) -> None:
    """Forward ASGI request to child app, projecting envelope run_id only for independent copies."""
    if local_run_id == sporting_run_id:
        async def passthrough_send(event):
            if event["type"] == "http.response.start" and snapshot_header_fn is not None and 200 <= event["status"] < 300:
                event["headers"] = [*event.get("headers", ()), snapshot_header_fn()]
            await send(event)

        await child(child_scope, receive, passthrough_send)
        return

    import json

    start_event: dict[str, Any] | None = None
    body_chunks: list[bytes] = []

    async def capture_send(event):
        nonlocal start_event
        if event["type"] == "http.response.start":
            start_event = dict(event)
            return
        if event["type"] == "http.response.body":
            body_chunks.append(event.get("body", b""))

    await child(child_scope, receive, capture_send)
    assert start_event is not None
    raw_body = b"".join(body_chunks)
    headers = list(start_event.get("headers", ()))
    is_json = any(k.lower() == b"content-type" and b"application/json" in v.lower() for k, v in headers)
    if is_json and raw_body:
        try:
            parsed = json.loads(raw_body.decode("utf-8"))
            projected = project_local_run_envelope(
                parsed, local_run_id=local_run_id, sporting_run_id=sporting_run_id
            )
            raw_body = json.dumps(projected, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            headers = [(k, v) for k, v in headers if k.lower() != b"content-length"]
            headers.append((b"content-length", str(len(raw_body)).encode("ascii")))
        except ValueError:
            pass
    if snapshot_header_fn is not None and 200 <= start_event["status"] < 300:
        headers.append(snapshot_header_fn())
    start_event["headers"] = headers
    await send(start_event)
    await send({"type": "http.response.body", "body": raw_body, "more_body": False})


def register_portable_archive_routes(
    app: FastAPI,
    *,
    root: Path,
    archive_service: ManagedPortableArchiveService,
    job_manager: PortableArchiveJobManager,
    open_primary: Callable[[str], Any],
    has_live_draft: Callable[[str], bool],
    close_active_runtime: Callable[[], Awaitable[None]],
) -> None:
    """Mount streaming synchronous and job-tracked portable archive endpoints onto Managed Admin."""

    @app.post(ARCHIVE_BASE + "/export/preview")
    async def archive_export_preview(body: ArchiveExportPreviewRequest):
        _validate_mode(body.mode, EXPORT_MODES, "unsupported_export_mode")
        async with app.state.lock:
            try:
                open_primary(body.run_id)
                return archive_service.export_preview(
                    body.run_id,
                    mode=body.mode,  # type: ignore[arg-type]
                    selected_branch_ids=body.selected_branch_ids,
                    branch_id=body.branch_id,
                    has_live_unsaved_draft=has_live_draft(body.run_id),
                )
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _raise_archive_http_error(exc)

    @app.post(ARCHIVE_BASE + "/export")
    async def archive_export(body: ArchiveExportRequest):
        _validate_mode(body.mode, EXPORT_MODES, "unsupported_export_mode")
        temp_dir = Path(mkdtemp(prefix=".gen2-http-exp-", dir=root))
        out_path = temp_dir / "export.sqg2"
        try:
            async with app.state.lock:
                open_primary(body.run_id)
                archive_service.export_to_file(
                    body.run_id,
                    out_path,
                    expected_branch_heads=body.expected_branch_heads,
                    expected_archive_digest=body.expected_archive_digest,
                    mode=body.mode,  # type: ignore[arg-type]
                    selected_branch_ids=body.selected_branch_ids,
                    branch_id=body.branch_id,
                    has_live_unsaved_draft=has_live_draft(body.run_id),
                )
        except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
            shutil.rmtree(temp_dir, ignore_errors=True)
            _raise_archive_http_error(exc)
        except BaseException:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise

        filename = _export_filename(body.mode)
        return StreamingResponse(
            _iter_file_and_cleanup(out_path, temp_dir),
            media_type=ARCHIVE_MEDIA_TYPE,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(out_path.stat().st_size),
            },
        )

    @app.post(ARCHIVE_BASE + "/import/preview")
    async def archive_import_preview(
        request: Request,
        mode: str = "new",
        target_display_name: str | None = None,
    ):
        _validate_mode(mode, IMPORT_MODES, "invalid_import_mode")
        with TemporaryDirectory(prefix=".gen2-http-imp-", dir=root) as temp:
            upload_path = Path(temp) / "upload.sqg2"
            await _stream_upload_to_file(request, upload_path)
            async with app.state.lock:
                try:
                    return archive_service.import_preview(
                        upload_path,
                        mode=mode,  # type: ignore[arg-type]
                        target_display_name=target_display_name,
                    )
                except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                    _raise_archive_http_error(exc)

    @app.post(ARCHIVE_BASE + "/import/confirm", status_code=201)
    async def archive_import_confirm(
        request: Request,
        command_id: str,
        expected_preview_fingerprint: str,
        explicit_confirmation: bool = False,
        mode: str = "new",
        target_display_name: str | None = None,
    ):
        _validate_mode(mode, IMPORT_MODES, "invalid_import_mode")
        with TemporaryDirectory(prefix=".gen2-http-imp-", dir=root) as temp:
            upload_path = Path(temp) / "upload.sqg2"
            await _stream_upload_to_file(request, upload_path)
            async with app.state.lock:
                try:
                    if mode == "replace_existing":
                        await close_active_runtime()
                    return archive_service.import_confirm(
                        upload_path,
                        command_id=command_id,
                        expected_preview_fingerprint=expected_preview_fingerprint,
                        explicit_confirmation=explicit_confirmation,
                        mode=mode,  # type: ignore[arg-type]
                        target_display_name=target_display_name,
                    )
                except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                    _raise_archive_http_error(exc)

    @app.post(ARCHIVE_BASE + "/jobs/export", status_code=202)
    async def start_export_job(body: ArchiveExportRequest):
        _validate_mode(body.mode, EXPORT_MODES, "unsupported_export_mode")
        async with app.state.lock:
            try:
                open_primary(body.run_id)
                live_draft = has_live_draft(body.run_id)
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _raise_archive_http_error(exc)

        def run_job(workdir: Path, progress, cancel_check) -> dict[str, Any]:
            out_path = workdir / "export.sqg2"
            receipt = archive_service.export_to_file(
                body.run_id,
                out_path,
                expected_branch_heads=body.expected_branch_heads,
                expected_archive_digest=body.expected_archive_digest,
                mode=body.mode,  # type: ignore[arg-type]
                selected_branch_ids=body.selected_branch_ids,
                branch_id=body.branch_id,
                has_live_unsaved_draft=live_draft,
                progress=progress,
                cancel_check=cancel_check,
            )
            return {**receipt, "_download_path": str(out_path)}

        return job_manager.start("export", run_job, download_filename=_export_filename(body.mode))

    @app.post(ARCHIVE_BASE + "/jobs/import/preview", status_code=202)
    async def start_import_preview_job(
        request: Request,
        mode: str = "new",
        target_display_name: str | None = None,
    ):
        _validate_mode(mode, IMPORT_MODES, "invalid_import_mode")
        upload_dir = Path(mkdtemp(prefix=".gen2-job-up-", dir=root))
        upload_path = upload_dir / "upload.sqg2"
        try:
            await _stream_upload_to_file(request, upload_path)
        except BaseException:
            shutil.rmtree(upload_dir, ignore_errors=True)
            raise

        def run_job(_workdir: Path, progress, cancel_check) -> dict[str, Any]:
            try:
                return archive_service.import_preview(
                    upload_path,
                    mode=mode,  # type: ignore[arg-type]
                    target_display_name=target_display_name,
                    progress=progress,
                    cancel_check=cancel_check,
                )
            finally:
                shutil.rmtree(upload_dir, ignore_errors=True)

        return job_manager.start("import_preview", run_job)

    @app.post(ARCHIVE_BASE + "/jobs/import/confirm", status_code=202)
    async def start_import_confirm_job(
        request: Request,
        command_id: str,
        expected_preview_fingerprint: str,
        explicit_confirmation: bool = False,
        mode: str = "new",
        target_display_name: str | None = None,
    ):
        _validate_mode(mode, IMPORT_MODES, "invalid_import_mode")
        upload_dir = Path(mkdtemp(prefix=".gen2-job-up-", dir=root))
        upload_path = upload_dir / "upload.sqg2"
        try:
            await _stream_upload_to_file(request, upload_path)
            if mode == "replace_existing":
                async with app.state.lock:
                    await close_active_runtime()
        except BaseException:
            shutil.rmtree(upload_dir, ignore_errors=True)
            raise

        def run_job(_workdir: Path, progress, cancel_check) -> dict[str, Any]:
            try:
                return archive_service.import_confirm(
                    upload_path,
                    command_id=command_id,
                    expected_preview_fingerprint=expected_preview_fingerprint,
                    explicit_confirmation=explicit_confirmation,
                    mode=mode,  # type: ignore[arg-type]
                    target_display_name=target_display_name,
                    progress=progress,
                    cancel_check=cancel_check,
                )
            finally:
                shutil.rmtree(upload_dir, ignore_errors=True)

        return job_manager.start("import_confirm", run_job)

    @app.get(ARCHIVE_BASE + "/jobs/{job_id}")
    async def get_archive_job(job_id: str):
        if not re.fullmatch(ID, job_id):
            raise HTTPException(404)
        try:
            return job_manager.get(job_id)
        except KeyError as exc:
            raise HTTPException(404, {"code": "job_not_found", "message": "Archive job was not found"}) from exc

    @app.post(ARCHIVE_BASE + "/jobs/{job_id}/cancel")
    async def cancel_archive_job(job_id: str):
        if not re.fullmatch(ID, job_id):
            raise HTTPException(404)
        try:
            return job_manager.cancel(job_id)
        except KeyError as exc:
            raise HTTPException(404, {"code": "job_not_found", "message": "Archive job was not found"}) from exc

    @app.get(ARCHIVE_BASE + "/jobs/{job_id}/download")
    async def download_archive_job(job_id: str):
        if not re.fullmatch(ID, job_id):
            raise HTTPException(404)
        try:
            file_path, filename = job_manager.download_info(job_id)
        except KeyError as exc:
            raise HTTPException(404, {"code": "download_unavailable", "message": "Archive download is unavailable"}) from exc
        return StreamingResponse(
            _iter_file_and_cleanup(file_path, None),
            media_type=ARCHIVE_MEDIA_TYPE,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(file_path.stat().st_size),
            },
        )
