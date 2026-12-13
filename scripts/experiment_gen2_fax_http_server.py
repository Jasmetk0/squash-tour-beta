"""Local-only HTTP adapter for an isolated Gen II FAX benchmark."""

from contextlib import asynccontextmanager, closing
import threading
import time

from fastapi import FastAPI, HTTPException
import uvicorn

from beta_engine.api.routers.admin_calendar_tour import TourSaveRequest
from beta_engine.application.calendar_global_slot_service import slot_inspection
from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourCommit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from tests.api.test_saved_revision_history_api import ApiServer, _free_port


def _conflict(exc):
    return HTTPException(409, detail={"code": "calendar_tour_conflict", "message": str(exc)})


class Gen2ApiServer(ApiServer):
    def __init__(self, path, *, run_id, branch_id, saves):
        self.open_seconds = None
        save_ids = iter(saves)
        next_save = None

        @asynccontextmanager
        async def lifespan(app):
            started = time.monotonic()
            with closing(L5Store(path, run_id=run_id)) as store:
                with closing(L5Runtime.open(store, run_id, branch_id, semantic=True)) as runtime:
                    self.open_seconds = time.monotonic() - started
                    app.state.runtime = runtime
                    yield

        app = FastAPI(lifespan=lifespan)
        prefix = f"/admin/runs/{run_id}/branches/{branch_id}/calendar-tour"

        @app.get("/health")
        async def health():
            return {"status": "ok"}

        def inspect_state():
            runtime = app.state.runtime
            with runtime._step_scope():
                return {
                    **runtime.tour_view(), "saved": not runtime.pending,
                    "state": runtime.state.model_dump(mode="json"),
                    "next_slot": slot_inspection(runtime.state, runtime.cp),
                }

        @app.get(prefix)
        async def inspect():
            try:
                return inspect_state()
            except (KeyError, ValueError, TypeError) as exc:
                raise _conflict(exc) from exc

        @app.post(prefix + "/preview")
        async def preview(payload: CalendarTourCommand):
            try:
                return app.state.runtime.preview(payload)[0]
            except (KeyError, ValueError, TypeError) as exc:
                raise _conflict(exc) from exc

        @app.post(prefix + "/execute", status_code=201)
        async def execute(payload: CalendarTourCommit):
            try:
                return app.state.runtime.execute(payload.model_dump(mode="json"))
            except (KeyError, ValueError, TypeError) as exc:
                raise _conflict(exc) from exc

        @app.post(prefix + "/save", status_code=201)
        async def save(payload: TourSaveRequest):
            nonlocal next_save
            try:
                runtime = app.state.runtime
                if (
                    payload.expected_draft_version != runtime.draft_version
                    or payload.expected_calendar_tour_fingerprint != runtime.tour_fingerprint
                ):
                    raise ValueError("The Working Draft changed; inspect it again")
                if next_save is None:
                    next_save = next(save_ids, None)
                if next_save is None:
                    raise ValueError("No further Save is part of this test")
                revision = next_save
                runtime.save(revision)
                next_save = None
                return {
                    "schema_version": "calendar_tour_save_receipt.v1",
                    "run_id": run_id, "branch_id": branch_id,
                    "saved_revision": {"revision_id": revision},
                    "saved_projection": {
                        "checkpoint_fingerprint": runtime.cp_fp,
                        "tour_fingerprint": runtime.tour_fingerprint,
                        "draft_version": runtime.draft_version,
                        "saved_head_revision_id": runtime.head_id,
                    },
                }
            except (KeyError, ValueError, TypeError) as exc:
                raise _conflict(exc) from exc

        self.port = _free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.app = app
        self.server = uvicorn.Server(uvicorn.Config(
            app=app, host="127.0.0.1", port=self.port, log_level="error",
        ))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
