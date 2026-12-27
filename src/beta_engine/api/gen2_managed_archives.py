"""Dedicated Managed Gen II Admin HTTP routes for streaming portable career export/import & jobs."""

from __future__ import annotations

import json
import logging
import re
import shutil
from collections.abc import Awaitable, Callable, Iterator
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import mkdtemp
from threading import BoundedSemaphore
from typing import Any, NoReturn
from uuid import uuid4

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.types import Receive, Scope, Send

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
    CareerOperationCoordinator,
    JobContext,
    ManagedPortableArchiveService,
    PortableArchiveError,
    PortableArchiveJobManager,
    peek_archive_run_id,
)
from beta_engine.experiment_gen2.portable.fs_utils import is_disk_full_error
from beta_engine.experiment_gen2.portable.jobs import ArchiveDownload
from beta_engine.experiment_gen2.portable.models import DEFAULT_MAX_ARCHIVE_BYTES, STREAM_CHUNK_BYTES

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
MAX_ARCHIVE_UPLOAD_BYTES = DEFAULT_MAX_ARCHIVE_BYTES
MAX_STAGED_UPLOADS = 6
EXPORT_MODES = frozenset({"full_run", "custom_branches", "compact_snapshot"})
IMPORT_MODES = frozenset({"new", "replace_existing", "independent_copy"})
PORTABLE_ARCHIVE_CAPABILITIES: dict[str, bool] = {
    "full_run": True,
    "custom_branches": True,
    "compact_snapshot": True,
    "independent_copy": True,
    "streaming": True,
    "jobs": True,
    "commit_boundary_cancel": True,
    "startup_recovery": True,
    "bounded_jobs": True,
}

_STATUS_BY_ARCHIVE_CODE = {
    "run_not_found": 404,
    "archive_too_large": 413,
    "too_many_archive_jobs": 429,
    "service_shutting_down": 503,
}


class ArchiveExportPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(strict=True, pattern=rf"^{ID}$")
    mode: str = Field(default="full_run", strict=True)
    selected_branch_ids: list[str] | None = None
    branch_id: str | None = Field(default=None, strict=True, pattern=rf"^{ID}$")


class ArchiveExportRequest(ArchiveExportPreviewRequest):
    expected_branch_heads: dict[str, list[str]]
    expected_archive_digest: str = Field(strict=True, pattern=r"^[a-f0-9]{64}$")


@dataclass(frozen=True)
class _ArchiveDeps:
    app: FastAPI
    root: Path
    service: ManagedPortableArchiveService
    jobs: PortableArchiveJobManager
    coordinator: CareerOperationCoordinator
    open_primary: Callable[[str], Any]
    has_live_draft: Callable[[str], bool]
    close_active_runtime: Callable[[str | None], Awaitable[None]]
    upload_slots: BoundedSemaphore = field(default_factory=lambda: BoundedSemaphore(MAX_STAGED_UPLOADS))


def _export_filename(mode: str) -> str:
    if mode == "custom_branches":
        return CUSTOM_ARCHIVE_FILENAME
    if mode == "compact_snapshot":
        return COMPACT_SNAPSHOT_FILENAME
    return ARCHIVE_FILENAME


_LOGGER = logging.getLogger(__name__)

