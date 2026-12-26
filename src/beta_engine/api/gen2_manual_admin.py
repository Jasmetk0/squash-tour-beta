"""Loopback-only Admin surface for the native L5 no-Tour exhibition slice."""

from contextlib import asynccontextmanager, closing

from fastapi import FastAPI, HTTPException

from beta_engine.api.storage_fault_handlers import install_storage_fault_handlers
from beta_engine.experiment_gen2 import manual_history as history
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.native_empty import (
    ManualCommand,
    ManualExecute,
    ManualPosition,
    ManualRuntime,
    _opening,
)


def _sporting_run_id(opened) -> str:
    return getattr(opened, "sporting_run_id", None) or opened.run.run_id


def _registered_scope(store, opened, chain):
    from beta_engine.experiment_gen2.managed_profiles import is_imported_key

    initial = chain[-1][2]
    origin_name = (
        initial["change_summary"]["native_manual_origin"]["display_name"]
        if is_imported_key(opened.run.package_key)
        else opened.run.display_name
    )
    expected = _opening(origin_name)
    if ((_sporting_run_id(opened), opened.run.branch_id) != (expected["run_id"], expected["branch_id"])
            or initial["top"] != {"native_manual_origin": history.digest(expected)}
            or store.get_blob(history.digest(expected)) != u_text(expected)):
        raise G2IntegrityError("Native manual lineage does not bind the registered Run opening")


def manual_branch_verified(opened, branch_id):
    run, primary = _sporting_run_id(opened), opened.run.branch_id
    with closing(L5Store.inspection_reader(opened.path, run, opened.file_identity)) as store:
        store.db.execute("BEGIN")
        if not store.db.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (branch_id,)).fetchone():
            return False
        chain = history.manual_lineage(store, run, primary, branch_id)
        _registered_scope(store, opened, chain)
        for i, row in enumerate(chain):
            if row[2]["kind"] == history.FORK:
                history.verify_fork(store, run, primary, row, chain[i + 1])
        store.assert_same_file()
    return True


def manual_directory(opened):
    run, primary = _sporting_run_id(opened), opened.run.branch_id
    with closing(L5Store.inspection_reader(opened.path, run, opened.file_identity)) as store:
        store.db.execute("BEGIN")
        chain = history.manual_lineage(store, run, primary, primary)
        _registered_scope(store, opened, chain)
        value = history.directory(store, run, primary)
        store.assert_same_file()
        return {**value, "run_id": opened.run.run_id}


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

    @app.get(prefix + "/saved-revisions")
    async def saved_history():
        return operation("history")

    revision_path = prefix + "/saved-revisions/{target_id}"

    @app.get(revision_path)
    async def saved_detail(target_id: str):
        return operation("history", target_id)

    @app.get(revision_path + "/restore-preflight")
    async def restore_preflight(target_id: str):
        return operation("restore_preview", target_id)

    @app.post(revision_path + "/restore", status_code=201)
    async def restore_saved(target_id: str, body: history.ManualRestoreCommit):
        return operation("restore_execute", target_id, body)

    @app.post(prefix + "/fork/preview")
    async def fork_preview(body: history.ManualForkCommand):
        return operation("fork_preview", body)

    @app.post(prefix + "/fork/execute", status_code=201)
    async def fork_execute(body: history.ManualForkCommit):
        return operation("fork_execute", body)

    return app
