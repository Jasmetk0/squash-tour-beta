"""Explicit, single-operator loopback Admin for backend-owned Gen II Runs."""

import logging
import re
import sqlite3
from asyncio import Lock
from contextlib import AsyncExitStack, asynccontextmanager
from contextvars import ContextVar
from dataclasses import replace
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from beta_engine.api import gen2_managed_fork as managed_fork
from beta_engine.api.gen2_admin import create_gen2_admin_app
from beta_engine.api.gen2_managed_entry_history import (
    parse_entry_history_options,
    viewer_entry_history,
)
from beta_engine.api.gen2_managed_history import (
    read_match_options,
    read_options,
    saved_match_details,
    saved_ranking,
    saved_sport_history,
)
from beta_engine.api.gen2_managed_viewer import (
    RankingHistoryScans,
    ViewerContinuationExpired,
    ViewerUnavailable,
    parse_entry_options,
    parse_player_options,
    parse_ranking_history_options,
    parse_ranking_options,
    viewer_entries,
    viewer_players,
    viewer_ranking,
    viewer_ranking_history,
)
from beta_engine.api.gen2_managed_viewer_results import (
    parse_edition_score_options,
    viewer_edition_scores,
)
from beta_engine.api.gen2_manual_admin import manual_branch_verified, manual_directory
from beta_engine.application.calendar_tour_service import CalendarTourCommit
from beta_engine.domain.run_containers import RUN_DISPLAY_NAME_MAX_LENGTH
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import closed_seasons, saved_reader
from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.managed_registry import (
    ManagedConflictError,
    ManagedIdentity,
    ManagedNotFoundError,
    ManagedRegistry,
    ManagedRegistryError,
)
from beta_engine.experiment_gen2.native_module import native_status
from beta_engine.experiment_gen2.portable_archive import (
    ARCHIVE_FILENAME,
    ARCHIVE_MEDIA_TYPE,
    COMPACT_SNAPSHOT_FILENAME,
    CUSTOM_ARCHIVE_FILENAME,
    ManagedPortableArchiveService,
    PortableArchiveError,
)
from beta_engine.experiment_gen2.reviewed_fax_managed import PROFILE as _REVIEWED_FAX

ID = r"[A-Za-z0-9_-]{1,128}"
BRANCH_PREFIX = "/admin/gen2/runs/{run_id}/branches/{branch_id}"
BASE = "/admin/gen2"
ARCHIVE_BASE = BASE + "/archives"
SNAPSHOT = "X-Gen2-Managed-Snapshot"
CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
READ_TOUR = re.compile(rf"/calendar-tour(?:/opening-status|/closed-history|/edition-drafts|/post-draw-withdrawal-review|/entry-lists(?:/{ID})?|/saved-revisions(?:/{ID}(?:/restore-preflight|/ranking|/sport-history|/match-details)?)?)?")
WRITE_TOUR = re.compile(
    rf"/calendar-tour/(?:preview|execute|save|(?:fork|edition-drafts)/(?:preview|execute)|saved-revisions/{ID}/restore)"
)
CLOSED_HISTORY = "/calendar-tour/closed-history"  # served only with older seasons on demand
MANUAL = "/standalone-match"
READ_MANUAL = re.compile(rf"{MANUAL}(?:/matches/{ID}|/saved-revisions(?:/{ID}(?:/restore-preflight)?)?)?")
WRITE_MANUAL = re.compile(rf"{MANUAL}/(?:preview|execute|save|fork/(?:preview|execute)|saved-revisions/{ID}/restore)")
MANAGED_FORK_ROUTES = frozenset({"/calendar-tour/fork/preview", "/calendar-tour/fork/execute"})
_REVIEWED_FAX_ROUTES = re.compile(
    rf"/calendar-tour(?:/(?:opening-status|preview|execute|save|saved-revisions"
    rf"(?:/{ID}(?:/(?:restore-preflight|restore))?)?))?"
)
_ARCHIVE_UPLOAD_ROUTES = frozenset({ARCHIVE_BASE + "/import/preview", ARCHIVE_BASE + "/import/confirm"})
_ARCHIVE_UPLOAD_TYPES = frozenset({ARCHIVE_MEDIA_TYPE, "application/octet-stream"})
_MAX_ARCHIVE_UPLOAD_BYTES = 512 * 1024 * 1024
_EXPORT_MODES = frozenset({"full_run", "custom_branches", "compact_snapshot"})