_SAFE_PUBLIC_ERROR_MESSAGES: dict[str, str] = {
    "career_busy": "Career is temporarily locked by another archive or Admin operation; retry shortly",
    "storage_locked": "Another process is currently accessing portable archive storage; retry shortly",
    "storage_corrupt": "Portable archive transaction storage failed integrity verification",
    "storage_full": "Insufficient disk space to complete the portable archive operation",
    "storage_unavailable": "Portable archive storage is temporarily unavailable",
    "publication_unsupported": "Destination storage does not support safe create-only publication",
    "publication_sync_failed": "A complete file was published, but its directory durability could not be confirmed",
    "run_not_found": "Managed career was not found",
    "archive_too_large": "Archive exceeds the supported size budget",
    "too_many_archive_jobs": "Too many archive jobs are active; wait for one to finish or cancel it first",
    "service_shutting_down": "Archive service is shutting down; retry after restart",
    "cancel_past_commit_point": "Operation has passed the commit boundary and can no longer be cancelled",
    "cancel_already_completed": "Operation has already completed and cannot be cancelled",
    "operation_cancelled": "Archive operation was cancelled before commit",
    "confirmation_required": "Import requires explicit confirmation",
    "stale_export_preview": "Career Saved HEAD changed since export preview; preview again",
    "stale_import_preview": "Import preview is stale; review the current archive and catalogue again",
    "unsaved_changes": "Save or discard unsaved Working Draft changes before exporting",
    "target_has_unsaved_changes": "Save or discard unsaved Working Draft changes on the existing career before replacing it",
    "same_run_id": "A local career with this run_id already exists; choose Independent Copy or explicit Replace Existing",
    "display_name_conflict": "Display name is already used by another local career",
    "command_id_conflict": "Import command_id was already used with different inputs",
    "corrupt_archive": "The selected file is not a valid or intact portable career archive",
    "invalid_manifest": "The portable career archive manifest failed validation",
    "hash_mismatch": "Archive content failed SHA-256 integrity verification",
    "missing_dependency": "Archive is missing required history or data dependencies",
    "unsupported_archive_version": "This portable archive format version is not supported by this build",
    "orphan_content": "Archive contains unreferenced or orphaned data entries",
    "unsafe_archive_path": "Archive contains an unsafe file path and was rejected",
    "compact_snapshot_unsupported_schema": "Compact snapshot is only supported for native Tour careers",
    "compact_snapshot_requires_saved_ancestry": (
        "Compact snapshot is not supported for careers with Q/Main or Entry Portfolio Saved-ancestry proofs; "
        "use Full or Custom archive instead"
    ),
    "invalid_branch_selection": "Selected branch list is invalid for this export",
    "unknown_branch_id": "One or more selected branches do not exist in this career",
    "invalid_export_mode": "Unsupported portable export mode",
    "invalid_import_mode": "Unsupported portable import mode",
    "same_run_not_found": "No existing local career with this run_id was found to replace",
    "display_name_required": "A non-empty display name is required",
    "invalid_display_name": "Display name is invalid",
    "invalid_command_id": "Command identifier is invalid",
    "corrupt_source_blob": "Source career failed blob integrity verification during export",
}


def _raise_archive_http_error(exc: Exception) -> NoReturn:
    if isinstance(exc, PortableArchiveError):
        status = _STATUS_BY_ARCHIVE_CODE.get(exc.code, 409)
        safe_msg = _SAFE_PUBLIC_ERROR_MESSAGES.get(exc.code, "Portable archive operation rejected")
        _LOGGER.warning("Portable archive rejected [%s]: %s", exc.code, exc)
        raise HTTPException(status, {"code": exc.code, "message": safe_msg}) from exc
    if isinstance(exc, ManagedNotFoundError):
        raise HTTPException(404, {"code": "run_not_found", "message": "Managed career was not found"}) from exc
    if isinstance(exc, ManagedConflictError):
        raise HTTPException(409, {"code": "managed_conflict", "message": "Managed career catalogue conflict"}) from exc
    _LOGGER.exception("Unexpected portable archive failure")
    raise HTTPException(409, {"code": "archive_failed", "message": "Portable archive operation could not be completed"}) from exc


async def _stream_upload_to_file(request: Request, target_path: Path) -> int:
    """Asynchronously stream HTTP upload directly to disk without buffering the whole archive in RAM."""
    written = 0
    async with await anyio.Path(target_path).open("wb") as handle:
        async for chunk in request.stream():
            if not chunk:
                continue
            written += len(chunk)
            if written > MAX_ARCHIVE_UPLOAD_BYTES:
                raise HTTPException(
                    413, {"code": "archive_too_large", "message": "Archive exceeds supported upload budget"}
                )
            await handle.write(chunk)
    return written


