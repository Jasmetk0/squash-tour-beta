"""Dedicated, opt-in Admin API for a single migrated Gen II Run/Branch."""

from contextlib import asynccontextmanager, closing, nullcontext
from pathlib import Path
import os
import re
from uuid import uuid4

from fastapi import FastAPI, Query, Request

from beta_engine.api.routers.admin_calendar_tour import TourSaveRequest, conflict
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourCommit,
    CalendarTourService,
)


def _with_pending_entry(runtime, view):
    """Expose the closed opening receipt to Admin only after its explicit Save."""
    if not view["saved"] or "pending_opening_entry" in view:
        return view
    if runtime.state.week.ordinal < 1:
        return view
    from beta_engine.experiment_gen2.saved_draw import pending_entry, required_draws

    entry = pending_entry(runtime)
    if entry:
        view.update(entry)
        for key in ("transition_blockers", "season_transition_blockers"):
            view[key] = list(dict.fromkeys([f"opening_entry_required:W{runtime.state.week.week}", *view[key]]))
    elif draws := _due_draws(runtime, required_draws):
        for key in ("transition_blockers", "season_transition_blockers"):
            view[key] = list(dict.fromkeys([*view[key], *("saved_draw_required:" + eid for eid in draws)]))
    return view


def _due_draws(runtime, required_draws):
    if runtime.state.week.ordinal != 1:
        return required_draws(runtime)
    if getattr(runtime.state, "opening_finals_race", None) is None or runtime.state.slot_cursor:
        return ()
    from beta_engine.domain.tournaments.opening_main import second_week_receipt
    from beta_engine.experiment_gen2.saved_draw import adoption_inputs

    if second_week_receipt(runtime.signed) is None:
        return ()
    return tuple(item["event_id"] for item in adoption_inputs(runtime))


def _inspection_version(runtime):
    """Treat the Working Draft as part of the read position even before Save."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    runtime._check_head()
    db = runtime.store.db
    version = db.execute("PRAGMA data_version").fetchone()[0]
    tail = db.execute(
        "SELECT seq, base_root, link FROM l5_drafts WHERE branch_id=? ORDER BY seq DESC LIMIT 1",
        (runtime.pointer_id,),
    ).fetchone()
    expected = (len(runtime.pending), runtime.head_root, runtime.draft_link) if runtime.pending else None
    if tail != expected:
        raise G2ConflictError("Draft journal changed. Restart on the current draft")
    return version


def _consistent_inspection(runtime, reader, inspect):
    """Cover both the live projection and closed evidence, including an empty prefix."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    version = _inspection_version(runtime)
    result = reader.attach(runtime, inspect(runtime))
    if _inspection_version(runtime) != version:
        raise G2ConflictError("Saved source changed during inspection")
    return result