_REVIEWED_FAX_DRAFT_PENDING = "Save the current reviewed FAX draft before switching careers"


class _ReviewedFaxDraftPending(Exception):
    """Keep the live writer available until the operator explicitly Saves."""


class CreatePreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(strict=True, min_length=1, max_length=RUN_DISPLAY_NAME_MAX_LENGTH)
    profile_id: str = Field(strict=True, max_length=64)


class CreateConfirmation(CreatePreview):
    preview_fingerprint: str = Field(strict=True, pattern=r"^[a-f0-9]{64}$")
    command_id: str = Field(strict=True, pattern=rf"^{ID}$")


class ArchiveExportPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(strict=True, pattern=rf"^{ID}$")
    mode: str = Field(default="full_run", strict=True)
    selected_branch_ids: list[str] | None = None
    branch_id: str | None = Field(default=None, strict=True, pattern=rf"^{ID}$")


class ArchiveExportRequest(ArchiveExportPreviewRequest):
    expected_branch_heads: dict[str, list[str]]
    expected_archive_digest: str = Field(strict=True, pattern=r"^[a-f0-9]{64}$")


def allowed(request: Request, host: str, origin: str):
    headers = request.headers
    if headers.getlist("host") != [host]:
        return False
    if headers.getlist("sec-fetch-site") not in ([], ["none"], ["same-origin"]):
        return False
    if headers.getlist("origin") not in ([], [origin]):
        return False
    if request.method in ("GET", "HEAD"):
        return True
    content_types = headers.getlist("content-type")
    valid_type = (
        len(content_types) == 1 and content_types[0] in _ARCHIVE_UPLOAD_TYPES
        if request.url.path in _ARCHIVE_UPLOAD_ROUTES
        else content_types == ["application/json"]
    )
    return (
        request.method == "POST"
        and headers.getlist("origin") == [origin]
        and valid_type
        and headers.getlist("x-squash-gen2-intent") == ["managed-v1"]
    )


def public_run(run):
    return {"run_id": run.run_id, "branch_id": run.branch_id, "display_name": run.display_name,
            "profile_id": run.package_key or profiles.MANUAL}


