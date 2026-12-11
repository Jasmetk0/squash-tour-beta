"""Admin attributes from the selected Branch's authenticated Saved HEAD."""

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


def _requested_branch(session, run_id, branch_id, expected_saved_head):
    branch = session.get(RunBranchModel, branch_id)
    if branch is None or branch.run_id != run_id:
        raise HTTPException(status_code=404, detail="Product Run / Branch was not found")
    if branch.saved_head_revision_id != expected_saved_head:
        raise ValueError("Selected Saved HEAD changed")
    return branch


def _read_sporting_profile(repository, run_id, branch_id, player_id, expected_saved_head):
    with repository._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN"))
        branch = _requested_branch(session, run_id, branch_id, expected_saved_head)
        proofs = {}
        state = repository._validated_branch_revision_state_in_session(
            session=session, branch=branch, sporting_component_proofs=proofs,
        )
        revision = state.saved_revision
        if (revision.run_id, revision.branch_id, revision.revision_id) != (
            run_id, branch_id, expected_saved_head,
        ):
            raise ValueError("Saved sporting profile belongs to another revision")
        return resolve_saved_player_sporting_profile(
            repository, revision, player_id=player_id, proofs=proofs,
        )


@router.get("/player-profiles/{player_id}/attributes", response_model=SavedPlayerSportingProfile)
def get_saved_player_sporting_profile(
    run_id: str,
    branch_id: str,
    player_id: Annotated[str, Path(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")],
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    expected_saved_head: Annotated[str, Query(min_length=1, max_length=128)],
) -> SavedPlayerSportingProfile:
    """Read the selected player's attributes from the requested current Saved HEAD."""
    try:
        return _read_sporting_profile(
            runtime.repository, run_id, branch_id, player_id, expected_saved_head,
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "saved_player_sporting_profile_unavailable", "message": str(exc)},
        ) from exc