def create_gen2_admin_app(database, run_id, branch_id):
    from beta_engine.experiment_gen2.edition_inspection import EditionInspection
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    if not all(re.fullmatch(r"[A-Za-z0-9._-]{1,128}", value or "") for value in (run_id, branch_id)):
        raise ValueError("Gen II Admin needs an explicit Run and Branch identity")
    experimental = os.environ.get('SQUASH_GEN2_READ_V2') == '1'
    path = Path(database).resolve(strict=True)
    check_store(path, run_id, branch_id)

    @asynccontextmanager
    async def lifespan(app):
        with closing(L5Store(path, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch_id, semantic=True)) as runtime:
                app.state.gen2 = runtime
                app.state.edition_history = EditionInspection()
                if experimental:
                    from beta_engine.experiment_gen2.active_read import ActiveRead
                    app.state.active_read = ActiveRead(runtime)
                yield

    # The runtime and its SQLite connection belong to the event-loop thread.
    # This process has no stock engine routes sharing Gen II's scoped patches.
    app = FastAPI(title="Squash Engine Gen II Admin Pilot", lifespan=lifespan)
    branch_path = f"/admin/runs/{run_id}/branches/{branch_id}"
    prefix = branch_path + "/calendar-tour"

    def inspection(runtime):
        runtime._check_head()
        with runtime._step_scope(), runtime._patches({}):
            view = CalendarTourService(None)._inspection_from_context(
                runtime.mirror.session, run_id, branch_id, runtime._ctx(), runtime.state,
                runtime.signed, {id(runtime.cp): (runtime.cp, runtime.cp_fp)},
            )

        return _with_pending_entry(runtime, view)

    def check_position(request, *, writing=False):
        token = request.headers.get("X-Gen2-Snapshot")
        if token is None:
            return  # Legacy clients retain their original command/receipt checks.
        if not experimental:
            raise ValueError("Active Admin reads are disabled")
        from beta_engine.experiment_gen2.active_read import _require_same

        _require_same(app.state.gen2, app.state.active_read.version, token)
        if writing:
            app.state.active_read.serial.interrupt()

    if experimental:
        from beta_engine.experiment_gen2.active_read import mount
        mount(app, prefix, inspection, conflict)

    @app.get("/health")
    async def health():
        return {"status": "ok", "engine": "gen2"}

    @app.get(branch_path + "/packages/fax-opening/adoptions")
    async def opening_adoptions(expected_revision_id: str):
        from beta_engine.experiment_gen2.saved_draw import adoption_inputs

        try:
            runtime = app.state.gen2
            runtime._check_head()
            if expected_revision_id != runtime.head_id:
                raise ValueError("Saved Draw review requires the current Saved revision")
            return adoption_inputs(runtime)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    def inspection_lock():
        # A legacy reader and v2/verified share the same bounded worker budget.
        return app.state.active_read.lock if experimental else nullcontext()

    @app.get(prefix)
    async def inspect():
        try:
            runtime = app.state.gen2
            async with inspection_lock():
                return _consistent_inspection(runtime, app.state.edition_history, inspection)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/preview")
    async def preview(request: Request, payload: CalendarTourCommand):
        try:
            runtime = app.state.gen2
            runtime._check_head()
            check_position(request)
            return runtime.preview(payload)[0]
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/execute", status_code=201)
    async def execute(request: Request, payload: CalendarTourCommit, include_inspection: bool = Query(False)):
        try:
            runtime = app.state.gen2
            def commit():
                check_position(request, writing=True)
                with app.state.edition_history.append_scope(runtime):
                    return runtime.execute(payload.model_dump(mode="json"))

            if not include_inspection:
                return commit()
            async with inspection_lock():
                result = commit()
                return {
                    "schema_version": "calendar_tour_execution_inspection.v1",
                    "result": result,
                    "inspection": _consistent_inspection(runtime, app.state.edition_history, inspection),
                }
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/save", status_code=201)
    async def save(request: Request, payload: TourSaveRequest):
        try:
            runtime = app.state.gen2
            runtime._check_head()
            check_position(request, writing=True)
            if (
                payload.expected_draft_version != runtime.draft_version
                or payload.expected_calendar_tour_fingerprint != runtime.tour_fingerprint
            ):
                raise ValueError("The Working Draft changed; inspect it again")
            revision = "gen2-saved-" + uuid4().hex
            with app.state.edition_history.append_scope(runtime):
                runtime.save(revision)
            header = runtime.header
            return {
                "schema_version": "calendar_tour_save_receipt.v1",
                "run_id": run_id,
                "branch_id": branch_id,
                "saved_revision": {
                    "revision_id": revision, "run_id": run_id, "branch_id": branch_id,
                    "parent_revision_id": header["parent_revision_id"], "sequence": header["sequence"],
                    "kind": header["kind"], "content_hash": runtime.head_root,
                    "content_hash_algorithm": "g2.l5",
                },
                "working_draft": {
                    "status": "clean", "change_count": 0, "draft_version": runtime.draft_version,
                    "base_saved_revision_id": revision,
                },
                "saved_projection": None,
            }
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    return app
