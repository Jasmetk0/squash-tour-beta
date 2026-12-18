"""Opt-in real W1 signed root projection, without playing a season."""

import json
from copy import deepcopy

import pytest

from beta_engine.application.fax_native_opening_root import (
    verify_reviewed_opening_projection,
)
from beta_engine.application.saved_initial_world_component import (
    load_saved_initial_world,
)
from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
from beta_engine.domain.tournaments.saved_run_entry_decision_slots import (
    RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY,
)
from beta_engine.infrastructure.db.player_health_state import load_saved_health
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from tests.api.test_fax_native_opening import _save, _tour
from tests.api.test_fax_opening_competition import _prepared_pair


def test_pure_fax_opening_rederives_actual_reviewed_root_and_refuses_missing_entry_slots(tmp_path):
    with _prepared_pair(tmp_path) as (server, scope, _, health, stage, _, __):
        prior = health["saved_revision_id"]
        root_id = _save(_tour(server, scope), stage("native", prior))
        repo = server.app.state.runtime.repository
        _verify_saved_root(repo, scope, prior, root_id)


def _verify_saved_root(repo, scope, prior, root_id):
    assert repo.verify_branch_saved_revision_hash(revision_id=root_id)
    saved = repo.get_branch_saved_revision(revision_id=root_id)
    payload = saved.payload
    content = payload["content"]
    cp = FaxSportingRoot.model_validate_json(
        json.dumps(content["calendar_player_sporting_checkpoint"]["state"]),
    )
    tour = parse_tour_json(json.dumps(content["calendar_tour_authority"]["state"]))
    world = load_saved_initial_world(payload, **scope)
    packages = load_saved_run_package_state(payload, **scope)
    (life,) = load_saved_lifecycle(payload, **scope)
    (health,) = load_saved_health(payload, **scope)
    assert cp.source_saved_head == prior and len(cp.players) == 1000
    assert tour.opening_finals_race.eligible_result_count == 0
    assert not tour.editions
    verify_reviewed_opening_projection(tour, cp, world, packages, life, health, payload)
    broken = deepcopy(payload)
    del broken["content"][RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY]
    with pytest.raises(ValueError, match="original Saved Entry slots"):
        verify_reviewed_opening_projection(tour, cp, world, packages, life, health, broken)
    stale = cp.model_copy(update={"publication_fingerprint": "0"*64})
    with pytest.raises(ValueError, match="differs from its Saved W1 sources"):
        verify_reviewed_opening_projection(tour, stale, world, packages, life, health, payload)
    assert repo.get_branch_saved_revision(revision_id=root_id) == saved