def create_managed_admin_app(root: Path, *, port: int, dist: Path | None = None, reviewed_fax=None):
    if not 1024 <= port <= 65535:
        raise ValueError("Choose an explicit non-privileged loopback port")
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"
    ranking_scans = RankingHistoryScans()
    logging.getLogger(__name__).info("Gen II: %s", native_status())
    if reviewed_fax is not None:
        from beta_engine.experiment_gen2.reviewed_fax_managed import ManagedReviewedFax

        if not isinstance(reviewed_fax, ManagedReviewedFax):
            raise ValueError("Managed FAX must be pinned in the operator launch configuration")
    if dist is not None:
        index, assets = dist / "index.html", dist / "assets"
        if any(p.is_symlink() for p in (dist, index, assets)) or not index.is_file() or not assets.is_dir():
            raise ValueError("Build the trusted local Admin bundle before starting")

    # Preview must not create even a temporary destination or reserve a name.
    # This sentinel is in an application-only subdirectory and never written.
    preview_destination = root.absolute() / ".preview-only" / "opening.sqlite"

    reviewed = ContextVar("managed_creation_review", default=None)

    def initialize(path, name, key):
        if key == _REVIEWED_FAX and reviewed_fax is not None:
            return reviewed_fax.initialize(path, name, key)
        fingerprint = reviewed.get()
        if fingerprint is None:
            raise ValueError("Managed creation requires the exact confirmed opening")
        saved = profiles.opening(path, name, key, confirmation=fingerprint)
        return ManagedIdentity(saved["run_id"], saved["branch_id"], saved["preview_fingerprint"])

    def inspect(path, name, key):
        if key == _REVIEWED_FAX and reviewed_fax is not None:
            return reviewed_fax.inspect(path, name, key)
        return profiles.inspect_identity(path, name, key)

    registry = ManagedRegistry(root, initialize=initialize, inspect=inspect)

    def exposed(run):
        return run.package_key != _REVIEWED_FAX or (
            reviewed_fax is not None and (run.run_id, run.branch_id, run.display_name) == (
                reviewed_fax.review.run_id, reviewed_fax.review.branch_id, reviewed_fax.display_name,
            )
        )

    def exposed_runs():
        return tuple(run for run in registry.list_runs() if exposed(run))

    @asynccontextmanager
    async def lifespan(app):
        registry.recover()
        if reviewed_fax is not None and reviewed_fax.source is not None:
            registry.create(
                command_id=reviewed_fax.command_id,
                name=reviewed_fax.display_name,
                package_key=_REVIEWED_FAX,
                review_fingerprint=reviewed_fax.fingerprint,
            )
        # One runtime connection, owned on the main event loop; swapping
        # careers closes the old runtime without silently saving its journal.
        app.state.lock = Lock()
        app.state.active = None
        app.state.lifespan = AsyncExitStack()
        async with app.state.lifespan:
            if reviewed_fax is not None and any(
                run.package_key == _REVIEWED_FAX for run in exposed_runs()
            ):
                opened = registry.open(reviewed_fax.review.run_id, reviewed_fax.review.branch_id, exposed=exposed)
                # Full pilot replay may exceed the normal request deadline.
                # Complete it before health goes ready, without changing that deadline.
                await _activate(opened, opened.run.run_id, opened.run.branch_id, tour=True)
            yield

    app = FastAPI(title="Squash Engine · Managed Gen II Admin", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def isolate(request, next_handler):
        if not allowed(request, host, origin):
            return Response(status_code=403)
        response = await next_handler(request)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer", "Content-Security-Policy": CSP,
        })
        return response

    @app.get("/health")
    async def health():
        return {"status": "ok", "engine": "gen2-managed"}

    @app.get(BASE + "/capabilities")
    async def capabilities():
        return {"enabled": True, "profiles": profiles.listed_profiles(), "manual_history": True,
                "calendar_authoring": True, "tour_opening_status": True,
                "portable_archives": {
                    "full_run": True,
                    "custom_branches": True,
                    "compact_snapshot": True,
                }}

    archive_service = ManagedPortableArchiveService(registry, root)

    def _archive_error(exc: Exception):
        if isinstance(exc, PortableArchiveError):
            status = 404 if exc.code == "run_not_found" else (413 if exc.code == "archive_too_large" else 409)
            raise HTTPException(status, {"code": exc.code, "message": str(exc)}) from exc
        if isinstance(exc, ManagedNotFoundError):
            raise HTTPException(404, {"code": "run_not_found", "message": str(exc)}) from exc
        if isinstance(exc, ManagedConflictError):
            raise HTTPException(409, {"code": "managed_conflict", "message": str(exc)}) from exc
        raise HTTPException(409, {"code": "archive_failed", "message": str(exc)}) from exc

    def _has_live_draft(run_id: str) -> bool:
        active = app.state.active
        if active is None or active[0][0] != run_id:
            return False
        child = active[1]
        if hasattr(child.state, "gen2"):
            return bool(child.state.gen2.pending)
        if hasattr(child.state, "manual"):
            return bool(getattr(child.state.manual, "pending", False))
        return False

    async def _read_archive_body(request: Request) -> bytes:
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > _MAX_ARCHIVE_UPLOAD_BYTES:
                raise HTTPException(
                    413,
                    {"code": "archive_too_large", "message": "Archive exceeds supported upload budget"},
                )
            data.extend(chunk)
        return bytes(data)

    @app.post(ARCHIVE_BASE + "/export/preview")
    async def archive_export_preview(body: ArchiveExportPreviewRequest):
        if body.mode not in _EXPORT_MODES:
            raise HTTPException(422, {"code": "unsupported_export_mode", "message": f"Unsupported mode: {body.mode}"})
        async with app.state.lock:
            try:
                _open_primary(body.run_id)
                return archive_service.export_preview(
                    body.run_id,
                    mode=body.mode,  # type: ignore[arg-type]
                    selected_branch_ids=body.selected_branch_ids,
                    branch_id=body.branch_id,
                    has_live_unsaved_draft=_has_live_draft(body.run_id),
                )
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _archive_error(exc)

    @app.post(ARCHIVE_BASE + "/export")
    async def archive_export(body: ArchiveExportRequest):
        if body.mode not in _EXPORT_MODES:
            raise HTTPException(422, {"code": "unsupported_export_mode", "message": f"Unsupported mode: {body.mode}"})
        async with app.state.lock:
            try:
                _open_primary(body.run_id)
                _, raw = archive_service.export_bytes(
                    body.run_id,
                    expected_branch_heads=body.expected_branch_heads,
                    expected_archive_digest=body.expected_archive_digest,
                    mode=body.mode,  # type: ignore[arg-type]
                    selected_branch_ids=body.selected_branch_ids,
                    branch_id=body.branch_id,
                    has_live_unsaved_draft=_has_live_draft(body.run_id),
                )
                filename = (
                    CUSTOM_ARCHIVE_FILENAME
                    if body.mode == "custom_branches"
                    else (COMPACT_SNAPSHOT_FILENAME if body.mode == "compact_snapshot" else ARCHIVE_FILENAME)
                )
                return Response(
                    raw,
                    media_type=ARCHIVE_MEDIA_TYPE,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'},
                )
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _archive_error(exc)

    @app.post(ARCHIVE_BASE + "/import/preview")
    async def archive_import_preview(
        request: Request,
        mode: str = "new",
        target_display_name: str | None = None,
    ):
        if mode not in ("new", "replace_existing", "independent_copy"):
            raise HTTPException(422, {"code": "invalid_import_mode", "message": f"Invalid import mode: {mode}"})
        raw = await _read_archive_body(request)
        async with app.state.lock:
            try:
                return archive_service.import_preview(raw, mode=mode, target_display_name=target_display_name)
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _archive_error(exc)

    @app.post(ARCHIVE_BASE + "/import/confirm", status_code=201)
    async def archive_import_confirm(
        request: Request,
        command_id: str,
        expected_preview_fingerprint: str,
        explicit_confirmation: bool = False,
        mode: str = "new",
        target_display_name: str | None = None,
    ):
        if mode not in ("new", "replace_existing", "independent_copy"):
            raise HTTPException(422, {"code": "invalid_import_mode", "message": f"Invalid import mode: {mode}"})
        raw = await _read_archive_body(request)
        async with app.state.lock:
            try:
                # Close any active runtime handle before replacing an existing Run on disk.
                if mode == "replace_existing" and app.state.active is not None:
                    app.state.active = None
                    await app.state.lifespan.aclose()
                return archive_service.import_confirm(
                    raw,
                    command_id=command_id,
                    expected_preview_fingerprint=expected_preview_fingerprint,
                    explicit_confirmation=explicit_confirmation,
                    mode=mode,
                    target_display_name=target_display_name,
                )
            except (PortableArchiveError, ManagedRegistryError, ValueError, OSError) as exc:
                _archive_error(exc)

    @app.get(BASE + "/profiles/{profile_id}")
    async def exact_profile(profile_id: str):
        if len(profile_id) > 64:
            raise HTTPException(404, "Native configuration is unavailable")
        try:
            return profiles.resolve_profile(profile_id).capability()
        except ValueError as exc:
            raise HTTPException(404, "Native configuration is unavailable") from exc


    @app.get(BASE + "/runs")
    async def runs():
        try:
            return {"runs": [public_run(run) for run in exposed_runs()]}
        except ManagedRegistryError as exc:
            raise HTTPException(503, "Managed career catalogue is unavailable") from exc

    @app.get(BASE + "/runs/pending")
    async def pending():
        try:
            reservations = registry.list_pending()
        except ManagedRegistryError as exc:
            raise HTTPException(503, "Managed career catalogue is unavailable") from exc
        return {"pending": [
            {"command_id": item.command_id, "display_name": item.display_name,
             "profile_id": item.package_key or profiles.MANUAL, "preview_fingerprint": item.review_fingerprint}
            for item in reservations if item.package_key != _REVIEWED_FAX
        ]}

    def review(body):
        key = None if body.profile_id == profiles.MANUAL else body.profile_id
        try:
            if key == _REVIEWED_FAX:
                raise ValueError("Reviewed FAX is not a public creation profile")
            if profiles.is_plan_key(key):
                try:
                    profiles.resolve_profile(key)
                except ValueError as exc:
                    raise HTTPException(422, str(exc)) from exc
            current = profiles.opening(preview_destination, body.display_name, key)
        except (ValueError, KeyError, OSError) as exc:
            raise HTTPException(422, "Review the career name and selected configuration") from exc
        return key, {"display_name": current["display_name"], "profile_id": body.profile_id,
                     "preview_fingerprint": current["preview_fingerprint"]}

    @app.post(BASE + "/runs/preview")
    async def preview(body: CreatePreview):
        return review(body)[1]

    @app.post(BASE + "/runs/confirm", status_code=201)
    async def confirm(body: CreateConfirmation):
        key, current = review(body)
        if body.preview_fingerprint != current["preview_fingerprint"]:
            raise HTTPException(409, "Creation review is no longer current")
        review_token = reviewed.set(current["preview_fingerprint"])
        try:
            return public_run(registry.create(command_id=body.command_id, name=current["display_name"],
                                                  package_key=key, review_fingerprint=body.preview_fingerprint))
        except ManagedConflictError as exc:
            raise HTTPException(409, "Career name or creation command conflicts with an existing reservation") from exc
        except (ManagedRegistryError, OSError, ValueError) as exc:
            # The page gets no internal detail; the operator's own log keeps the cause.
            logging.getLogger(__name__).exception("Managed career creation did not complete")
            raise HTTPException(409, "Creation is incomplete; retry the same reviewed command") from exc
        finally:
            reviewed.reset(review_token)

    @app.post(BASE + "/runs/reservations/{command_id}/cancel")
    async def cancel(command_id: str):
        if re.fullmatch(ID, command_id) is None:
            raise HTTPException(404)
        try:
            if command_id.startswith("reviewed-fax-") and any(
                p.command_id == command_id and p.package_key == _REVIEWED_FAX for p in registry.list_pending()
            ):
                raise HTTPException(404)
            registry.cancel(command_id)
        except ManagedNotFoundError as exc:
            raise HTTPException(404, "Creation reservation not found") from exc
        except ManagedRegistryError as exc:
            raise HTTPException(409, "Creation reservation cannot be cancelled") from exc
        return {"status": "cancelled"}

    def _open_primary(run_id):
        primary = next((run for run in exposed_runs() if run.run_id == run_id), None)
        if primary is None:
            raise ManagedNotFoundError("Managed career not found")
        return registry.open(run_id, primary.branch_id, exposed=exposed)

    @app.get("/viewer/gen2/runs/{run_id}/players")
    @app.get("/viewer/gen2/runs/{run_id}/entries")
    @app.get("/viewer/gen2/runs/{run_id}/ranking")
    @app.get("/viewer/gen2/runs/{run_id}/ranking-history")
    @app.get("/viewer/gen2/runs/{run_id}/entry-history")
    @app.get("/viewer/gen2/runs/{run_id}/edition-scores")
    async def read_viewer_publication(run_id: str, request: Request):
        if not re.fullmatch(ID, run_id):
            raise HTTPException(404)
        parser, presenter = {
            "players": (parse_player_options, viewer_players),
            "entries": (parse_entry_options, viewer_entries),
            "ranking": (parse_ranking_options, viewer_ranking),
            "ranking-history": (parse_ranking_history_options, viewer_ranking_history),
            "entry-history": (parse_entry_history_options, viewer_entry_history),
            "edition-scores": (parse_edition_score_options, viewer_edition_scores),
        }[request.url.path.rsplit("/", 1)[-1]]
        continuations = request.headers.getlist("X-Gen2-Viewer-Scan")
        try:
            if len(continuations) > 1 or (continuations and presenter is not viewer_ranking_history):
                raise ValueError("Invalid Viewer history continuation")
            if presenter is viewer_ranking_history:
                options = parse_ranking_history_options(
                    request.query_params, continuation=continuations[0] if continuations else None,
                )
                options["scans"] = ranking_scans
            else:
                options = parser(request.query_params)
        except ValueError as exc:
            raise HTTPException(422, "Invalid Viewer publication page") from exc
        async with app.state.lock:
            try:
                opened = _open_primary(run_id)
                pkg_key = opened.run.package_key
                if not profiles.is_tour_package_key(pkg_key) or pkg_key == _REVIEWED_FAX:
                    raise ViewerUnavailable("Viewer publications are not enabled for this reviewed profile")
                if not profiles.is_imported_key(pkg_key) and not profiles.resolve_profile(pkg_key).entry_portfolio:
                    raise ViewerUnavailable("Viewer publications are not enabled for this reviewed profile")
                active = app.state.active
                if active is not None and active[0] == (run_id, opened.run.branch_id, opened.file_identity):
                    career = getattr(active[1].state, "gen2", None)
                    if career is not None and saved_reader.vouch(career, active[2]):
                        opened = replace(opened, career=career)
                return presenter(opened, **options)
            except ViewerContinuationExpired as exc:
                raise HTTPException(410, "Viewer ranking history continuation expired. Start again from the Saved revision.") from exc
            except (ManagedNotFoundError, ViewerUnavailable) as exc:
                raise HTTPException(404, "Saved Viewer publication is unavailable") from exc
            except (OSError, sqlite3.DatabaseError, KeyError, ValueError, ManagedRegistryError) as exc:
                raise HTTPException(409, "Verified Viewer publication is unavailable") from exc

    @app.get(BASE + "/runs/{run_id}/branches")
    async def branches(run_id: str):
        if not re.fullmatch(ID, run_id):
            raise HTTPException(404)
        async with app.state.lock:
            try:
                opened = _open_primary(run_id)
                if opened.run.package_key == _REVIEWED_FAX:
                    return reviewed_fax.directory(opened)
                return (
                    managed_fork.directory(opened)
                    if profiles.is_tour_package_key(opened.run.package_key)
                    else manual_directory(opened)
                )
            except ManagedNotFoundError as exc:
                raise HTTPException(404) from exc
            except (OSError, ValueError, ManagedRegistryError) as exc:
                raise HTTPException(409, "Verified Branch directory unavailable") from exc

    def _open_branch(run_id, branch_id, tour):
        try:
            return registry.open(run_id, branch_id, exposed=exposed)
        except ManagedNotFoundError:
            opened = _open_primary(run_id)
            if opened.run.package_key == _REVIEWED_FAX or profiles.is_tour_package_key(opened.run.package_key) != bool(tour):
                raise ManagedNotFoundError("Managed Branch is unavailable")
            verified = managed_fork.branch_verified if tour else manual_branch_verified
            if not verified(opened, branch_id):
                raise ManagedNotFoundError("Managed Branch not found")
            return opened

    def tour_position(child):
        from beta_engine.api.gen2_admin import _inspection_version
        runtime = child.state.gen2
        _inspection_version(runtime)
        return canonical_hash([runtime.run_id, runtime.pointer_id, runtime.head_id, runtime.head_root,
                               runtime.draft_version, runtime.draft_link, runtime.tour_fingerprint])

    async def _activate(opened, run_id, branch_id, *, tour):
        key = (run_id, branch_id, opened.file_identity)
        active = app.state.active
        if active is not None and active[0] != key and reviewed_fax is not None:
            current_key, current_child, _ = active
            if (current_key[:2] == (reviewed_fax.review.run_id, reviewed_fax.review.branch_id)
                    and current_child.state.gen2.pending):
                raise _ReviewedFaxDraftPending
        if active is None or active[0] != key:
            app.state.active = None
            await app.state.lifespan.aclose()
            if opened.run.package_key == _REVIEWED_FAX:
                child = create_gen2_admin_app(
                    opened.path, run_id, branch_id, fax_w3_review=reviewed_fax.review,
                )
            else:
                child = create_gen2_admin_app(opened.path, run_id, branch_id)
            await app.state.lifespan.enter_async_context(child.router.lifespan_context(child))
            runtime = child.state.gen2 if tour else child.state.manual
            if runtime.store.file_identity != opened.file_identity:
                await app.state.lifespan.aclose()
                raise G2ConflictError("Managed file changed during open")
            opened_version = (
                runtime.store.db.execute("PRAGMA data_version").fetchone()[0] if tour else None
            )
            app.state.active = (key, child, opened_version)
        return app.state.active[1]

    async def career(scope, receive, send):
        # Starlette's mount has selected only the managed branch namespace.
        run_id = scope["path_params"]["run_id"]
        branch_id = scope["path_params"]["branch_id"]
        prefix = f"{BASE}/runs/{run_id}/branches/{branch_id}"
        suffix = scope["path"][len(prefix):]
        method = scope["method"]
        if method not in ("GET", "POST") or not (re.fullmatch(ID, run_id) and re.fullmatch(ID, branch_id)):
            return await Response(status_code=404)(scope, receive, send)
        tour = (READ_TOUR if method == "GET" else WRITE_TOUR).fullmatch(suffix)
        manual = (READ_MANUAL if method == "GET" else WRITE_MANUAL).fullmatch(suffix)
        if not (tour or manual) or (suffix == CLOSED_HISTORY and not closed_seasons.enabled()):
            return await Response(status_code=404)(scope, receive, send)

        async with app.state.lock:
            try:
                opened = _open_branch(run_id, branch_id, tour)
                if profiles.is_tour_package_key(opened.run.package_key) != bool(tour):
                    return await Response(status_code=404)(scope, receive, send)
                is_reviewed_fax = opened.run.package_key == _REVIEWED_FAX
                if is_reviewed_fax and (reviewed_fax is None or not _REVIEWED_FAX_ROUTES.fullmatch(suffix)):
                    return await Response(status_code=404)(scope, receive, send)
                child = await _activate(opened, run_id, branch_id, tour=bool(tour))
                if manual:
                    child.state.manual._check()
                if tour:
                    from beta_engine.experiment_gen2.native_draft_recovery_status import (
                        REQUIRES_REVIEW,
                        native_draft_recovery_rejected,
                    )

                    if native_draft_recovery_rejected(child.state.gen2):
                        child.state.gen2._check_head()
                        return await JSONResponse({"detail": REQUIRES_REVIEW}, status_code=409)(scope, receive, send)
                    if method == "GET" and suffix == "/calendar-tour/opening-status":
                        if scope["query_string"]:
                            return await Response(status_code=422)(scope, receive, send)
                        from beta_engine.api.gen2_admin import _inspection_version

                        runtime = child.state.gen2
                        version = _inspection_version(runtime)
                        if version != app.state.active[2]:
                            # Even an external update preserving HEAD and the journal tail
                            # cannot make a cached in-memory week a freshly verified read.
                            raise G2ConflictError("Reopen the managed Tour after an external write")
                        runtime.store.read_header(runtime.run_id, runtime.head_id, runtime.head_root)
                        week = runtime.state.week
                        value = {
                            "schema_version": "gen2_managed_tour_opening.v1",
                            "run_id": runtime.run_id,
                            "branch_id": runtime.pointer_id,
                            "saved_head_revision_id": runtime.head_id,
                            "season_index": week.season_index,
                            "week": week.week,
                            "pending_draft_entries": len(runtime.pending),
                        }
                        if _inspection_version(runtime) != version:
                            raise G2ConflictError("Managed Tour changed during opening read")
                        # Intentionally no authority token, controls, or closed-history projection.
                        return await JSONResponse(value)(scope, receive, send)
                    position = tour_position(child)
                    historical = re.fullmatch(rf"/calendar-tour/saved-revisions/({ID})/(ranking|sport-history|match-details)", suffix)
                    if method == "GET" and historical:
                        kind = historical[2]
                        params = Request(scope).query_params
                        try:
                            options = (read_match_options(params) if kind == "match-details"
                                       else read_options(params, view=kind == "sport-history"))
                        except ValueError:
                            return await JSONResponse({"detail": "Invalid Saved history page"}, status_code=422)(
                                scope, receive, send)
                        project = {"sport-history": saved_sport_history, "ranking": saved_ranking,
                                   "match-details": saved_match_details}[kind]
                        value = project(child.state.gen2, historical[1], **options)
                        return await JSONResponse(value, headers={SNAPSHOT: position})(scope, receive, send)
                    if method == "POST":
                        saved_reader.drop(child.state.gen2)  # its memory belongs to the command now
                    if suffix in MANAGED_FORK_ROUTES:
                        fresh = Request(scope).headers.getlist(SNAPSHOT) == [position]
                        try:
                            payload = await Request(scope, receive=receive).json()
                            runtime = child.state.gen2
                            if suffix.endswith("/preview"):
                                if not fresh:
                                    raise G2ConflictError("Refresh the current Saved/Draft position")
                                value, _ = managed_fork.review(runtime, opened.run.branch_id,
                                                               managed_fork.ForkCommand.model_validate(payload))
                                status = 200
                            else:
                                commit = managed_fork.ForkCommit.model_validate(payload)
                                value = (managed_fork.execute(runtime, opened.run.branch_id, commit)
                                         if fresh else managed_fork.previous_receipt(runtime, commit))
                                if value is None:
                                    raise G2ConflictError("Refresh the current Saved/Draft position")
                                status = 201
                            return await JSONResponse(value, status_code=status, headers={SNAPSHOT: position})(
                                scope, receive, send)
                        except (ValueError, KeyError, TypeError):
                            return await JSONResponse({"detail": "Fork is not bound to a clean reviewed Saved revision"},
                                                      status_code=409)(scope, receive, send)
                    if method == "POST" and Request(scope).headers.getlist(SNAPSHOT) != [position]:
                        # A response may be lost after a journal/Save commits.
                        # Only an already-authenticated, byte-equivalent command
                        # can bypass freshness, and the bypass has no write path.
                        if suffix == "/calendar-tour/execute" and not scope["query_string"]:
                            try:
                                committed = CalendarTourCommit.model_validate(
                                    await Request(scope, receive=receive).json()
                                )
                                prior = child.state.gen2.receipt_ids.get(committed.command.command_id)
                                if prior is not None and prior.request == committed.model_dump(mode="json"):
                                    result = closed_seasons.brief_command(prior.result)
                                    return await JSONResponse(result, status_code=201, headers={SNAPSHOT: position})(
                                        scope, receive, send)
                            except (ValueError, KeyError, TypeError):
                                pass
                        return await JSONResponse({"detail": "Refresh the current Saved/Draft position"}, status_code=409)(
                            scope, receive, send)
            except ManagedNotFoundError:
                return await Response(status_code=404)(scope, receive, send)
            except _ReviewedFaxDraftPending:
                return await JSONResponse({"detail": _REVIEWED_FAX_DRAFT_PENDING}, status_code=409)(
                    scope, receive, send)
            except G2ConflictError:
                # The existing runtime CAS detects a changed external position.
                # Retire the cached connection, never replay a write here.
                app.state.active = None
                await app.state.lifespan.aclose()
                return await JSONResponse({"detail": "Refresh the current Saved/Draft position"}, status_code=409)(
                    scope, receive, send)
            except (OSError, ValueError, ManagedRegistryError):
                return await JSONResponse({"detail": "The verified career could not be opened"}, status_code=409)(
                    scope, receive, send)

            child_path = f"/admin/runs/{run_id}/branches/{branch_id}{suffix}"
            child_scope = {**scope, "path": child_path, "raw_path": child_path.encode("ascii"), "root_path": "",
                           "path_params": {}, "app": child}

            async def scoped_send(event):
                if event["type"] == "http.response.start" and tour and 200 <= event["status"] < 300:
                    event["headers"] = [*event.get("headers", ()), (SNAPSHOT.lower().encode(), tour_position(child).encode())]
                await send(event)

            await child(child_scope, receive, scoped_send)

    app.mount(BRANCH_PREFIX, career, name="managed-gen2-branch")

    if dist is not None:
        # On the dedicated managed origin, ordinary Admin entry URLs must not
        # mount stock Run creation or the stock catalogue. This is navigation
        # only; legacy APIs and arbitrary Run IDs are deliberately not aliases.
        @app.get("/", include_in_schema=False)
        @app.get("/admin", include_in_schema=False)
        @app.get("/admin/runs", include_in_schema=False)
        @app.get("/admin/runs/new", include_in_schema=False)
        async def native_entry():
            return RedirectResponse(BASE, status_code=307)

        @app.get(BASE, include_in_schema=False)
        @app.get(BASE + "/{run_id}/{branch_id}", include_in_schema=False)
        async def page(run_id: str | None = None, branch_id: str | None = None):
            if run_id is not None and not (re.fullmatch(ID, run_id) and re.fullmatch(ID, branch_id or "")):
                raise HTTPException(404)
            return FileResponse(index, media_type="text/html")

        @app.get("/viewer/gen2/runs/{run_id}", include_in_schema=False)
        async def viewer_page(run_id: str):
            if not re.fullmatch(ID, run_id):
                raise HTTPException(404)
            return FileResponse(index, media_type="text/html")

        app.mount("/assets", StaticFiles(directory=assets), name="managed-gen2-assets")
    return app
