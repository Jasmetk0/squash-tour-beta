"""Admin player attributes pinned to a reachable, immutable Saved Revision."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.application.saved_player_sporting_history import (
    HistoricalSavedPlayerSportingProfile,
    read_saved_player_sporting_history,
)
from beta_engine.infrastructure.db.repositories import SavedRevisionHistoryNotFoundError


router = APIRouter(
    prefix="/admin/runs/{run_id}/branches/{branch_id}",
    tags=["admin-saved-player-sporting"],
)


@router.get(
    "/saved-revisions/{revision_id}/player-profiles/{player_id}/attributes",
    response_model=HistoricalSavedPlayerSportingProfile,
)
def get_historical_saved_player_sporting_profile(
    run_id: str,
    branch_id: str,
    revision_id: Annotated[str, Path(min_length=1, max_length=128)],
    player_id: Annotated[str, Path(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")],
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
) -> HistoricalSavedPlayerSportingProfile:
    try:
        return read_saved_player_sporting_history(
            runtime.repository, run_id=run_id, branch_id=branch_id,
            revision_id=revision_id, player_id=player_id,
        )
    except SavedRevisionHistoryNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "saved_player_sporting_profile_unavailable", "message": str(exc)},
        ) from exc
