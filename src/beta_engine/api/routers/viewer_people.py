"""Read-only canonical Viewer players and countries boundaries."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.application.viewer_people_read_model import (
    ViewerPlayers,
    ViewerPublicCountries,
    ViewerPublicPlayers,
    project_public_countries,
    project_public_players,
    resolve_viewer_players,
)
from beta_engine.infrastructure.db import (
    ViewerOfficialRunContextConflictError,
    ViewerOfficialRunContextNotFoundError,
)
from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.player_sporting_state import load_saved_sporting
from beta_engine.infrastructure.db.run_prospect_source_state import (
    load_saved_run_prospect_source,
)


router = APIRouter(tags=["viewer-people"])


class _ViewerRevisionMoved(ViewerOfficialRunContextConflictError):
    """The explicitly requested Public Saved revision is no longer selected."""


def _people_unavailable(status_code: int, code: str, message: str) -> HTTPException:
    # Storage validation errors can print the invalid Saved field value.
    # This Public API exposes stable diagnostics, never exception contents.
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _resolve_people(
    *,
    product_run_id: str,
    runtime: ApiRuntime,
    expected_saved_revision_id: str | None = None,
) -> ViewerPlayers:
    snapshot = runtime.repository.get_viewer_saved_revision_snapshot(
        product_run_id=product_run_id
    )
    if (
        expected_saved_revision_id is not None
        and snapshot.revision.revision_id != expected_saved_revision_id
    ):
        raise _ViewerRevisionMoved
    branch_id = snapshot.context.official_branch_id
    payload = snapshot.revision.payload
    return resolve_viewer_players(
        initial_world=load_saved_initial_world(
            payload,
            run_id=product_run_id,
            branch_id=branch_id,
        ),
        lifecycle_states=load_saved_lifecycle(
            payload,
            run_id=product_run_id,
            branch_id=branch_id,
        ),
        sporting_states=load_saved_sporting(
            payload,
            run_id=product_run_id,
            branch_id=branch_id,
        ),
        prospect_source=load_saved_run_prospect_source(
            payload,
            run_id=product_run_id,
        ),
        run_id=product_run_id,
        branch_id=branch_id,
    )


def _viewer_players_response(
    product_run_id: str,
    runtime: ApiRuntime,
    *,
    expected_saved_revision_id: str | None = None,
) -> ViewerPlayers:
    try:
        return _resolve_people(
            product_run_id=product_run_id,
            runtime=runtime,
            expected_saved_revision_id=expected_saved_revision_id,
        )
    except _ViewerRevisionMoved as exc:
        raise _people_unavailable(
            status.HTTP_409_CONFLICT,
            "viewer_players_unavailable",
            "Saved Viewer Branch revision changed; refresh the Viewer context",
        ) from exc
    except (ViewerOfficialRunContextNotFoundError, KeyError) as exc:
        raise _people_unavailable(
            status.HTTP_404_NOT_FOUND, "viewer_players_unavailable",
            "Saved Viewer players are unavailable",
        ) from exc
    except (ViewerOfficialRunContextConflictError, TypeError, ValueError) as exc:
        raise _people_unavailable(
            status.HTTP_409_CONFLICT, "viewer_players_unavailable",
            "Saved Viewer players could not be verified",
        ) from exc


@router.get(
    "/viewer/runs/{product_run_id:path}/players",
    response_model=ViewerPublicPlayers,
)
def get_viewer_players(
    product_run_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
) -> ViewerPublicPlayers:
    return project_public_players(_viewer_players_response(product_run_id, runtime))


@router.get(
    "/viewer/runs/{product_run_id:path}/public-comparison-players",
    response_model=ViewerPublicPlayers,
)
def get_viewer_public_comparison_players(
    product_run_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    expected_saved_revision_id: Annotated[str, Query(min_length=1, max_length=256)],
) -> ViewerPublicPlayers:
    """Read the exact requested Viewer Saved revision through a Public allowlist."""
    # A separate endpoint makes an older server fail closed with 404, rather
    # than treating an ignored query parameter as proof of revision binding.
    return project_public_players(
        _viewer_players_response(
            product_run_id, runtime, expected_saved_revision_id=expected_saved_revision_id
        )
    )


@router.get(
    "/viewer/runs/{product_run_id:path}/countries",
    response_model=ViewerPublicCountries,
)
def get_viewer_countries(
    product_run_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
) -> ViewerPublicCountries:
    try:
        return project_public_countries(
            _resolve_people(product_run_id=product_run_id, runtime=runtime)
        )
    except (ViewerOfficialRunContextNotFoundError, KeyError) as exc:
        raise _people_unavailable(
            status.HTTP_404_NOT_FOUND, "viewer_countries_unavailable",
            "Saved Viewer countries are unavailable",
        ) from exc
    except (ViewerOfficialRunContextConflictError, TypeError, ValueError) as exc:
        raise _people_unavailable(
            status.HTTP_409_CONFLICT, "viewer_countries_unavailable",
            "Saved Viewer countries could not be verified",
        ) from exc
