"""Explicit, single-operator loopback Admin for backend-owned Gen II Runs."""

import re
import sqlite3
from asyncio import Lock
from contextlib import AsyncExitStack, asynccontextmanager
from contextvars import ContextVar
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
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
    parse_ranking_history_options,
    parse_ranking_options,
    viewer_entries,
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
from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.managed_registry import (
    ManagedConflictError,
    ManagedIdentity,
    ManagedNotFoundError,
    ManagedRegistry,
    ManagedRegistryError,
)
from beta_engine.experiment_gen2.reviewed_fax_managed import PROFILE as _REVIEWED_FAX

ID = r"[A-Za-z0-9_-]{1,128}"
BRANCH_PREFIX = "/admin/gen2/runs/{run_id}/branches/{branch_id}"
BASE = "/admin/gen2"
SNAPSHOT = "X-Gen2-Managed-Snapshot"
CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
READ_TOUR = re.compile(rf"/calendar-tour(?:/opening-status|/reviewed-controls|/edition-drafts|/post-draw-withdrawal-review|/saved-revisions(?:/{ID}(?:/restore-preflight|/ranking|/sport-history|/match-details)?)?)?")
WRITE_TOUR = re.compile(
    rf"/calendar-tour/(?:preview|execute|save|(?:fork|edition-drafts)/(?:preview|execute)|saved-revisions/{ID}/restore)"
)
MANUAL = "/standalone-match"
READ_MANUAL = re.compile(rf"{MANUAL}(?:/matches/{ID}|/saved-revisions(?:/{ID}(?:/restore-preflight)?)?)?")
WRITE_MANUAL = re.compile(rf"{MANUAL}/(?:preview|execute|save|fork/(?:preview|execute)|saved-revisions/{ID}/restore)")
_REVIEWED_FAX_CONTROLS = "/calendar-tour/reviewed-controls"
MANAGED_FORK_ROUTES = frozenset({"/calendar-tour/fork/preview", "/calendar-tour/fork/execute"})
_REVIEWED_FAX_ROUTES = re.compile(
    rf"/calendar-tour(?:/(?:opening-status|reviewed-controls|preview|execute|save|saved-revisions"
    rf"(?:/{ID}(?:/(?:restore-preflight|restore))?)?))?"
)


class _ReviewedFaxDraftPending(Exception):
    """Keep the live writer available until the operator explicitly Saves."""


class CreatePreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(strict=True, min_length=1, max_length=RUN_DISPLAY_NAME_MAX_LENGTH)
    profile_id: str = Field(strict=True, max_length=64)


class CreateConfirmation(CreatePreview):
    preview_fingerprint: str = Field(strict=True, pattern=r"^[a-f0-9]{64}$")
    command_id: str = Field(strict=True, pattern=rf"^{ID}$")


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
    return (
        request.method == "POST"
        and headers.getlist("origin") == [origin]
        and headers.getlist("content-type") == ["application/json"]
        and headers.getlist("x-squash-gen2-intent") == ["managed-v1"]
    )


def public_run(run):
    return {"run_id": run.run_id, "branch_id": run.branch_id, "display_name": run.display_name,
            "profile_id": run.package_key or profiles.MANUAL}


def reviewed_fax_controls(runtime, opened_data_version):
    """The authenticated position only; never materialize Tour history or eligibility."""
    from beta_engine.api.gen2_admin import _inspection_version

    version = _inspection_version(runtime)
    if version != opened_data_version:
        raise G2ConflictError("Reopen the managed Tour after an external write")
    runtime.store.read_header(runtime.run_id, runtime.head_id, runtime.head_root)
    week = runtime.state.week
    value = {
        "schema_version": "gen2_managed_reviewed_fax_controls.v1",
        "run_id": runtime.run_id,
        "branch_id": runtime.pointer_id,
        "saved_head_revision_id": runtime.head_id,
        "checkpoint_fingerprint": runtime.cp_fp,
        "tour_fingerprint": runtime.tour_fingerprint,
        "draft_version": runtime.draft_version,
        "pending_draft_entries": len(runtime.pending),
        "saved": not runtime.pending,
        "season_index": week.season_index,
        "week": week.week,
        "slot_cursor": runtime.state.slot_cursor,
    }
    position = _tour_position_token(runtime)
    if _inspection_version(runtime) != version:
        raise G2ConflictError("Managed Tour changed during controls read")
    return value, position


