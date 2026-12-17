"""Loopback-only Admin surface for the native L5 no-Tour exhibition slice."""

from contextlib import asynccontextmanager, closing

from fastapi import FastAPI, HTTPException

from beta_engine.api.storage_fault_handlers import install_storage_fault_handlers
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_empty import (
    ManualCommand,
    ManualExecute,
    ManualPosition,
    ManualRuntime,
)


def create_manual_admin_app(database, run_id, branch_id):
    @asynccontextmanager
    async def lifespan(app):
        with closing(L5Store(database, run_id=run_id)) as store:
            app.state.manual = ManualRuntime(store, run_id, branch_id)
            yield

    app = FastAPI(title="Squash Engine Gen II Manual Exhibition", lifespan=lifespan)
    install_storage_fault_handlers(app)
    prefix = f"/admin/runs/{run_id}/branches/{branch_id}/standalone-match"

    def operation(method, *args):
        try:
            return getattr(app.state.manual, method)(*args)
        except ValueError as exc:
            raise HTTPException(409, detail=str(exc)) from exc

    @app.get("/health")
    async def health():
        return {"status": "ok", "engine": "gen2"}

    @app.get(prefix)
    async def view():
        return operation("view")

    @app.get(prefix + "/matches/{match_id}")
    async def match_detail(match_id: str):
        result = operation("match_detail", match_id)
        if result is None:
            raise HTTPException(404, detail="No such exhibition in this native Run and Branch")
        return result

    @app.post(prefix + "/preview")
    async def preview(command: ManualCommand):
        return operation("preview", command)

    @app.post(prefix + "/execute", status_code=201)
    async def execute(body: ManualExecute):
        return operation("execute", body)

    @app.post(prefix + "/save", status_code=201)
    async def save(body: ManualPosition):
        return operation("save", body)

    return app
