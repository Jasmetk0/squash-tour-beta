"""Opt-in real frozen FAX population parity; uses the existing test-only awards."""

from beta_engine.application.calendar_initial_world import (
    build_calendar_initial_population,
    derive_calendar_bootstrap_lifecycle,
)
from beta_engine.application.fax_opening_population import _ReviewedCopyAdoption
from beta_engine.application.fax_opening_population_candidate import (
    build_reviewed_fax_opening_population,
)
from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
import pytest
from tests.api.test_fax_opening_competition import _prepared_pair


def test_pure_fax_opening_population_matches_real_saved_materializer(tmp_path, monkeypatch):
    captured = []
    actual = _ReviewedCopyAdoption._candidate

    def observe(self, *, run_id, branch_id, request):
        candidate, pool = actual(self, run_id=run_id, branch_id=branch_id, request=request)
        captured.append((candidate, pool, request))
        return candidate, pool

    monkeypatch.setattr(_ReviewedCopyAdoption, "_candidate", observe)
    with _prepared_pair(tmp_path) as (server, scope, _, health, _, __, ___):
        assert len(captured) == 2  # real Preview and locked Confirm
        (first, original_pool, original_request), (world, pool, request) = captured
        assert request == original_request and pool == original_pool and world == first
        run, branch = scope["run_id"], scope["branch_id"]
        legacy_kernel = build_calendar_initial_population(run, branch, request, pool, history_branch_id=branch)
        assert world == legacy_kernel and world.fingerprint == legacy_kernel.fingerprint
        assert world.initial_turn_pro and len(world.players) == 1000
        with pytest.raises(ValueError, match="reviewed owner"):
            build_reviewed_fax_opening_population(run, branch, request, pool, history_branch_id="wrong-owner")
        with pytest.raises(ValueError, match="reviewed owner"):
            changed = pool.model_copy(update={"calendar_saved_revision_id": "wrong-head"})
            build_reviewed_fax_opening_population(run, branch, request, changed, history_branch_id=branch)
        repo = server.app.state.runtime.repository
        saved = repo.get_branch_saved_revision(revision_id=health["saved_revision_id"])
        assert load_saved_initial_world(saved.payload, **scope) == world
        (lifecycle,) = load_saved_lifecycle(saved.payload, **scope)
        derived = derive_calendar_bootstrap_lifecycle(world)
        assert lifecycle.fingerprint == derived.fingerprint