@dataclass
class _StagedUpload:
    directory: Path
    slots: BoundedSemaphore
    _closed: bool = False

    @property
    def path(self) -> Path:
        return self.directory / "upload.sqg2"

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            shutil.rmtree(self.directory, ignore_errors=True)
            self.slots.release()


async def _stage_archive_upload(deps: _ArchiveDeps, request: Request, *, background: bool = False) -> _StagedUpload:
    if not deps.upload_slots.acquire(blocking=False):
        _raise_archive_http_error(PortableArchiveError("too_many_archive_jobs", "Archive upload storage is busy"))
    upload: _StagedUpload | None = None
    try:
        prefix = ".gen2-job-up-" if background else ".gen2-http-imp-"
        upload = _StagedUpload(Path(mkdtemp(prefix=prefix, dir=deps.root)), deps.upload_slots)
        await _stream_upload_to_file(request, upload.path)
    except BaseException as exc:
        if upload is None:
            deps.upload_slots.release()
        else:
            upload.close()
        if is_disk_full_error(exc):
            _raise_archive_http_error(PortableArchiveError("storage_full", "Archive upload ran out of disk space"))
        raise
    return upload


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
        raise HTTPException(422, {"code": code, "message": "Unsupported portable archive mode"})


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


def _rewrite_json_envelope(
    raw_body: bytes,
    headers: list[tuple[bytes, bytes]],
    *,
    local_run_id: str,
    sporting_run_id: str,
) -> tuple[bytes, list[tuple[bytes, bytes]]]:
    is_json = any(k.lower() == b"content-type" and b"application/json" in v.lower() for k, v in headers)
    if not (is_json and raw_body):
        return raw_body, headers
    try:
        parsed = json.loads(raw_body.decode("utf-8"))
    except ValueError:
        return raw_body, headers
    projected = project_local_run_envelope(parsed, local_run_id=local_run_id, sporting_run_id=sporting_run_id)
    encoded = json.dumps(projected, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    updated = [(k, v) for k, v in headers if k.lower() != b"content-length"]
    updated.append((b"content-length", str(len(encoded)).encode("ascii")))
    return encoded, updated


@dataclass(frozen=True)
class ChildForwardOptions:
    """Identity projection and optional snapshot header settings for forwarded child requests."""

    local_run_id: str
    sporting_run_id: str
    snapshot_header_fn: Callable[[], tuple[bytes, bytes]] | None = None


def _should_attach_snapshot(event: dict[str, Any], options: ChildForwardOptions) -> bool:
    if options.snapshot_header_fn is None or event.get("type") != "http.response.start":
        return False
    return 200 <= int(event.get("status", 0)) < 300


async def forward_child_app(
    child: FastAPI,
    child_scope: dict[str, Any],
    receive: Any,
    send: Any,
    *,
    options: ChildForwardOptions,
) -> None:
    """Forward ASGI request to child app, projecting envelope run_id only for independent copies."""
    if options.local_run_id == options.sporting_run_id:
        async def passthrough_send(event):
            if _should_attach_snapshot(event, options) and options.snapshot_header_fn is not None:
                event["headers"] = [*event.get("headers", ()), options.snapshot_header_fn()]
            await send(event)

        await child(child_scope, receive, passthrough_send)
        return

    captured_start: list[dict[str, Any]] = []
    body_chunks: list[bytes] = []

    async def capture_send(event):
        if event["type"] == "http.response.start":
            captured_start.append(dict(event))
        elif event["type"] == "http.response.body":
            body_chunks.append(event.get("body", b""))

    await child(child_scope, receive, capture_send)
    if not captured_start:
        raise RuntimeError("Child ASGI app did not emit http.response.start")
    start_event = captured_start[-1]
    raw_body, headers = _rewrite_json_envelope(
        b"".join(body_chunks),
        list(start_event.get("headers", ())),
        local_run_id=options.local_run_id,
        sporting_run_id=options.sporting_run_id,
    )
    if _should_attach_snapshot(start_event, options) and options.snapshot_header_fn is not None:
        headers.append(options.snapshot_header_fn())
    await send({**start_event, "headers": headers})
    await send({"type": "http.response.body", "body": raw_body, "more_body": False})


async def _acquire_replace_lease(
    deps: _ArchiveDeps,
    upload_path: Path,
    owner: str,
) -> str:
    """Resolve target run_id from manifest, acquire exclusive lease, and close active runtime safely."""
    target_run_id = await anyio.to_thread.run_sync(peek_archive_run_id, upload_path)
    async with deps.app.state.lock:
        if deps.has_live_draft(target_run_id):
            raise PortableArchiveError(
                "target_has_unsaved_changes",
                "Save or discard unsaved Working Draft changes on the existing local career before replacing it",
            )
        deps.coordinator.acquire_exclusive(target_run_id, owner)
        try:
            await deps.close_active_runtime(target_run_id)
        except BaseException:
            deps.coordinator.release_exclusive(target_run_id, owner)
            raise
    return target_run_id


def _register_sync_archive_routes(deps: _ArchiveDeps) -> None:
    app = deps.app

    @app.post(ARCHIVE_BASE + "/export/preview")
    async def archive_export_preview(body: ArchiveExportPreviewRequest):
        _validate_mode(body.mode, EXPORT_MODES, "unsupported_export_mode")
        owner = f"exp-prev-{uuid4().hex[:12]}"
        async with app.state.lock:
            try:
                deps.coordinator.acquire_shared(body.run_id, owner)
                try:
                    deps.open_primary(body.run_id)
                    return deps.service.export_preview(
                        body.run_id,
                        mode=body.mode,  # type: ignore[arg-type]
                        selected_branch_ids=body.selected_branch_ids,
                        branch_id=body.branch_id,
                        has_live_unsaved_draft=deps.has_live_draft(body.run_id),
                    )
                finally:
                    deps.coordinator.release_shared(body.run_id, owner)
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _raise_archive_http_error(exc)

    @app.post(ARCHIVE_BASE + "/export")
    async def archive_export(body: ArchiveExportRequest):
        _validate_mode(body.mode, EXPORT_MODES, "unsupported_export_mode")
        temp_dir = Path(mkdtemp(prefix=".gen2-http-exp-", dir=deps.root))
        out_path = temp_dir / "export.sqg2"
        owner = f"exp-sync-{uuid4().hex[:12]}"
        try:
            async with app.state.lock:
                deps.coordinator.acquire_shared(body.run_id, owner)
                try:
                    deps.open_primary(body.run_id)
                    deps.service.export_to_file(
                        body.run_id,
                        out_path,
                        expected_branch_heads=body.expected_branch_heads,
                        expected_archive_digest=body.expected_archive_digest,
                        mode=body.mode,  # type: ignore[arg-type]
                        selected_branch_ids=body.selected_branch_ids,
                        branch_id=body.branch_id,
                        has_live_unsaved_draft=deps.has_live_draft(body.run_id),
                    )
                finally:
                    deps.coordinator.release_shared(body.run_id, owner)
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
        with closing(await _stage_archive_upload(deps, request)) as upload:
            async with app.state.lock:
                try:
                    return deps.service.import_preview(
                        upload.path,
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
        owner = f"imp-sync-{uuid4().hex[:12]}"
        locked_run_id: str | None = None
        with closing(await _stage_archive_upload(deps, request)) as upload:
            try:
                if mode == "replace_existing":
                    locked_run_id = await _acquire_replace_lease(deps, upload.path, owner)
                async with app.state.lock:
                    return deps.service.import_confirm(
                        upload.path,
                        command_id=command_id,
                        expected_preview_fingerprint=expected_preview_fingerprint,
                        explicit_confirmation=explicit_confirmation,
                        mode=mode,  # type: ignore[arg-type]
                        target_display_name=target_display_name,
                        caller_holds_exclusive_lease=(locked_run_id is not None),
                    )
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _raise_archive_http_error(exc)
            finally:
                if locked_run_id is not None:
                    deps.coordinator.release_exclusive(locked_run_id, owner)


def _register_export_job(deps: _ArchiveDeps) -> None:
    app = deps.app

    @app.post(ARCHIVE_BASE + "/jobs/export", status_code=202)
    async def start_export_job(body: ArchiveExportRequest):
        _validate_mode(body.mode, EXPORT_MODES, "unsupported_export_mode")
        owner = f"exp-job-{uuid4().hex[:12]}"
        async with app.state.lock:
            try:
                deps.open_primary(body.run_id)
                live_draft = deps.has_live_draft(body.run_id)
                deps.coordinator.acquire_shared(body.run_id, owner)
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _raise_archive_http_error(exc)

        def run_job(ctx: JobContext) -> dict[str, Any]:
            out_path = ctx.workdir / "export.sqg2"
            receipt = deps.service.export_to_file(
                body.run_id,
                out_path,
                expected_branch_heads=body.expected_branch_heads,
                expected_archive_digest=body.expected_archive_digest,
                mode=body.mode,  # type: ignore[arg-type]
                selected_branch_ids=body.selected_branch_ids,
                branch_id=body.branch_id,
                has_live_unsaved_draft=live_draft,
                progress=ctx.progress,
                cancel_check=ctx.is_cancelled,
            )
            return {**receipt, "_download_path": str(out_path)}

        def release_lease() -> None:
            deps.coordinator.release_shared(body.run_id, owner)

        try:
            return deps.jobs.start(
                "export",
                run_job,
                download_filename=_export_filename(body.mode),
                on_finalize=release_lease,
            )
        except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
            release_lease()
            _raise_archive_http_error(exc)


def _register_import_jobs(deps: _ArchiveDeps) -> None:
    app = deps.app

    @app.post(ARCHIVE_BASE + "/jobs/import/preview", status_code=202)
    async def start_import_preview_job(
        request: Request,
        mode: str = "new",
        target_display_name: str | None = None,
    ):
        _validate_mode(mode, IMPORT_MODES, "invalid_import_mode")
        upload = await _stage_archive_upload(deps, request, background=True)

        def run_job(ctx: JobContext) -> dict[str, Any]:
            return deps.service.import_preview(
                upload.path,
                mode=mode,  # type: ignore[arg-type]
                target_display_name=target_display_name,
                progress=ctx.progress,
                cancel_check=ctx.is_cancelled,
            )

        try:
            return deps.jobs.start("import_preview", run_job, on_finalize=upload.close)
        except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
            upload.close()
            _raise_archive_http_error(exc)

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
        upload = await _stage_archive_upload(deps, request, background=True)
        owner = f"imp-job-{uuid4().hex[:12]}"
        locked_run_id: str | None = None
        try:
            if mode == "replace_existing":
                locked_run_id = await _acquire_replace_lease(deps, upload.path, owner)
        except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
            upload.close()
            _raise_archive_http_error(exc)
        except BaseException:
            if locked_run_id is not None:
                deps.coordinator.release_exclusive(locked_run_id, owner)
            upload.close()
            raise

        def run_job(ctx: JobContext) -> dict[str, Any]:
            return deps.service.import_confirm(
                upload.path,
                command_id=command_id,
                expected_preview_fingerprint=expected_preview_fingerprint,
                explicit_confirmation=explicit_confirmation,
                mode=mode,  # type: ignore[arg-type]
                target_display_name=target_display_name,
                enter_commit=ctx.enter_commit,
                progress=ctx.progress,
                cancel_check=ctx.is_cancelled,
                caller_holds_exclusive_lease=(locked_run_id is not None),
            )

        def cleanup_all() -> None:
            if locked_run_id is not None:
                deps.coordinator.release_exclusive(locked_run_id, owner)
            upload.close()

        try:
            return deps.jobs.start("import_confirm", run_job, on_finalize=cleanup_all)
        except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
            cleanup_all()
            _raise_archive_http_error(exc)


def _register_job_controls(deps: _ArchiveDeps) -> None:
    app = deps.app

    @app.get(ARCHIVE_BASE + "/jobs/{job_id}")
    async def get_archive_job(job_id: str):
        if not re.fullmatch(ID, job_id):
            raise HTTPException(404)
        try:
            return deps.jobs.get(job_id)
        except KeyError as exc:
            raise HTTPException(404, {"code": "job_not_found", "message": "Archive job was not found"}) from exc

    @app.post(ARCHIVE_BASE + "/jobs/{job_id}/cancel")
    async def cancel_archive_job(job_id: str):
        if not re.fullmatch(ID, job_id):
            raise HTTPException(404)
        try:
            return deps.jobs.cancel(job_id)
        except KeyError as exc:
            raise HTTPException(404, {"code": "job_not_found", "message": "Archive job was not found"}) from exc
        except PortableArchiveError as exc:
            _raise_archive_http_error(exc)

    @app.get(ARCHIVE_BASE + "/jobs/{job_id}/download")
    async def download_archive_job(job_id: str):
        if not re.fullmatch(ID, job_id):
            raise HTTPException(404)
        try:
            stream, filename, size = deps.jobs.open_download_stream(job_id)
        except KeyError as exc:
            raise HTTPException(404, {"code": "download_unavailable", "message": "Archive download is unavailable"}) from exc
        return _ArchiveDownloadResponse(
            stream,
            media_type=ARCHIVE_MEDIA_TYPE,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(size),
            },
        )


class _ArchiveDownloadResponse(StreamingResponse):
    def __init__(self, stream: ArchiveDownload, **kwargs: Any) -> None:
        super().__init__(stream, **kwargs)
        self._stream = stream

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(self._stream.close)


def _has_live_draft_for_app(app: FastAPI, run_id: str) -> bool:
    active = app.state.active
    if active is None or active[0][0] != run_id:
        return False
    child = active[1]
    if hasattr(child.state, "gen2"):
        return bool(child.state.gen2.pending)
    if hasattr(child.state, "manual"):
        return bool(getattr(child.state.manual, "pending", False))
    return False


async def _close_active_runtime_for_app(app: FastAPI, run_id: str | None = None) -> None:
    if app.state.active is not None and (run_id is None or app.state.active[0][0] == run_id):
        app.state.active = None
        await app.state.lifespan.aclose()


def attach_portable_archives(
    app: FastAPI,
    *,
    root: Path,
    archive_service: ManagedPortableArchiveService,
    job_manager: PortableArchiveJobManager,
    coordinator: CareerOperationCoordinator,
    open_primary: Callable[[str], Any],
) -> None:
    """Attach streaming portable archive routes and runtime draft/close hooks to Managed Admin."""
    register_portable_archive_routes(
        app,
        root=root,
        archive_service=archive_service,
        job_manager=job_manager,
        coordinator=coordinator,
        open_primary=open_primary,
        has_live_draft=lambda rid: _has_live_draft_for_app(app, rid),
        close_active_runtime=lambda rid=None: _close_active_runtime_for_app(app, rid),
    )


def register_portable_archive_routes(
    app: FastAPI,
    *,
    root: Path,
    archive_service: ManagedPortableArchiveService,
    job_manager: PortableArchiveJobManager,
    coordinator: CareerOperationCoordinator,
    open_primary: Callable[[str], Any],
    has_live_draft: Callable[[str], bool],
    close_active_runtime: Callable[[str | None], Awaitable[None]],
) -> None:
    """Mount streaming synchronous and job-tracked portable archive endpoints onto Managed Admin."""
    deps = _ArchiveDeps(
        app=app,
        root=root,
        service=archive_service,
        jobs=job_manager,
        coordinator=coordinator,
        open_primary=open_primary,
        has_live_draft=has_live_draft,
        close_active_runtime=close_active_runtime,
    )
    _register_sync_archive_routes(deps)
    _register_export_job(deps)
    _register_import_jobs(deps)
    _register_job_controls(deps)
