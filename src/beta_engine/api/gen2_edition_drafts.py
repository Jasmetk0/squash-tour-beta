"""One explicit native Admin review/Execute lane for private Edition Drafts."""

from fastapi import HTTPException, Request
from pydantic import ValidationError

from beta_engine.api.tour_contract import conflict
from beta_engine.experiment_gen2.edition_drafts import (
    DraftCommand,
    DraftCommit,
    inspect,
    preview,
)


async def _body(request, schema):
    try:
        return schema.model_validate_json(await request.body())
    except ValidationError as exc:
        raise HTTPException(422, "Invalid native Edition Draft request") from exc


def mount(app, prefix, inspection_version, check_position):
    @app.get(prefix + "/edition-drafts")
    async def inspect_drafts():
        runtime = app.state.gen2
        try:
            before = inspection_version(runtime)
            result = inspect(runtime)
            if inspection_version(runtime) != before:
                raise ValueError("Edition Draft source changed during inspection")
            return result
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/edition-drafts/preview")
    async def preview_draft(request: Request):
        payload = await _body(request, DraftCommand)
        runtime = app.state.gen2
        try:
            check_position(request)
            before = inspection_version(runtime)
            result = preview(runtime, payload)
            if inspection_version(runtime) != before:
                raise ValueError("Edition Draft source changed during preview")
            return result
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/edition-drafts/execute", status_code=201)
    async def execute_draft(request: Request):
        payload = await _body(request, DraftCommit)
        runtime = app.state.gen2
        try:
            check_position(request)
            inspection_version(runtime)
            return runtime.execute(payload.model_dump(mode="json"))
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc
