"""Dedicated, opt-in Admin API for a single migrated Gen II Run/Branch."""

from contextlib import asynccontextmanager, closing
from pathlib import Path
import json
import re
from uuid import uuid4

from fastapi import FastAPI, Query

from beta_engine.api.routers.admin_calendar_tour import TourSaveRequest, conflict
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourCommit,
    CalendarTourService,
)


def create_gen2_admin_app(database, run_id, branch_id):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    if not all(re.fullmatch(r"[A-Za-z0-9._-]{1,128}", value or "") for value in (run_id, branch_id)):
        raise ValueError("Gen II Admin needs an explicit Run and Branch identity")
    path = Path(database).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Gen II Admin requires an existing migrated SQLite file")

    @asynccontextmanager
    async def lifespan(app):
        with closing(L5Store(path, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch_id, semantic=True)) as runtime:
                app.state.gen2 = runtime
                yield

    # The runtime and its SQLite connection belong to the event-loop thread.
    # This process has no stock engine routes sharing Gen II's scoped patches.
    app = FastAPI(title="Squash Engine Gen II Admin Pilot", lifespan=lifespan)
    branch_path = f"/admin/runs/{run_id}/branches/{branch_id}"
    prefix = branch_path + "/calendar-tour"

    def inspection(runtime):
        runtime._check_head()
        with runtime._step_scope(), runtime._patches({}):
            return CalendarTourService(None)._inspection_from_context(
                runtime.mirror.session, run_id, branch_id, runtime._ctx(), runtime.state,
                runtime.signed, {id(runtime.cp): (runtime.cp, runtime.cp_fp)},
            )

    @app.get("/health")
    async def health():
        return {"status": "ok", "engine": "gen2"}

    @app.get(branch_path + "/packages/fax-opening/adoptions")
    async def opening_adoptions(expected_revision_id: str):
        from beta_engine.application.canonical_knockout_feeders import CanonicalKnockoutFeederPlan
        from beta_engine.application.fax_opening_play import opening_schedule
        from beta_engine.experiment_gen2.saved_draw import KEY

        try:
            runtime = app.state.gen2
            runtime._check_head()
            facts = runtime.summary["facts"]
            if (
                runtime.pending
                or expected_revision_id != runtime.head_id
                or runtime.head_id != facts["migrated_from"]["revision_id"]
                or KEY not in facts
            ):
                raise ValueError("Saved Draw review requires the exact clean migration revision")
            plans = []
            adopted = {item.edition.edition_id for item in runtime.state.editions}
            for event_id, value in facts[KEY].items():
                if event_id in adopted or runtime.closed_has("ed:" + event_id):
                    continue
                plan = CanonicalKnockoutFeederPlan.model_validate_json(json.dumps(value))
                if plan.source_saved_revision_id != expected_revision_id:
                    raise ValueError("Migrated Saved Draw plan names a foreign revision")
                plans.append({
                    "season": str(plan.source.source_event.season),
                    "event_id": event_id,
                    "source_plan_fingerprint": plan.fingerprint,
                    "schedule": opening_schedule(plan.source).model_dump(mode="json"),
                })
            return plans
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(prefix)
    async def inspect():
        try:
            return inspection(app.state.gen2)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/preview")
    async def preview(payload: CalendarTourCommand):
        try:
            runtime = app.state.gen2
            runtime._check_head()
            return runtime.preview(payload)[0]
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/execute", status_code=201)
    async def execute(payload: CalendarTourCommit, include_inspection: bool = Query(False)):
        try:
            runtime = app.state.gen2
            result = runtime.execute(payload.model_dump(mode="json"))
            if not include_inspection:
                return result
            return {
                "schema_version": "calendar_tour_execution_inspection.v1",
                "result": result,
                "inspection": inspection(runtime),
            }
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/save", status_code=201)
    async def save(payload: TourSaveRequest):
        try:
            runtime = app.state.gen2
            runtime._check_head()
            if (
                payload.expected_draft_version != runtime.draft_version
                or payload.expected_calendar_tour_fingerprint != runtime.tour_fingerprint
            ):
                raise ValueError("The Working Draft changed; inspect it again")
            revision = "gen2-saved-" + uuid4().hex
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
