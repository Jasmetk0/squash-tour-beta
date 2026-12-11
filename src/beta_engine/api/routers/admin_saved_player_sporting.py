"""Admin attributes from the selected Branch's authenticated Saved HEAD."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import text

from beta_engine.api.deps import ApiRuntime, get_runtime
from beta_engine.application.saved_player_sporting_profile import (
    SavedPlayerSportingProfile,
    resolve_saved_player_sporting_profile,
)
from beta_engine.infrastructure.db.models import RunBranchModel
from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope


router = APIRouter(
    prefix="/admin/runs/{run_id}/branches/{branch_id}",
    tags=["admin-saved-player-sporting"],
)


@dataclass(frozen=True, slots=True)
class _SavedPlayerSelection:
    run_id: str
    branch_id: str
    saved_head: str
    player_id: str


def _requested_branch(session, selection):
    branch = session.get(RunBranchModel, selection.branch_id)
    if branch is None or branch.run_id != selection.run_id:
        raise HTTPException(status_code=404, detail="Product Run / Branch was not found")
    if branch.saved_head_revision_id != selection.saved_head:
        raise ValueError("Selected Saved HEAD changed")
    return branch


def _read_sporting_profile(repository, selection):
    with repository._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN"))
        branch = _requested_branch(session, selection)
        proofs = {}
        state = repository._validated_branch_revision_state_in_session(
            session=session, branch=branch, sporting_component_proofs=proofs,
        )
        revision = state.saved_revision
        if (revision.run_id, revision.revision_id) != (selection.run_id, selection.saved_head):
            raise ValueError("Saved sporting profile belongs to another revision")
        # A shared HEAD is decoded in its original Branch and presented in the selected Branch.
        profile = resolve_saved_player_sporting_profile(
            repository, revision, player_id=selection.player_id, proofs=proofs,
        )
        return profile.model_copy(update={"branch_id": state.branch_id})


def _select_saved_player(
    run_id: str,
    branch_id: str,
    player_id: Annotated[str, Path(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")],
    expected_saved_head: Annotated[str, Query(min_length=1, max_length=128)],
) -> _SavedPlayerSelection:
    return _SavedPlayerSelection(
        run_id=run_id, branch_id=branch_id, saved_head=expected_saved_head, player_id=player_id,
    )


@router.get("/player-profiles/{player_id}/attributes", response_model=SavedPlayerSportingProfile)
def get_saved_player_sporting_profile(
    selection: Annotated[_SavedPlayerSelection, Depends(_select_saved_player)],
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
) -> SavedPlayerSportingProfile:
    """Read the selected player's attributes from the requested current Saved HEAD."""
    try:
        return _read_sporting_profile(runtime.repository, selection)
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "saved_player_sporting_profile_unavailable", "message": str(exc)},
        ) from exc
