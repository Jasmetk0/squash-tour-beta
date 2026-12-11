"""Single-player Admin projection over an authenticated immutable Saved HEAD."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from beta_engine.domain.players.attribute_catalog import ATTRIBUTE_GROUPS
from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import COMPONENT_KEY
from beta_engine.infrastructure.db.calendar_standalone_match_state import (
    decode_prevalidated_calendar_sources,
)
from beta_engine.infrastructure.db.native_fork_runtime_state import (
    KEY as NATIVE_FORK_KEY, load_runtime,
)


class SavedPlayerAttributeGroup(BaseModel):
    name: str
    attributes: list[tuple[str, int]]


class SavedPlayerSportingValues(BaseModel):
    ovr: int
    potential_ovr: int
    current_form: int
    match_sharpness: int
    long_term_fatigue: int
    groups: list[SavedPlayerAttributeGroup]


class SavedPlayerSportingProfile(BaseModel):
    schema_version: Literal["saved_player_sporting_profile.v1"] = "saved_player_sporting_profile.v1"
    run_id: str
    branch_id: str
    saved_revision_id: str
    player_id: str
    sporting: SavedPlayerSportingValues | None = None


def _saved_checkpoint(repository, revision, proofs):
    content = revision.payload.get("content", {})
    if NATIVE_FORK_KEY in content:
        checkpoint = load_runtime(revision.payload)
        if (checkpoint.run_id, checkpoint.branch_id) != (revision.run_id, revision.branch_id):
            raise ValueError("Saved fork sporting state belongs to another Run/Branch")
    elif COMPONENT_KEY in content:
        # Keep the existing binding to this read's exact authenticated Saved bytes.
        # The decoder can reuse validation work and need not replay the live draft.
        with global_replay_projection_scope():
            _, checkpoint, _ = decode_prevalidated_calendar_sources(
                revision.payload, run_id=revision.run_id, branch_id=revision.branch_id,
                _global_value_proofs=proofs, _repository=repository,
            )
    else:
        return None
    return checkpoint



def project_saved_player_sporting_values(
    checkpoint, *, player_id: str,
) -> SavedPlayerSportingValues | None:
    if checkpoint is None:
        return None
    player = next((record for record in checkpoint.players if record.player_id == player_id), None)
    if player is None:
        return None
    values = dict(player.attributes)
    return SavedPlayerSportingValues(
        ovr=player.ovr,
        potential_ovr=player.potential_ovr,
        current_form=player.current_form,
        match_sharpness=player.match_sharpness,
        long_term_fatigue=player.long_term_fatigue,
        groups=[
            SavedPlayerAttributeGroup(name=group, attributes=[(name, values[name]) for name in names])
            for group, names in ATTRIBUTE_GROUPS.items()
        ],
    )


def resolve_saved_player_sporting_profile(repository, revision, *, player_id, proofs):
    """The caller must authenticate this exact revision through the Saved lineage gate."""
    checkpoint = _saved_checkpoint(repository, revision, proofs)
    return SavedPlayerSportingProfile(
        run_id=revision.run_id, branch_id=revision.branch_id,
        saved_revision_id=revision.revision_id, player_id=player_id,
        sporting=project_saved_player_sporting_values(checkpoint, player_id=player_id),
    )
