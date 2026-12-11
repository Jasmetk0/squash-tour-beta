"""Pure, versioned content adapter for a full one-standalone-match archive.

Only the original two manual players, their Week-1 bootstrap and one completed
match are supported. This module never executes the engine or accesses a DB.
Production isolated source/candidate validation and origin-proof comparison
remain required before any target write.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from beta_engine.domain.run_archive_copy_metadata_source import (
    EMPTY_ENTRY_COLLECTIONS, EMPTY_ENTRY_FINGERPRINT,
)
from beta_engine.domain.run_archive_copy_receipt import copy_standalone_command_receipt
from beta_engine.domain.run_archive_copy_standalone_players import (
    StandalonePlayers, read_standalone_players, remap_standalone_players,
    standalone_player_components,
)
from beta_engine.domain.run_archive_copy_standalone_records import (
    SIMULATION_KEY, SPORTING_KEYS, CommandRow, CopyOwners,
    Owner, canonical_equal, check_owner, model_value, read_model, require,
)
from beta_engine.domain.run_archive_copy_standalone_slots import (
    StandaloneSlot, read_standalone_slot, remap_standalone_slot, standalone_result,
)
from beta_engine.domain.run_branch_archive import decode, digest, encode

# Known optional families emitted by the current Saved projection. Their presence
# is retained exactly; this adapter gives no authority to nonempty auxiliary rows.
EMPTY_SIMULATION_FAMILIES = frozenset({
    "authorities", "schedules", "entry_fields", "group_rules_policies",
    "format_authorities", "topology_authorities", "group_match_schedules",
    "group_standings", "group_tie_resolutions", "hybrid_knockout_entrants",
    "hybrid_knockout_brackets", "hybrid_ranking_policies", "pure_groups_ranking_policies",
    "finals_race_configurations", "finals_race_snapshots", "finals_participant_configurations",
    "finals_participant_snapshots", "finals_effective_states", "finals_replacement_authorities",
    "wild_card_authorities", "draw_inputs", "draw_authorities", "draw_process_authorities",
    "draw_revisions", "week_tournament_locks",
})


@dataclass(frozen=True)
class StandaloneContent:
    players: StandalonePlayers
    slot: StandaloneSlot
    command: CommandRow
    simulation_body: dict


def _content(payload):
    require(isinstance(payload, dict) and isinstance(payload.get("content"), dict),
            "Standalone copy requires a Saved content object")
    content = payload["content"]
    require(not set(content) - SPORTING_KEYS - EMPTY_ENTRY_COLLECTIONS.keys(),
            "Standalone copy cannot remap unrelated or unknown component families")
    for key in set(content) & EMPTY_ENTRY_COLLECTIONS.keys():
        expected = {"fingerprint": EMPTY_ENTRY_FINGERPRINT, EMPTY_ENTRY_COLLECTIONS[key]: []}
        require(canonical_equal(content[key], expected),
                "Standalone copy supports only exact empty Entry projections")
    return content


def _simulation_body(component):
    require(isinstance(component, dict),
            "Standalone copy requires a simulation component object")
    required = {"fingerprint", "slots", "groups", "commands"}
    require(required <= set(component) and not set(component) - required - EMPTY_SIMULATION_FAMILIES,
            "Standalone copy has no schema for these simulation component fields")
    for key in set(component) & EMPTY_SIMULATION_FAMILIES:
        require(canonical_equal(component[key], []),
                f"Standalone copy does not remap nonempty {key}")
    body = {key: value for key, value in component.items() if key != "fingerprint"}
    require(digest(encode(body)) == component["fingerprint"],
            "Standalone simulation component fingerprint is inconsistent")
    return body


def _source_command(component, owner, players, slot):
    commands = component["commands"]
    require(isinstance(commands, list) and len(commands) == 1,
            "Standalone copy requires exactly one original simulation command receipt")
    command = read_model(CommandRow, commands[0])
    check_owner(command, owner)
    require(command.command_id == players.world.adopted_by_command_id,
            "Standalone receipt differs from the original InitialWorld adoption command")
    expected = standalone_result(owner, players, slot)
    require(canonical_equal(decode(command.result_json), expected),
            "Standalone receipt does not witness its actual world, match and terminal state")
    return command


def _read_standalone(content, owner):
    require(SPORTING_KEYS <= set(content),
            "Standalone copy cannot fill missing sporting component dependencies")
    players = read_standalone_players(content, owner)
    component = content[SIMULATION_KEY]
    body = _simulation_body(component)
    slot = read_standalone_slot(component, players, owner)
    command = _source_command(component, owner, players, slot)
    return StandaloneContent(players, slot, command, body)


def validate_standalone_copy_content(payload, *, run_id, branch_id):
    """Validate full Saved payload content; metadata-only historical roots are valid."""
    content = _content(payload)
    if not set(content) & SPORTING_KEYS:
        return
    _read_standalone(content, Owner(run_id=run_id, branch_id=branch_id))


def _remapped_simulation(source, players, slot, target_owner):
    body = deepcopy(source.simulation_body)
    body["slots"] = [model_value(slot.row)]
    body["groups"] = [model_value(slot.group_row)]
    result = standalone_result(target_owner, players, slot)
    body["commands"] = [
        copy_standalone_command_receipt(model_value(source.command), result),
    ]
    return {"fingerprint": digest(encode(body)), **body}


def remap_standalone_copy_content(
    payload, *, source_run_id, source_branch_id, target_run_id, target_branch_id,
):
    """Return a new content dict, preserving metadata-only roots byte-equivalently."""
    content = _content(payload)
    if not set(content) & SPORTING_KEYS:
        return deepcopy(content)
    owners = CopyOwners(
        source=Owner(run_id=source_run_id, branch_id=source_branch_id),
        target=Owner(run_id=target_run_id, branch_id=target_branch_id),
    )
    source = _read_standalone(content, owners.source)
    players = remap_standalone_players(source.players, owners.target)
    slot = remap_standalone_slot(source.slot, players, owners.target)
    result = deepcopy(content)
    result.update(standalone_player_components(players))
    result[SIMULATION_KEY] = _remapped_simulation(source, players, slot, owners.target)
    return result
