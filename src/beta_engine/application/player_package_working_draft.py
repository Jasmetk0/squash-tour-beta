"""Authenticate only the authored Player match change inside existing Save."""
from __future__ import annotations

import json

from sqlalchemy import select

from beta_engine.domain.players.player_package_match import (
    PlayerPackageStandaloneMatch, verify_player_package_match,
)
from beta_engine.domain.players.player_package_runtime import PlayerPackageInitialWorldState
from beta_engine.infrastructure.db.calendar_standalone_match_state import (
    COMPONENT_KEY, load_match_rows,
)
from beta_engine.infrastructure.db.initial_world_state import (
    get_initial_world, load_saved_initial_world,
)
from beta_engine.infrastructure.db.models import BranchWorkingDraftModel

PLAYER_MATCH_CHANGE_KIND = "player_package_standalone_match"


def pending_player_package_match_fingerprint(
    session, *, run_id, branch_id, saved_revision, changes=None,
):
    if changes is None:
        draft = session.scalar(select(BranchWorkingDraftModel).where(
            BranchWorkingDraftModel.run_id == run_id,
            BranchWorkingDraftModel.branch_id == branch_id,
        ))
        if draft is None:
            raise ValueError("Player match Working Draft is missing")
        changes = json.loads(draft.changes_json)
    markers = [change for change in changes
               if isinstance(change, dict) and change.get("kind") == PLAYER_MATCH_CHANGE_KIND]
    if not markers:
        return None
    if len(markers) != 1 or set(markers[0]) != {"kind", "fingerprint"}:
        raise ValueError("Player match Working Draft marker is invalid")
    if saved_revision.payload_schema_version != "run_saved_revision_v1":
        raise ValueError("Player match Working Draft requires its ordinary Saved root")
    world = get_initial_world(session, run_id=run_id, branch_id=branch_id)
    saved_world = load_saved_initial_world(
        saved_revision.payload, run_id=run_id, branch_id=branch_id,
    )
    if not isinstance(world, PlayerPackageInitialWorldState) or not isinstance(
        saved_world, PlayerPackageInitialWorldState
    ) or world.fingerprint != saved_world.fingerprint:
        raise ValueError("Player match population differs from its Saved source")
    matches = load_match_rows(session, run_id=run_id, branch_id=branch_id)
    if len(matches) != 1 or not isinstance(matches[0], PlayerPackageStandaloneMatch):
        raise ValueError("Player match Working Draft requires one authored match")
    match = matches[0]
    if match.fingerprint != markers[0]["fingerprint"] or match.source_saved_head != saved_revision.revision_id:
        raise ValueError("Player match Working Draft fingerprint or Saved head differs")
    verify_player_package_match(world, match, replay=False)
    saved_component = saved_revision.payload.get("content", {}).get(COMPONENT_KEY)
    if saved_component is not None:
        raise ValueError("Player match Working Draft cannot replace a Saved match")
    return match.fingerprint
