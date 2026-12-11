"""Player projection from one authenticated entry in a Branch's Saved lineage."""

import json

from sqlalchemy import text

from beta_engine.application.saved_player_sporting_profile import (
    SavedPlayerSportingProfile,
    project_saved_player_sporting_values,
)
from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope
from beta_engine.infrastructure.db.calendar_native_competition import replayed_global_checkpoint_value
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
    COMPONENT_KEY,
    decoded_checkpoint_body,
    parse_checkpoint_json,
)
from beta_engine.infrastructure.db.models import RunBranchModel
from beta_engine.infrastructure.db.native_fork_runtime_state import (
    KEY as NATIVE_FORK_KEY,
    load_runtime,
    native_read_proof_scope,
)
from beta_engine.infrastructure.db.repositories import SavedRevisionHistoryNotFoundError


class HistoricalSavedPlayerSportingProfile(SavedPlayerSportingProfile):
    revision_branch_id: str


def _reachable_revision(repository, session, *, run_id, branch_id, revision_id, proofs):
    branch = session.get(RunBranchModel, branch_id)
    if branch is None or branch.run_id != run_id:
        raise SavedRevisionHistoryNotFoundError("Product Run / Branch was not found")
    lineage = repository._validated_branch_revision_lineage_in_session(
        session=session, branch=branch, payload_revision_ids=frozenset({revision_id}),
        sporting_component_proofs=proofs,
    )
    revision = next((item for item in lineage if item.revision_id == revision_id), None)
    if revision is None:
        raise SavedRevisionHistoryNotFoundError("Saved Revision was not found in the selected Branch")
    return revision


def _decode_calendar_checkpoint(revision, component, proofs):
    if not isinstance(component, dict) or set(component) != {"state", "fingerprint"}:
        raise ValueError("Invalid Saved sporting checkpoint component")
    with global_replay_projection_scope():
        checkpoint = replayed_global_checkpoint_value(
            revision.payload, proofs, run_id=revision.run_id, branch_id=revision.branch_id,
        )
        if checkpoint is None:
            state = component["state"]
            if decoded_checkpoint_body(state):
                checkpoint = parse_checkpoint_json(None, _decoded=state, _json_decoded=True)
            else:
                checkpoint = parse_checkpoint_json(json.dumps(state))
        if (checkpoint.fingerprint, checkpoint.run_id, checkpoint.branch_id) != (
            component["fingerprint"], revision.run_id, revision.branch_id,
        ):
            raise ValueError("Saved sporting checkpoint differs from its revision owner")
        return checkpoint


def _historical_checkpoint(revision, proofs):
    # The lineage validator has authenticated this exact payload and its
    # source authority. Decode its own component under its original owner.
    content = revision.payload.get("content", {})
    if NATIVE_FORK_KEY in content:
        checkpoint = load_runtime(revision.payload)
        if (checkpoint.run_id, checkpoint.branch_id) != (revision.run_id, revision.branch_id):
            raise ValueError("Saved fork sporting state belongs to another Run/Branch")
        return checkpoint
    if COMPONENT_KEY in content:
        return _decode_calendar_checkpoint(revision, content[COMPONENT_KEY], proofs)
    return None


def read_saved_player_sporting_history(
    repository, *, run_id: str, branch_id: str, revision_id: str, player_id: str,
) -> HistoricalSavedPlayerSportingProfile:
    # Work in one SQLite snapshot. A shared ancestor keeps its source owner.
    with repository._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN"))
        proofs = {}
        revision = _reachable_revision(
            repository, session, run_id=run_id, branch_id=branch_id,
            revision_id=revision_id, proofs=proofs,
        )
        checkpoint = _historical_checkpoint(revision, proofs)
        return HistoricalSavedPlayerSportingProfile(
            run_id=run_id, branch_id=branch_id, revision_branch_id=revision.branch_id,
            saved_revision_id=revision.revision_id, player_id=player_id,
            sporting=project_saved_player_sporting_values(checkpoint, player_id=player_id),
        )
