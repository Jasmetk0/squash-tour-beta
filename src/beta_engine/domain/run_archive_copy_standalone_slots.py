"""Typed owner and fingerprint remapping for one recorded standalone match.

The engine input, MatchResult and its rally/timeline/stamina logs stay unchanged.
Only declared Run/Branch owners and their dependent authority hashes are rebound.
"""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import Field

from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot
from beta_engine.domain.matches.models import MatchResult, MatchTerminationReason
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_archive_copy_standalone_records import (
    EVENT_ID, GROUP_ID, MATCH_ID, SLOT_ID, GroupRow, SlotRow,
    canonical_equal, check_owner, model_value, read_model, read_text_model,
    replace_model, require,
)
from beta_engine.domain.run_branch_archive import digest, encode
from beta_engine.domain.simulation_slots import (
    AuthoritativeMatchInput, CanonicalMatchInputProjectionPolicy,
    MatchSportingEffectsPolicy, PlayerMatchSportingEffect, PlayerSportingCheckpoint,
    SimulationSlotPlan, calculate_match_effects, project_player, projected_engine_player,
)


class GroupBody(FrozenInput):
    authoritative_input: AuthoritativeMatchInput
    result: MatchResult
    result_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    effects: tuple[PlayerMatchSportingEffect, PlayerMatchSportingEffect]
    effects_policy: MatchSportingEffectsPolicy


@dataclass(frozen=True)
class StandaloneSlot:
    row: SlotRow
    plan: SimulationSlotPlan
    start: PlayerSportingCheckpoint
    terminal: PlayerSportingCheckpoint
    group_row: GroupRow
    group: GroupBody


def _projection_policy():
    # Versioned compatibility policy actually used by standalone_match.v1.
    # Spell out its values so later defaults cannot reinterpret old copies.
    return CanonicalMatchInputProjectionPolicy(
        policy_id="canonical-57-to-legacy-match-engine.provisional.v1",
        source_min=0, source_max=200, engine_min=1, engine_max=99,
        form_modifier_divisor=400, sharpness_modifier_divisor=500,
        fatigue_modifier_divisor=300,
        provenance="Compatibility/calibration adapter for match_engine_v9; canonical 57-value input is retained",
    )


def _projection(record, profile, life, evidence):
    return project_player(
        record, source_sporting_fingerprint=evidence["slot_start"],
        policy=_projection_policy(),
        profile_source_fingerprint=profile.source_generation_fingerprint,
        profile_provenance=evidence["profile"],
        age=life.age, name=profile.name, nationality=profile.nationality,
        play_style=profile.play_style, archetype=profile.archetype,
        hidden_career_traits=profile.hidden_career_traits,
    )


def profile_provenance(world_fingerprint):
    return f"owned InitialWorld {world_fingerprint}; career-style evolution unsupported"


def slot_start_fingerprint(plan, basis):
    return digest(encode({
        "run_id": plan.run_id, "branch_id": plan.branch_id,
        "week": model_value(plan.week), "ordinal": plan.ordinal,
        "predecessor": None,
        "players": [model_value(player) for player in basis.sporting.players],
        "health_state_fingerprint": basis.health.fingerprint,
    }))


def group_command_fingerprint(group, plan):
    protected = group.authoritative_input
    engine = protected.engine_input
    return digest(encode({
        "scope": [protected.run_id, protected.branch_id, protected.week.ordinal,
                  protected.slot_id, protected.group_id, protected.match_id],
        "slot_start": protected.slot_start_fingerprint,
        "event_id": protected.event_id,
        "players": [player.player_id for player in protected.player_projections],
        "seed": engine.simulation_seed, "engine": engine.match_engine_version,
        "effective_match_format": model_value(engine.effective_match_format),
        "projection": protected.player_projections[0].projection_policy_fingerprint,
        "effects": group.effects_policy.fingerprint,
        "health_state": plan.health_state_fingerprint,
        "match_health": engine.effective_match_health.fingerprint,
    }))


def _validate_plan(slot, basis):
    plan = slot.plan
    require((plan.week.ordinal, plan.slot_id, plan.ordinal) == (0, SLOT_ID, 1),
            "Standalone copy supports only the original Week-1 slot")
    require(plan.group_ids == (GROUP_ID,) and len(plan.match_events) == 1
            and not plan.ordered_dependency_ids,
            "Standalone slot must have one independent match group")
    event = plan.match_events[0]
    require((event.event_id, event.match_id, event.group_id) == (EVENT_ID, MATCH_ID, GROUP_ID),
            "Standalone slot event identities are unsupported")
    require(event.direct_player_ids is not None
            and set(event.direct_player_ids) == set(basis.player_ids)
            and event.feeder_group_ids is None and event.participant_sources is None,
            "Standalone match must use its two original direct players")
    require(plan.health_state_fingerprint == basis.health.fingerprint
            and plan.fingerprint == slot.row.plan_fingerprint,
            "Standalone slot does not reference its actual frozen Health or plan")
    require(plan.provenance ==
            "Master §31.3 operation-scoped standalone match; slot is not a draw position",
            "Standalone copy has no schema for this slot provenance")


def _validate_start(slot, basis):
    start = slot.start
    require((start.week.ordinal, start.slot_id, start.slot_ordinal) == (0, SLOT_ID, 1),
            "Standalone opening checkpoint identity is inconsistent")
    require(start.opening_week_fingerprint == basis.sporting.fingerprint
            and start.predecessor_checkpoint_fingerprint is None
            and start.applied_effect_fingerprints == (),
            "Standalone opening checkpoint is not the frozen Week-1 state")
    require(canonical_equal([model_value(p) for p in start.players],
                            [model_value(p) for p in basis.sporting.players]),
            "Standalone slot players differ from their owned sporting state")
    expected = slot_start_fingerprint(slot.plan, basis)
    require(expected == start.slot_start_fingerprint == slot.row.slot_start_fingerprint
            == slot.plan.slot_start_fingerprint,
            "Standalone slot-start fingerprint is inconsistent")


def _validate_projections(slot, basis):
    profiles = {player.player_id: player for player in basis.world.players}
    life = {player.player_id: player for player in basis.lifecycle.players}
    sporting = {player.player_id: player for player in basis.sporting.players}
    evidence = {"slot_start": slot.plan.slot_start_fingerprint,
                "profile": profile_provenance(basis.world.fingerprint)}
    projections = slot.group.authoritative_input.player_projections
    require(tuple(p.player_id for p in projections) == slot.plan.match_events[0].direct_player_ids,
            "Standalone input participants differ from the frozen slot plan")
    for item in projections:
        expected = _projection(sporting[item.player_id], profiles[item.player_id],
                               life[item.player_id], evidence)
        require(canonical_equal(model_value(item), model_value(expected)),
                "Standalone canonical projection differs from its owned player sources")


def _validate_engine_input(slot, basis):
    protected = slot.group.authoritative_input
    engine = protected.engine_input
    require(engine.match_engine_version == "match_engine_v11",
            "Standalone copy does not yet support this recorded Match Engine version")
    profiles = {p.player_id: p for p in basis.health.players}
    a, b = protected.player_projections
    expected_health = EffectiveMatchHealthSnapshot.from_profiles(
        player_a=profiles[a.player_id], player_b=profiles[b.player_id],
    )
    require(engine.effective_match_health is not None
            and canonical_equal(model_value(engine.effective_match_health), model_value(expected_health)),
            "Standalone engine input does not preserve its frozen participant Health")
    for projection, participant in zip(protected.player_projections,
                                      (engine.context.player_a, engine.context.player_b), strict=True):
        expected_player = projected_engine_player(projection)
        require(canonical_equal(model_value(participant.player), model_value(expected_player)),
                "Standalone engine player differs from the canonical projection")
        require((participant.form_modifier, participant.sharpness_modifier, participant.fatigue_modifier)
                == (projection.form_modifier, projection.sharpness_modifier, projection.fatigue_modifier),
                "Standalone engine modifiers differ from the canonical projection")


def _validate_group(slot, basis):
    group, protected = slot.group, slot.group.authoritative_input
    require((protected.week.ordinal, protected.slot_id, protected.group_id,
             protected.event_id, protected.match_id) == (0, SLOT_ID, GROUP_ID, EVENT_ID, MATCH_ID),
            "Standalone authoritative input has a foreign event identity")
    require(protected.slot_start_fingerprint == slot.plan.slot_start_fingerprint
            and protected.fingerprint == slot.group_row.match_input_fingerprint,
            "Standalone input does not reference its actual frozen slot")
    require(group.result.termination_reason == MatchTerminationReason.COMPLETED
            and group.result.match_id == MATCH_ID,
            "Standalone copy supports one completed played match")
    expected = digest(encode({"input": protected.fingerprint, "result": model_value(group.result)}))
    require(expected == group.result_fingerprint == slot.group_row.result_fingerprint,
            "Standalone result fingerprint differs from its protected input and logs")
    _validate_projections(slot, basis)
    _validate_engine_input(slot, basis)
    expected_effects = calculate_match_effects(
        protected, group.result, result_fingerprint=expected, policy=group.effects_policy,
    )
    require(canonical_equal([model_value(e) for e in group.effects],
                            [model_value(e) for e in expected_effects]),
            "Standalone effects differ from the actual recorded match evidence")
    require(group_command_fingerprint(group, slot.plan) == slot.group_row.command_fingerprint,
            "Standalone group command fingerprint is inconsistent")


def _validate_terminal(slot):
    players = {player.player_id: player for player in slot.start.players}
    for effect in slot.group.effects:
        players[effect.player_id] = replace_model(players[effect.player_id], {
            "current_form": effect.form_after, "match_sharpness": effect.sharpness_after,
            "long_term_fatigue": effect.fatigue_after,
        })
    expected = replace_model(slot.start, {
        "applied_effect_fingerprints": tuple(sorted(e.fingerprint for e in slot.group.effects)),
        "players": tuple(players[player_id] for player_id in sorted(players)),
    })
    require(canonical_equal(model_value(slot.terminal), model_value(expected)),
            "Standalone terminal checkpoint does not follow its actual match effects")


