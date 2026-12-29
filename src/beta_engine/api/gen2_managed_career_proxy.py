"""Branch-scoped ASGI career proxy for Managed Gen II Admin."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import anyio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from beta_engine.api import gen2_managed_fork as managed_fork
from beta_engine.api.gen2_managed_archives import (
    ChildForwardOptions,
    forward_child_app,
    project_local_run_envelope,
)
from beta_engine.api.gen2_managed_history import (
    read_match_options,
    read_options,
    saved_match_details,
    saved_ranking,
    saved_sport_history,
)
from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.experiment_gen2 import closed_seasons, saved_reader
from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.managed_registry import (
    ManagedNotFoundError,
    ManagedRegistryError,
)
from beta_engine.experiment_gen2.portable import (
    CAREER_BUSY_PUBLIC_MESSAGE,
    CareerBusyError,
    CareerOperationCoordinator,
)

_HISTORICAL_SAVED_RE = re.compile(
    r"/calendar-tour/saved-revisions/([A-Za-z0-9_-]{1,128})/(ranking|sport-history|match-details)"
)
_SAVED_PROJECTORS = {
    "sport-history": saved_sport_history,
    "ranking": saved_ranking,
    "match-details": saved_match_details,
}
_BUSY_POST_DRAIN_BYTES = 64 * 1024
_BUSY_POST_DRAIN_SECONDS = 0.25


@dataclass(frozen=True)
class CareerProxyConfig:
    """Dependencies and route patterns for the managed branch ASGI sub-app."""

    app: FastAPI
    coordinator: CareerOperationCoordinator
    open_branch: Callable[[str, str, Any], Any]
    activate: Callable[..., Awaitable[FastAPI]]
    tour_position: Callable[[FastAPI], str]
    base_prefix: str
    snapshot_header: str
    id_pattern: str
    read_tour: re.Pattern[str]
    write_tour: re.Pattern[str]
    read_manual: re.Pattern[str]
    write_manual: re.Pattern[str]
    closed_history_path: str
    managed_fork_routes: frozenset[str]
    reviewed_fax_profile: str
    reviewed_fax_routes: re.Pattern[str]
    reviewed_fax: Any
    reviewed_fax_draft_pending_exc: type[Exception]
    reviewed_fax_draft_pending_msg: str


@dataclass(frozen=True)
class _CareerRouteRequest:
    run_id: str
    branch_id: str
    suffix: str
    method: str
    tour: Any
    manual: Any


def _match_career_route(cfg: CareerProxyConfig, scope: dict[str, Any]) -> _CareerRouteRequest | None:
    run_id = scope["path_params"]["run_id"]
    branch_id = scope["path_params"]["branch_id"]
    prefix = f"{cfg.base_prefix}/runs/{run_id}/branches/{branch_id}"
    suffix = scope["path"][len(prefix) :]
    method = scope["method"]
    if method not in ("GET", "POST"):
        return None
    if not (re.fullmatch(cfg.id_pattern, run_id) and re.fullmatch(cfg.id_pattern, branch_id)):
        return None
    tour = (cfg.read_tour if method == "GET" else cfg.write_tour).fullmatch(suffix)
    manual = (cfg.read_manual if method == "GET" else cfg.write_manual).fullmatch(suffix)
    if not (tour or manual) or (suffix == cfg.closed_history_path and not closed_seasons.enabled()):
        return None
    return _CareerRouteRequest(
        run_id=run_id, branch_id=branch_id, suffix=suffix, method=method, tour=tour, manual=manual
    )


def _build_opening_status_response(
    cfg: CareerProxyConfig,
    scope: dict[str, Any],
    child: FastAPI,
    opened: Any,
    run_id: str,
) -> Response:
    if scope["query_string"]:
        return Response(status_code=422)
    from beta_engine.api.gen2_admin import _inspection_version

    runtime = child.state.gen2
    version = _inspection_version(runtime)
    if version != cfg.app.state.active[2]:
        # Even an external update preserving HEAD and the journal tail
        # cannot make a cached in-memory week a freshly verified read.
        raise G2ConflictError("Reopen the managed Tour after an external write")
    runtime.store.read_header(runtime.run_id, runtime.head_id, runtime.head_root)
    week = runtime.state.week
    value = project_local_run_envelope(
        {
            "schema_version": "gen2_managed_tour_opening.v1",
            "run_id": runtime.run_id,
            "branch_id": runtime.pointer_id,
            "saved_head_revision_id": runtime.head_id,
            "season_index": week.season_index,
            "week": week.week,
            "pending_draft_entries": len(runtime.pending),
        },
        local_run_id=run_id,
        sporting_run_id=opened.sporting_run_id,
    )
    if _inspection_version(runtime) != version:
        raise G2ConflictError("Managed Tour changed during opening read")
    # Intentionally no authority token, controls, or closed-history projection.
    return JSONResponse(value)


def _build_saved_history_response(
    cfg: CareerProxyConfig,
    scope: dict[str, Any],
    match: re.Match[str],
    child: FastAPI,
    opened: Any,
    run_id: str,
    position: str,
) -> Response:
    kind = match[2]
    params = Request(scope).query_params
    try:
        options = (
            read_match_options(params)
            if kind == "match-details"
            else read_options(params, view=kind == "sport-history")
        )
    except ValueError:
        return JSONResponse({"detail": "Invalid Saved history page"}, status_code=422)
    projected = project_local_run_envelope(
        _SAVED_PROJECTORS[kind](child.state.gen2, match[1], **options),
        local_run_id=run_id,
        sporting_run_id=opened.sporting_run_id,
    )
    return JSONResponse(projected, headers={cfg.snapshot_header: position})


def _run_managed_fork_preview(
    runtime: Any,
    branch_id: str,
    payload: Any,
    *,
    fresh: bool,
) -> tuple[Any, int]:
    if not fresh:
        raise G2ConflictError("Refresh the current Saved/Draft position")
    value, _ = managed_fork.review(
        runtime, branch_id, managed_fork.ForkCommand.model_validate(payload)
    )
    return value, 200


def _run_managed_fork_execute(
    runtime: Any,
    branch_id: str,
    payload: Any,
    *,
    fresh: bool,
) -> tuple[Any, int]:
    commit = managed_fork.ForkCommit.model_validate(payload)
    value = (
        managed_fork.execute(runtime, branch_id, commit)
        if fresh
        else managed_fork.previous_receipt(runtime, commit)
    )
    if value is None:
        raise G2ConflictError("Refresh the current Saved/Draft position")
    return value, 201


async def _read_positioned_payload(cfg: CareerProxyConfig, request: Request, child: FastAPI, position: str) -> Any:
    try:
        payload = await request.json()
    except (ValueError, KeyError, TypeError):
        # Both intercepts reject a null payload through their existing validation path.
        return None
    # The app lock protects local requests, not another process writing while we
    # await a request body. Let a conflict retire the cached runtime in dispatch.
    if cfg.tour_position(child) != position:
        raise G2ConflictError("Managed Tour changed during command upload")
    return payload


async def _handle_managed_fork(
    cfg: CareerProxyConfig,
    scope: dict[str, Any],
    receive: Any,
    *,
    child: FastAPI,
    opened: Any,
    route: _CareerRouteRequest,
    position: str,
) -> Response:
    request = Request(scope, receive=receive)
    fresh = request.headers.getlist(cfg.snapshot_header) == [position]
    runner = _run_managed_fork_preview if route.suffix.endswith("/preview") else _run_managed_fork_execute
    payload = await _read_positioned_payload(cfg, request, child, position)
    try:
        value, status = runner(child.state.gen2, opened.run.branch_id, payload, fresh=fresh)
        projected = project_local_run_envelope(
            value, local_run_id=route.run_id, sporting_run_id=opened.sporting_run_id
        )
        return JSONResponse(projected, status_code=status, headers={cfg.snapshot_header: position})
    except (ValueError, KeyError, TypeError):
        return JSONResponse({"detail": "Fork is not bound to a clean reviewed Saved revision"}, status_code=409)


def _retry_response(runtime: Any, payload: Any, run_id: str, headers: dict[str, str]) -> Response | None:
    # A reply may be lost after a journal/Save commits. Only a matching
    # authenticated receipt can bypass freshness. Never re-execute the command.
    try:
        committed = CalendarTourCommit.model_validate(payload)
        prior = runtime.receipt_ids.get(committed.command.command_id)
        if prior is None or not committed.matches_request(prior.request):
            return None
        # This short path bypasses forward_child_app, including its Independent Copy projection.
        result = project_local_run_envelope(
            closed_seasons.brief_command(prior.result), local_run_id=run_id, sporting_run_id=runtime.run_id
        )
        return JSONResponse(result, status_code=201, headers=headers)
    except (ValueError, KeyError, TypeError):
        return None


async def _handle_stale_post(
    cfg: CareerProxyConfig,
    scope: dict[str, Any],
    receive: Any,
    *,
    child: FastAPI,
    route: _CareerRouteRequest,
    position: str,
) -> Response:
    if route.suffix == "/calendar-tour/execute" and not scope["query_string"]:
        payload = await _read_positioned_payload(cfg, Request(scope, receive=receive), child, position)
        retry = _retry_response(child.state.gen2, payload, route.run_id, {cfg.snapshot_header: position})
        if retry is not None:
            return retry
    return JSONResponse({"detail": "Refresh the current Saved/Draft position"}, status_code=409)


async def _handle_tour_intercepts(
    cfg: CareerProxyConfig,
    scope: dict[str, Any],
    receive: Any,
    *,
    child: FastAPI,
    opened: Any,
    route: _CareerRouteRequest,
) -> Response | None:
    from beta_engine.experiment_gen2.native_draft_recovery_status import (
        REQUIRES_REVIEW,
        native_draft_recovery_rejected,
    )

    if native_draft_recovery_rejected(child.state.gen2):
        child.state.gen2._check_head()
        return JSONResponse({"detail": REQUIRES_REVIEW}, status_code=409)
    binding = getattr(child.state, "imported_w52", None)
    if binding and binding["status"] == "saved_ancestry_required" and route.method == "POST":
        # A legacy Compact can still be inspected. Keep the entire Branch
        # read-only, including private Edition drafts, before journaling.
        await _discard_busy_post(receive)
        return JSONResponse({"detail": "This ATP W52 snapshot needs the original Full or Custom archive."},
                            status_code=409)
    if route.method == "GET" and route.suffix == "/calendar-tour/opening-status":
        return _build_opening_status_response(cfg, scope, child, opened, route.run_id)
    position = cfg.tour_position(child)
    historical = _HISTORICAL_SAVED_RE.fullmatch(route.suffix)
    if route.method == "GET" and historical:
        return _build_saved_history_response(cfg, scope, historical, child, opened, route.run_id, position)
    if route.method == "POST":
        saved_reader.drop(child.state.gen2)  # its memory belongs to the command now
    if route.suffix in cfg.managed_fork_routes:
        return await _handle_managed_fork(cfg, scope, receive, child=child, opened=opened, route=route, position=position)
    if route.method == "POST" and Request(scope).headers.getlist(cfg.snapshot_header) != [position]:
        return await _handle_stale_post(cfg, scope, receive, child=child, route=route, position=position)
    return None


async def _resolve_and_intercept(
    cfg: CareerProxyConfig,
    scope: dict[str, Any],
    receive: Any,
    route: _CareerRouteRequest,
) -> tuple[Any, FastAPI] | Response:
    opened = cfg.open_branch(route.run_id, route.branch_id, route.tour)
    if profiles.is_tour_package_key(opened.run.package_key) != bool(route.tour):
        return Response(status_code=404)
    is_reviewed_fax = opened.run.package_key == cfg.reviewed_fax_profile
    if is_reviewed_fax and (cfg.reviewed_fax is None or not cfg.reviewed_fax_routes.fullmatch(route.suffix)):
        return Response(status_code=404)
    child = await cfg.activate(opened, route.run_id, route.branch_id, tour=bool(route.tour))
    if route.manual:
        child.state.manual._check()
    if route.tour:
        intercepted = await _handle_tour_intercepts(cfg, scope, receive, child=child, opened=opened, route=route)
        if intercepted is not None:
            return intercepted
    return opened, child


async def _dispatch_career(
    cfg: CareerProxyConfig,
    scope: dict[str, Any],
    receive: Any,
    send: Any,
    route: _CareerRouteRequest,
) -> None:
    try:
        resolved = await _resolve_and_intercept(cfg, scope, receive, route)
    except ManagedNotFoundError:
        await Response(status_code=404)(scope, receive, send)
        return
    except cfg.reviewed_fax_draft_pending_exc:
        await JSONResponse({"detail": cfg.reviewed_fax_draft_pending_msg}, status_code=409)(scope, receive, send)
        return
    except G2ConflictError:
        # The existing runtime CAS detects a changed external position.
        # Retire the cached connection, never replay a write here.
        cfg.app.state.active = None
        await cfg.app.state.lifespan.aclose()
        await JSONResponse({"detail": "Refresh the current Saved/Draft position"}, status_code=409)(scope, receive, send)
        return
    except (OSError, ValueError, ManagedRegistryError):
        await JSONResponse({"detail": "The verified career could not be opened"}, status_code=409)(scope, receive, send)
        return

    if isinstance(resolved, Response):
        await resolved(scope, receive, send)
        return

    opened, child = resolved
    child_path = f"/admin/runs/{opened.sporting_run_id}/branches/{route.branch_id}{route.suffix}"
    child_scope = {
        **scope,
        "path": child_path,
        "raw_path": child_path.encode("ascii"),
        "root_path": "",
        "path_params": {},
        "app": child,
    }
    snap_hdr_fn = (
        (lambda: (cfg.snapshot_header.lower().encode(), cfg.tour_position(child).encode())) if route.tour else None
    )
    forward_opts = ChildForwardOptions(
        local_run_id=route.run_id,
        sporting_run_id=opened.sporting_run_id,
        snapshot_header_fn=snap_hdr_fn,
    )
    await forward_child_app(child, child_scope, receive, send, options=forward_opts)


async def _discard_busy_post(receive: Any) -> None:
    # Finish a small local command body before replying. Closing a Windows
    # loopback connection with unread request bytes can lose the 409 response.
    remaining = _BUSY_POST_DRAIN_BYTES
    with anyio.move_on_after(_BUSY_POST_DRAIN_SECONDS):
        while remaining > 0:
            message = await receive()
            if not message.get("more_body"):
                return
            remaining -= len(message.get("body", b""))


def create_managed_career_asgi(cfg: CareerProxyConfig):
    """Build the branch-mounted ASGI handler with scoped read/write lease enforcement."""

    async def career(scope, receive, send):
        route = _match_career_route(cfg, scope)
        if route is None:
            await Response(status_code=404)(scope, receive, send)
            return
        mutating = route.method == "POST" and not route.suffix.endswith("/preview")
        lease_owner = f"admin-{uuid4().hex[:12]}"
        try:
            async with cfg.app.state.lock:
                with cfg.coordinator.career_request_lease(route.run_id, lease_owner, mutating=mutating):
                    await _dispatch_career(cfg, scope, receive, send, route)
        except CareerBusyError as exc:
            if route.method == "POST":
                await _discard_busy_post(receive)
            await JSONResponse(
                {"detail": CAREER_BUSY_PUBLIC_MESSAGE, "code": exc.code}, status_code=409
            )(scope, receive, send)

    return career
