"""Pure owner rebinding for the recorded two-player Week-1 bootstrap."""
from __future__ import annotations

from dataclasses import dataclass

from beta_engine.domain.players.health import PlayerHealthWeekState, bootstrap_health_state
from beta_engine.domain.players.lifecycle import PlayerLifecycleWeekState
from beta_engine.domain.players.sporting import PlayerSportingWeekState
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.run_archive_copy_standalone_records import (
    HEALTH_KEY, LIFECYCLE_KEY, SPORTING_KEY, WORLD_KEY, ManualWorld,
    canonical_equal, check_owner, model_value, object_fields, read_model,
    replace_model, require,
)
from beta_engine.domain.run_branch_archive import digest, encode


@dataclass(frozen=True)
class StandalonePlayers:
    world: ManualWorld
    lifecycle: PlayerLifecycleWeekState
    health: PlayerHealthWeekState
    sporting: PlayerSportingWeekState

    @property
    def player_ids(self):
        return tuple(player.player_id for player in self.world.players)


def _read_world(component, owner):
    object_fields(component, {"fingerprint", "state"}, "InitialWorld")
    world = read_model(ManualWorld, component["state"])
    check_owner(world, owner)
    require(world.fingerprint == component["fingerprint"],
            "Standalone InitialWorld fingerprint differs from its stored body")
    ids = tuple(player.player_id for player in world.players)
    require(ids == tuple(sorted(set(ids))), "Standalone players must be distinct and canonical")
    for player in world.players:
        require(player.source_pool_player_id == player.player_id
                and player.bootstrap_seed == world.bootstrap_seed,
                "Standalone manual player source identity differs from its bootstrap")
        require(player.current_ability <= player.potential_ability + 4
                and player.hidden_career_traits.potential_ceiling >= player.potential_ability,
                "Standalone manual player ability is inconsistent")
    expected = digest(
        f"standalone-world-bootstrap|{world.source_fingerprint}|{world.bootstrap_seed}".encode()
    )
    require(world.bootstrap_fingerprint == expected,
            "Standalone InitialWorld bootstrap provenance is inconsistent")
    return world


def _read_state(component, model_type, owner):
    object_fields(component, {"fingerprint", "states"}, model_type.__name__)
    raw = component["states"]
    require(isinstance(raw, list) and len(raw) == 1,
            "Standalone copy supports exactly one bootstrap week per player component")
    state = read_model(model_type, raw[0])
    check_owner(state, owner)
    require(state.week.ordinal == 0 and state.predecessor_fingerprint is None,
            "Standalone copy does not remap progressed player weeks")
    require(digest(encode(raw)) == component["fingerprint"],
            "Standalone player component fingerprint is inconsistent")
    return state


def _read_sporting(component, owner):
    object_fields(component, {"fingerprint", "states", "contexts"}, "sporting component")
    require(canonical_equal(component["contexts"], []),
            "Standalone copy does not remap completed Week contexts")
    body = {"states": component["states"], "contexts": component["contexts"]}
    require(digest(encode(body)) == component["fingerprint"],
            "Standalone sporting component fingerprint is inconsistent")
    state_component = {
        "states": component["states"],
        "fingerprint": digest(encode(component["states"])),
    }
    return _read_state(state_component, PlayerSportingWeekState, owner)


def _validate_lifecycle(basis):
    world = basis.world
    for player, life in zip(world.players, basis.lifecycle.players, strict=True):
        provenance = encode({
            "player_id": player.player_id,
            "birth_year": player.birth_year,
            "birth_year_week": player.birth_year_week,
            "source": player.source_generation_fingerprint,
        }).decode()
        require((life.player_id, life.birth_year, life.birth_year_week, life.age)
                == (player.player_id, player.birth_year, player.birth_year_week,
                    player.age_years_at_season_start),
                "Standalone lifecycle differs from its historical manual players")
        require(life.status == "active" and life.tour_entry_week is not None
                and life.tour_entry_week.ordinal == 0,
                "Standalone lifecycle is not its original active bootstrap")
        require(life.origin == f"initial_world:{world.fingerprint}"
                and life.tie_break_provenance == provenance
                and life.tie_break_token == digest(provenance.encode()),
                "Standalone lifecycle bootstrap provenance is inconsistent")


def _validate_health(basis):
    expected = bootstrap_health_state(
        run_id=basis.world.run_id,
        branch_id=basis.world.branch_id,
        source_initial_world_fingerprint=basis.world.fingerprint,
        player_ids=basis.player_ids,
    )
    require(canonical_equal(model_value(basis.health), model_value(expected)),
            "Standalone copy supports its recorded fresh Health bootstrap only")


def _validate_sporting(basis):
    state = basis.sporting
    require(state.completed_context_fingerprint == "bootstrap:not-a-completed-week"
            and state.applied_development_policy_id is None
            and state.applied_development_policy_fingerprint is None,
            "Standalone sporting state is not its original bootstrap")
    policy = state.effective_development_policy.bootstrap_policy
    require(state.stage_provenance == f"{policy.policy_id}:{policy.provenance}",
            "Standalone sporting bootstrap provenance differs from its stored policy")
    expected = [model_value(derive_bootstrap_record(player, policy))
                for player in basis.world.players]
    require(canonical_equal([model_value(player) for player in state.players], expected),
            "Standalone sporting players differ from their owned manual bootstrap")


def read_standalone_players(content, owner):
    basis = StandalonePlayers(
        world=_read_world(content[WORLD_KEY], owner),
        lifecycle=_read_state(content[LIFECYCLE_KEY], PlayerLifecycleWeekState, owner),
        health=_read_state(content[HEALTH_KEY], PlayerHealthWeekState, owner),
        sporting=_read_sporting(content[SPORTING_KEY], owner),
    )
    for state in (basis.lifecycle, basis.health, basis.sporting):
        require(state.source_initial_world_fingerprint == basis.world.fingerprint,
                "Standalone player state references a foreign InitialWorld")
        require(tuple(player.player_id for player in state.players) == basis.player_ids,
                "Standalone player component has a different roster")
    _validate_lifecycle(basis)
    _validate_health(basis)
    _validate_sporting(basis)
    return basis


def remap_standalone_players(source, target_owner):
    world = replace_model(source.world, target_owner.updates)
    updates = {**target_owner.updates, "source_initial_world_fingerprint": world.fingerprint}
    players = tuple(replace_model(player, {"origin": f"initial_world:{world.fingerprint}"})
                    for player in source.lifecycle.players)
    return StandalonePlayers(
        world=world,
        lifecycle=replace_model(source.lifecycle, {**updates, "players": players}),
        health=replace_model(source.health, updates),
        sporting=replace_model(source.sporting, updates),
    )


def _states_component(state):
    states = [model_value(state)]
    return {"fingerprint": digest(encode(states)), "states": states}


def standalone_player_components(basis):
    sporting_body = {"states": [model_value(basis.sporting)], "contexts": []}
    return {
        WORLD_KEY: {"fingerprint": basis.world.fingerprint, "state": model_value(basis.world)},
        LIFECYCLE_KEY: _states_component(basis.lifecycle),
        HEALTH_KEY: _states_component(basis.health),
        SPORTING_KEY: {"fingerprint": digest(encode(sporting_body)), **sporting_body},
    }
