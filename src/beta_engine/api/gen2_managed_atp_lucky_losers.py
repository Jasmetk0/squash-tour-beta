"""Managed-only Admin endpoints for the synthetic W1 LL window."""

from fastapi import HTTPException, Query, Request
from pydantic import ValidationError

from beta_engine.api.tour_contract import conflict
from beta_engine.experiment_gen2 import managed_atp_lucky_losers as seats


def _context(app):
    local_id = getattr(app.state, "managed_run_id", None)
    if not local_id:
        raise HTTPException(404)
    return getattr(app.state, "imported_w52", None), local_id


async def _body(request, schema):
    raw = await request.body()
    try:
        return schema.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(422, "Invalid ATP Lucky Loser review") from exc


def _error(exc):
    # Do not echo raw package inputs or validation errors into Admin.
    if isinstance(exc, ValueError) and str(exc).startswith("LL_") and str(exc).isidentifier():
        return conflict(exc)
    return conflict("Check the current Saved ATP draw, qualification results and offer responses")


def mount(app, prefix, consistent_read, check_position):
    path = prefix + "/atp-lucky-losers"

    @app.get(path)
    async def options(expected_revision_id: str = Query(min_length=1, max_length=128)):
        context = _context(app)
        try:
            return consistent_read(app.state.gen2, lambda rt: seats.options(rt, *context, expected_revision_id))
        except (KeyError, ValueError, TypeError) as exc:
            raise _error(exc) from exc

    @app.post(path + "/preview")
    async def preview(request: Request):
        context = _context(app)
        offers = await _body(request, seats.Offers)
        try:
            check_position(request)
            return consistent_read(app.state.gen2, lambda rt: seats.preview(rt, *context, offers))
        except (KeyError, ValueError, TypeError) as exc:
            raise _error(exc) from exc

    @app.post(path + "/execute", status_code=201)
    async def execute(request: Request):
        context = _context(app)
        confirmation = await _body(request, seats.Confirmation)
        try:
            check_position(request)
            return seats.execute(app.state.gen2, *context, confirmation, app.state.edition_history)
        except (KeyError, ValueError, TypeError) as exc:
            raise _error(exc) from exc