def _tour_position_token(runtime):
    return canonical_hash([runtime.run_id, runtime.pointer_id, runtime.head_id, runtime.head_root,
                           runtime.draft_version, runtime.draft_link, runtime.tour_fingerprint])


def create_managed_admin_app(root: Path, *, port: int, dist: Path | None = None, reviewed_fax=None):
    if not 1024 <= port <= 65535:
        raise ValueError("Choose an explicit non-privileged loopback port")
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"
    ranking_scans = RankingHistoryScans()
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
        return {"enabled": True, "profiles": profiles.PROFILES, "manual_history": True,
                "calendar_authoring": True, "tour_opening_status": True}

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

    @app.get("/viewer/gen2/runs/{run_id}/entries")
    @app.get("/viewer/gen2/runs/{run_id}/ranking")
    @app.get("/viewer/gen2/runs/{run_id}/ranking-history")
    @app.get("/viewer/gen2/runs/{run_id}/entry-history")
    @app.get("/viewer/gen2/runs/{run_id}/edition-scores")
    async def read_viewer_publication(run_id: str, request: Request):
        if not re.fullmatch(ID, run_id):
            raise HTTPException(404)
        parser, presenter = {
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
                if (not opened.run.package_key or opened.run.package_key == _REVIEWED_FAX
                        or not profiles.resolve_profile(opened.run.package_key).entry_portfolio):
                    raise ViewerUnavailable("Viewer publications are not enabled for this reviewed profile")
                return presenter(opened, **options)
            except ViewerContinuationExpired as exc:
                raise HTTPException(410, "Viewer ranking history continuation expired. Start again from the Saved revision.") from exc
            except (ManagedNotFoundError, ViewerUnavailable) as exc:
                raise HTTPException(404, "Saved Viewer publication is unavailable") from exc
            except (OSError, sqlite3.DatabaseError, KeyError, ValueError, ManagedRegistryError) as exc:
                raise HTTPException(409, "Verified Viewer publication is unavailable") from exc

    @app.get(BASE + "/runs/{run_id}/existing-profile")
    async def existing_profile(run_id: str, request: Request):
        # Do not advertise a new Create profile or resolve arbitrary user paths.
        if (reviewed_fax is None or run_id != reviewed_fax.review.run_id
                or not re.fullmatch(ID, run_id)):
            raise HTTPException(404, "Existing career profile is unavailable")
        if request.scope["query_string"]:
            raise HTTPException(422, "Existing career profile takes no parameters")
        async with app.state.lock:
            try:
                opened = registry.open(run_id, reviewed_fax.review.branch_id, exposed=exposed)
                if opened.run.package_key != _REVIEWED_FAX:
                    raise ManagedNotFoundError("Managed Run does not use this reviewed profile")
                from beta_engine.experiment_gen2.fax_four_w3_completion import W3_EDITION_ID

                return {
                    "schema_version": "gen2_managed_existing_tour_profile.v1",
                    "run_id": opened.run.run_id,
                    "primary_branch_id": opened.run.branch_id,
                    "profile": {"id": _REVIEWED_FAX, "kind": "tour", "label": "Reviewed FAX W3"},
                    "creation_enabled": False,
                    "controls": {
                        "tour": ["preview", "execute", "save"],
                        "position_projection": "reviewed-controls",
                        "sporting_actions": ["next-slot", "confirm-result"],
                        "edition_id": W3_EDITION_ID,
                        "restore": "reviewed-w3-publication",
                        "fork": False,
                        "viewer": False,
                        "calendar_authoring": False,
                    },
                }
            except ManagedNotFoundError as exc:
                raise HTTPException(404, "Existing career profile is unavailable") from exc
            except (OSError, sqlite3.DatabaseError, ValueError, ManagedRegistryError) as exc:
                raise HTTPException(409, "Verified existing profile is unavailable") from exc

    @app.get(BASE + "/runs/{run_id}/branches")
    async def branches(run_id: str):
        if not re.fullmatch(ID, run_id):
            raise HTTPException(404)
        async with app.state.lock:
            try:
                opened = _open_primary(run_id)
                if opened.run.package_key == _REVIEWED_FAX:
                    return reviewed_fax.directory(opened)
                return managed_fork.directory(opened) if opened.run.package_key is not None else manual_directory(opened)
            except ManagedNotFoundError as exc:
                raise HTTPException(404) from exc
            except (OSError, ValueError, ManagedRegistryError) as exc:
                raise HTTPException(409, "Verified Branch directory unavailable") from exc

    def _open_branch(run_id, branch_id, tour):
        try:
            return registry.open(run_id, branch_id, exposed=exposed)
        except ManagedNotFoundError:
            opened = _open_primary(run_id)
            if opened.run.package_key == _REVIEWED_FAX or bool(opened.run.package_key) != bool(tour):
                raise ManagedNotFoundError("Managed Branch is unavailable")
            verified = managed_fork.branch_verified if tour else manual_branch_verified
            if not verified(opened, branch_id):
                raise ManagedNotFoundError("Managed Branch not found")
            return opened

    def tour_position(child):
        from beta_engine.api.gen2_admin import _inspection_version
        runtime = child.state.gen2
        _inspection_version(runtime)
        return _tour_position_token(runtime)

    async def _activate(opened, run_id, branch_id, *, tour):
        key = (run_id, branch_id, opened.file_identity)
        active = app.state.active
        if active is not None and active[0] != key and reviewed_fax is not None:
            current_key, current_child, _ = active
            if (current_key[:2] == (reviewed_fax.review.run_id, reviewed_fax.review.branch_id)
                    and current_child.state.gen2.pending):
                raise _ReviewedFaxDraftPending("Save the current reviewed FAX draft before switching careers")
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
        if not (tour or manual):
            return await Response(status_code=404)(scope, receive, send)

        async with app.state.lock:
            try:
                opened = _open_branch(run_id, branch_id, tour)
                if bool(opened.run.package_key) != bool(tour):
                    return await Response(status_code=404)(scope, receive, send)
                is_reviewed_fax = opened.run.package_key == _REVIEWED_FAX
                if is_reviewed_fax and (reviewed_fax is None or not _REVIEWED_FAX_ROUTES.fullmatch(suffix)):
                    return await Response(status_code=404)(scope, receive, send)
                if suffix == _REVIEWED_FAX_CONTROLS and not is_reviewed_fax:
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
                    if method == "GET" and suffix == _REVIEWED_FAX_CONTROLS:
                        if scope["query_string"]:
                            return await Response(status_code=422)(scope, receive, send)
                        value, position = reviewed_fax_controls(child.state.gen2, app.state.active[2])
                        return await JSONResponse(value, headers={SNAPSHOT: position})(scope, receive, send)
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
                                    return await JSONResponse(prior.result, status_code=201, headers={SNAPSHOT: position})(
                                        scope, receive, send)
                            except (ValueError, KeyError, TypeError):
                                pass
                        return await JSONResponse({"detail": "Refresh the current Saved/Draft position"}, status_code=409)(
                            scope, receive, send)
            except ManagedNotFoundError:
                return await Response(status_code=404)(scope, receive, send)
            except _ReviewedFaxDraftPending as exc:
                return await JSONResponse({"detail": str(exc)}, status_code=409)(scope, receive, send)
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
        @app.get(BASE, include_in_schema=False)
        @app.get(BASE + "/{run_id}/{branch_id}", include_in_schema=False)
        @app.get("/admin/runs/new", include_in_schema=False)
        @app.get("/admin/runs", include_in_schema=False)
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
