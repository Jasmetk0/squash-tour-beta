"""Actual SQLite preparation of 1,000 generated v87 players; no sporting run."""

from contextlib import closing

import pytest

from beta_engine.application.saved_initial_world_component import (
    INITIAL_WORLD_COMPONENT_KEY,
    load_saved_initial_world,
)
from beta_engine.application.world_package_run_adapter import (
    WORLD_PLAYER_GENERATION_SCOPE,
    WORLD_PLAYER_IDENTITY_ENTITY_ID,
    WORLD_PLAYER_IDENTITY_ENTITY_KIND,
)
from beta_engine.domain.countries.models import Country
from beta_engine.domain.players.saved_week_state import _parse_lifecycle_json
from beta_engine.domain.run_packages import PackageEntity
from beta_engine.experiment_gen2 import fax_setup_population
from beta_engine.experiment_gen2.fax_neutral_setup import (
    audit_setup,
    create_neutral_setup,
    generate_reviewed_population,
    install_reviewed_packages,
)
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.infrastructure.world_config import PlayerIdentityConfig
from tests.experiment_gen2.test_fax_neutral_setup import (
    _admit,
    _assert_fresh_without_orm,
    _owner,
    _position,
)
from tests.experiment_gen2.test_fax_neutral_setup import (
    reviewed as reviewed_fixture,
)


def _population_source(reviewed):
    _, adapter = reviewed
    world = adapter.world_adapter.build_document.return_value
    country = Country(
        code="CZE",
        name="Generated test country",
        region="EUROPE",
        population=10_000_000,
        squash_popularity=3,
        squash_access=3,
        development_quality=3,
        competition_quality=3,
        elite_support=3,
        squash_tradition=3,
    )
    identity = PlayerIdentityConfig(
        given_names=["Test"],
        family_names=["Player"],
        play_styles=["balanced"],
        archetypes=["all_court"],
        growth_curves=["steady"],
    )
    adapter.world_adapter.build_document.return_value = world.model_copy(
        update={
            "entities": (
                world.entities[0].model_copy(
                    update={
                        "source_entity_id": country.code,
                        "scope": "countries",
                        "payload": country.model_dump(mode="json"),
                    }
                ),
                PackageEntity(
                    source_entity_id=WORLD_PLAYER_IDENTITY_ENTITY_ID,
                    entity_kind=WORLD_PLAYER_IDENTITY_ENTITY_KIND,
                    scope=WORLD_PLAYER_GENERATION_SCOPE,
                    payload=identity.model_dump(mode="json"),
                ),
            ),
        }
    )
    return reviewed


def test_v87_initial_world_is_separate_and_replays_without_stock_orm(
    tmp_path, monkeypatch
):
    reviewed = _population_source(reviewed_fixture.__wrapped__())
    request, _ = reviewed
    path = tmp_path / "population.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        with pytest.raises(G2ConflictError, match="requires the Installed Packages"):
            generate_reviewed_population(
                store, **scope, expected_head=_position(created)
            )
        source = _admit(store, created, reviewed)
        installed = install_reviewed_packages(
            store, **scope, expected_head=_position(source)
        )
        before = store.authenticated_lineage(**scope)
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            generate_reviewed_population(
                store, **scope, expected_head=_position(source)
            )
        saved = generate_reviewed_population(
            store, **scope, expected_head=_position(installed)
        )
        assert saved["steps"] == 3 and saved["phase"] == "v87_population_prepared"
        chain = store.authenticated_lineage(**scope)
        assert before == chain[1:]
        head = chain[0][2]
        package_header = before[0][2]
        assert set(head["components"]) == {
            *package_header["components"],
            INITIAL_WORLD_COMPONENT_KEY,
            "player_lifecycle",
        }
        assert head["tour_fingerprint"] is head["checkpoint_fingerprint"] is None
        assert (
            head["components"]["run_package_state"]
            == package_header["components"]["run_package_state"]
        )
        payload = {
            "run": {"run_calendar": saved["origin"]["time_frame"]},
            "content": {
                key: store.get_json(head["components"][key])
                for key in (INITIAL_WORLD_COMPONENT_KEY, "player_lifecycle")
            },
        }
        world = load_saved_initial_world(payload, **scope)
        (lifecycle,) = payload["content"]["player_lifecycle"]["states"]
        state = _parse_lifecycle_json(u_text(lifecycle))
        assert len(state.players) == len(world.players) == request.target_pool_size
        assert world.bootstrap_seed == request.seed
        assert world.initial_turn_pro.history_branch_id == scope["branch_id"]
        assert state.source_initial_world_fingerprint == world.fingerprint
        receipt = store.get_json(head["steps"][0])
        assert receipt["generation_review"]["expected_saved_head"] == installed["head"]
        assert receipt["generation_review"]["command_id"] == world.adopted_by_command_id
        assert list(store.db.execute("PRAGMA quick_check")) == [("ok",)]
        with monkeypatch.context() as no_foreign_runtime:
            no_foreign_runtime.setattr(
                fax_setup_population,
                "python_runtime",
                lambda: {
                    **receipt["python_runtime"],
                    "version": "0.0.0",
                },
            )
            no_foreign_runtime.setattr(
                fax_setup_population.RunCalendarInitialPoolPreviewService,
                "preview_snapshot",
                MockFail(),
            )
            with pytest.raises(G2IntegrityError, match="recorded Python runtime"):
                audit_setup(store, **scope)
    _assert_fresh_without_orm(path, scope, saved, timeout=30)


class MockFail:
    def __call__(self, *args, **kwargs):
        pytest.fail(
            "A foreign Python runtime must be rejected before population generation"
        )
