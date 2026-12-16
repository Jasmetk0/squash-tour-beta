"""Historically filtered native Tour publication from the Viewer Saved revision."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.application.calendar_tour_viewer_projection import (
    viewer_calendar_tour, viewer_season_summary, viewer_signed_records,
)
from beta_engine.infrastructure.db import (
    ViewerOfficialRunContextConflictError,
    ViewerOfficialRunContextNotFoundError,
)

router = APIRouter(tags=["viewer-calendar-tour"])


@router.get("/viewer/runs/{run_id}/calendar-tour/records")
def read_signed_career_records(
    run_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    as_of_season_index: int | None = Query(default=None, ge=0),
    from_season_index: int = Query(default=0, ge=0),
    country_code: str | None = Query(default=None),
    leaderboard_limit: int = Query(default=20, ge=1, le=100),
):
    from beta_engine.infrastructure.db.initial_world_state import (
        load_saved_initial_world,
    )

    try:
        snapshot = runtime.repository.get_viewer_saved_revision_snapshot(
            product_run_id=run_id,
        )
        payload = snapshot.revision.payload
        if snapshot.revision.payload_schema_version == "native_fork_saved_root.v2":
            state, world = _fork_publication(runtime.repository, snapshot.revision)
        else:
            state = snapshot.calendar_tour
            if state is None:
                raise ValueError("Signed career records need a Saved native Tour")
            world = load_saved_initial_world(
                payload, run_id=run_id, branch_id=state.branch_id,
            )
        return viewer_signed_records(
            state, world, saved_revision_id=snapshot.revision.revision_id,
            as_of_season_index=as_of_season_index,
            from_season_index=from_season_index, country_code=country_code,
            leaderboard_limit=leaderboard_limit,
        )
    except ViewerOfficialRunContextNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (KeyError, ValueError, TypeError, ViewerOfficialRunContextConflictError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/viewer/runs/{run_id}/calendar-tour/seasons/{season_index}")
def read_signed_season_summary(
    run_id: str,
    season_index: int,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    compare_to: int | None = Query(default=None, ge=0),
):
    from beta_engine.infrastructure.db.initial_world_state import (
        load_saved_initial_world,
    )

    try:
        snapshot = runtime.repository.get_viewer_saved_revision_snapshot(
            product_run_id=run_id,
        )
        payload = snapshot.revision.payload
        if snapshot.revision.payload_schema_version == "native_fork_saved_root.v2":
            state, world = _fork_publication(runtime.repository, snapshot.revision)
        else:
            state = snapshot.calendar_tour
            if state is None:
                raise ValueError("Saved native Tour publication is unavailable")
            world = load_saved_initial_world(
                payload, run_id=run_id, branch_id=state.branch_id,
            )
        return viewer_season_summary(
            state, world, saved_revision_id=snapshot.revision.revision_id,
            payload=payload, season_index=season_index, compare_to=compare_to,
        )
    except ViewerOfficialRunContextNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (KeyError, ValueError, TypeError, ViewerOfficialRunContextConflictError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/viewer/runs/{run_id}/calendar-tour")
def read_saved_tour(
    run_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    week_ordinal: int | None = Query(default=None, ge=0),
):
    try:
        snapshot = runtime.repository.get_viewer_saved_revision_snapshot(
            product_run_id=run_id
        )
        if snapshot.revision.payload_schema_version == "native_fork_saved_root.v2":
            state, _ = _fork_publication(runtime.repository, snapshot.revision)
        else:
            state = snapshot.calendar_tour
        if state is None:
            raise ValueError("Saved native Tour publication is unavailable")
        return viewer_calendar_tour(
            state, run_id=run_id, saved_revision_id=snapshot.revision.revision_id,
            week_ordinal=week_ordinal,
        )
    except ViewerOfficialRunContextNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, ViewerOfficialRunContextConflictError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def _fork_publication(repository, revision):
    from sqlalchemy import text

    from beta_engine.application.native_fork_publication import publication_inputs
    from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
    from beta_engine.infrastructure.db.native_fork_runtime_state import (
        native_read_proof_scope,
    )
    with repository._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN"))
        actual = repository._validated_saved_revision_in_session(session=session, model=session.get(BranchSavedRevisionModel, revision.revision_id))
        if actual.content_hash != revision.content_hash:
            raise ValueError("Viewer native Saved changed during publication")
        return publication_inputs(repository, session, actual)