def read_standalone_slot(component, basis, owner):
    require(isinstance(component["slots"], list) and len(component["slots"]) == 1
            and isinstance(component["groups"], list) and len(component["groups"]) == 1,
            "Standalone copy requires exactly one completed slot and match group")
    row = read_model(SlotRow, component["slots"][0])
    group_row = read_model(GroupRow, component["groups"][0])
    slot = StandaloneSlot(
        row=row, plan=read_text_model(SimulationSlotPlan, row.payload_json),
        start=read_text_model(PlayerSportingCheckpoint, row.slot_start_checkpoint_json),
        terminal=read_text_model(PlayerSportingCheckpoint, row.terminal_checkpoint_json),
        group_row=group_row, group=read_text_model(GroupBody, group_row.payload_json),
    )
    for record in (slot.row, slot.plan, slot.start, slot.terminal,
                   slot.group_row, slot.group.authoritative_input):
        check_owner(record, owner)
    _validate_plan(slot, basis)
    _validate_start(slot, basis)
    _validate_group(slot, basis)
    _validate_terminal(slot)
    return slot


def _remap_group(source, target_plan, target_basis):
    protected = source.authoritative_input
    updates = {"run_id": target_plan.run_id, "branch_id": target_plan.branch_id}
    projections = tuple(replace_model(player, {
        "source_sporting_fingerprint": target_plan.slot_start_fingerprint,
        "profile_provenance": profile_provenance(target_basis.world.fingerprint),
    }) for player in protected.player_projections)
    target_input = replace_model(protected, {
        **updates, "slot_start_fingerprint": target_plan.slot_start_fingerprint,
        "player_projections": projections,
    })
    result_fp = digest(encode({"input": target_input.fingerprint, "result": model_value(source.result)}))
    effects = tuple(replace_model(effect, {
        **updates, "pre_match_sporting_fingerprint": target_plan.slot_start_fingerprint,
        "match_input_fingerprint": target_input.fingerprint,
        "authoritative_result_fingerprint": result_fp,
    }) for effect in source.effects)
    return replace_model(source, {
        "authoritative_input": target_input, "result_fingerprint": result_fp, "effects": effects,
    })


def _remap_checkpoints(source, plan, basis):
    updates = {
        "run_id": plan.run_id, "branch_id": plan.branch_id,
        "opening_week_fingerprint": basis.sporting.fingerprint,
        "slot_start_fingerprint": plan.slot_start_fingerprint,
    }
    return replace_model(source.start, updates), replace_model(source.terminal, updates)


def remap_standalone_slot(source, target_basis, target_owner):
    owner = target_owner.updates
    plan = replace_model(source.plan, {
        **owner, "health_state_fingerprint": target_basis.health.fingerprint,
    })
    plan = replace_model(plan, {"slot_start_fingerprint": slot_start_fingerprint(plan, target_basis)})
    group = _remap_group(source.group, plan, target_basis)
    start, terminal = _remap_checkpoints(source, plan, target_basis)
    terminal = replace_model(terminal, {
        "applied_effect_fingerprints": tuple(sorted(e.fingerprint for e in group.effects)),
    })
    row = replace_model(source.row, {
        **owner, "plan_fingerprint": plan.fingerprint,
        "slot_start_fingerprint": plan.slot_start_fingerprint,
        "payload_json": plan.model_dump_json(),
        "slot_start_checkpoint_json": start.model_dump_json(),
        "terminal_checkpoint_json": terminal.model_dump_json(),
    })
    group_row = replace_model(source.group_row, {
        **owner, "command_fingerprint": group_command_fingerprint(group, plan),
        "match_input_fingerprint": group.authoritative_input.fingerprint,
        "result_fingerprint": group.result_fingerprint,
        "payload_json": encode(model_value(group)).decode(),
    })
    return StandaloneSlot(row, plan, start, terminal, group_row, group)


def standalone_result(owner, basis, slot):
    group = slot.group
    return {
        "schema_version": "standalone_match_state.v1",
        "run_id": owner.run_id, "branch_id": owner.branch_id, "workspace": None,
        "frozen_world_fingerprint": basis.world.fingerprint,
        "result": {
            "schema_version": "standalone_match_commit.v1",
            "event_id": EVENT_ID, "match_id": MATCH_ID,
            "winner_player_id": group.result.winner_player_id,
            "loser_player_id": group.result.loser_player_id,
            "sets_won": dict(group.result.sets_won),
            "result_fingerprint": group.result_fingerprint,
            "match_input_fingerprint": group.authoritative_input.fingerprint,
            "terminal_sporting_fingerprint": slot.terminal.fingerprint,
        },
        "status": "complete",
    }
