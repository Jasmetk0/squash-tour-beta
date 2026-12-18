"""Opt-in initial Finals Saved component proposal. Never installs authority."""

import hashlib
import json

from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsParticipantSelectionSnapshot,
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceSnapshot,
)
from beta_engine.experiment_gen2.fax_finals_draw_models import stage_draw_models


def _digest(value):
    # This is the existing SQL Saved simulation component encoding, including
    # ASCII escaping. It is not the package/domain canonical_hash encoder.
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _validate(qualification):
    types = (
        WorldTourFinalsRaceConfiguration,
        WorldTourFinalsRaceSnapshot,
        WorldTourFinalsParticipantSelectionConfiguration,
        WorldTourFinalsParticipantSelectionSnapshot,
    )
    for model, cls in zip(qualification, types, strict=True):
        if (
            type(model) is not cls
            or cls.model_validate_json(model.model_dump_json()) != model
        ):
            raise ValueError(
                "Unsupported Finals qualification or altered input encoding"
            )
    config, race, selection, selected = qualification
    attrs = (
        "run_id",
        "branch_id",
        "target_season_index",
        "cutoff_week",
        "cutoff_official_ranking_fingerprint",
        "eligibility_fingerprint",
        "policy_id",
        "best_n",
    )
    if any(getattr(race, k) != getattr(config, k) for k in attrs):
        raise ValueError("Finals Race snapshot does not match stored configuration")
    if (
        selected.configuration_fingerprint != selection.fingerprint
        or selected.race_snapshot_fingerprint != selection.race_snapshot_fingerprint
        or selected.finals_event_id != selection.finals_event_id
        or selected.participant_capacity != selection.participant_capacity
    ):
        raise ValueError(
            "Finals participant-selection snapshot does not match stored configuration"
        )


def _staged_row(model, command_id, request, **links):
    return dict(
        run_id=model.run_id,
        branch_id=model.branch_id,
        event_id=model.event_id,
        command_id=command_id,
        request_fingerprint=_digest(request),
        payload_json=model.model_dump_json(),
        **links,
    )


def propose_saved_initial_finals_component(qualification, bootstrap_seed, plan):
    """Propose the pinned, initial-only Finals component from verified inputs.

    This does not read or authenticate an existing live or Saved Run. The
    original SQL writer stays authoritative; replacement/late scopes must not
    use this layout. Callers must independently establish source authority.
    """
    _validate(qualification)
    config, race, selection, selected = qualification
    proposal = stage_draw_models(qualification, bootstrap_seed, plan)
    field = proposal["entry_fields"]
    format_model = proposal["format_authorities"]
    inputs = proposal["draw_inputs"]
    draw = proposal["draw_authorities"]
    topology = proposal["topology_authorities"]
    eid = plan.finals_event_id
    owner = dict(
        run_id=config.run_id,
        branch_id=config.branch_id,
        target_season_index=config.target_season_index,
    )
    body = {
        "slots": [],
        "groups": [],
        "commands": [],
        "authorities": [],
        "schedules": [],
        "entry_fields": [
            _staged_row(
                field,
                "fax-field-" + eid,
                {
                    "mode": "initial_finals_participant_selection",
                    **owner,
                    "event_id": eid,
                    "selection_fingerprint": selected.fingerprint,
                },
                sequence=1,
                field_fingerprint=field.fingerprint,
                predecessor_fingerprint=field.base_field_fingerprint,
                ranking_authority_fingerprint=field.source_authority_fingerprint,
                applications_fingerprint=field.applications_fingerprint,
                applications_json="[]",
            )
        ],
        "format_authorities": [
            _staged_row(
                format_model,
                "fax-format-" + eid,
                {
                    "field_fingerprint": field.fingerprint,
                    "target_season_index": config.target_season_index,
                    "format_kind": format_model.format_kind,
                    "group_count": None,
                    "group_size": None,
                    "seeded_slots_per_group": 0,
                    "group_seed_placements": [],
                    "match_best_of_override": None,
                    "advancing_per_group": 0,
                    "knockout_crossings": [],
                    "group_rules_policy_fingerprint": None,
                },
                authority_fingerprint=format_model.fingerprint,
                entry_field_fingerprint=field.fingerprint,
                group_rules_policy_fingerprint=None,
            )
        ],
        "topology_authorities": [
            _staged_row(
                topology,
                "fax-topology-" + eid,
                {
                    "format_authority_fingerprint": format_model.fingerprint,
                    "entry_field_fingerprint": field.fingerprint,
                    "format_kind": format_model.format_kind,
                    "topology_seed": topology.topology_seed,
                    "knockout_draw_fingerprint": topology.knockout_draw_fingerprint,
                },
                authority_fingerprint=topology.fingerprint,
                format_authority_fingerprint=format_model.fingerprint,
                entry_field_fingerprint=field.fingerprint,
            )
        ],
        "finals_race_configurations": [
            dict(
                **owner,
                configuration_fingerprint=config.fingerprint,
                adopted_by_command_id=config.adopted_by_command_id,
                payload_json=config.model_dump_json(),
            )
        ],
        "finals_race_snapshots": [
            dict(
                **owner,
                snapshot_fingerprint=race.fingerprint,
                configuration_fingerprint=config.fingerprint,
                input_fingerprint=race.input_fingerprint,
                cutoff_week_ordinal=race.cutoff_week.ordinal,
                payload_json=race.model_dump_json(),
            )
        ],
        "finals_participant_configurations": [
            dict(
                **owner,
                configuration_fingerprint=selection.fingerprint,
                race_snapshot_fingerprint=selection.race_snapshot_fingerprint,
                adopted_by_command_id=selection.adopted_by_command_id,
                payload_json=selection.model_dump_json(),
            )
        ],
        "finals_participant_snapshots": [
            dict(
                **owner,
                snapshot_fingerprint=selected.fingerprint,
                configuration_fingerprint=selected.configuration_fingerprint,
                race_snapshot_fingerprint=selected.race_snapshot_fingerprint,
                payload_json=selected.model_dump_json(),
            )
        ],
        "draw_inputs": [
            _staged_row(
                inputs,
                "fax-input-" + eid,
                {
                    "source_kind": inputs.source_kind,
                    "finals_participant_selection_fingerprint": selected.fingerprint,
                    "finals_race_snapshot_fingerprint": selected.race_snapshot_fingerprint,
                    "tournament_format_authority_fingerprint": format_model.fingerprint,
                    "entry_field_fingerprint": field.fingerprint,
                    "field_sequence": 1,
                    "draw_seed": inputs.draw_seed,
                    "main_seed_count": inputs.main_seed_count,
                    "qualification_seed_count": 0,
                    "bye_slots": inputs.capacity.bye_slots,
                },
                authority_fingerprint=inputs.fingerprint,
                ranking_authority_fingerprint=inputs.source_authority_fingerprint,
                entry_field_fingerprint=field.fingerprint,
                field_sequence=1,
            )
        ],
        "draw_authorities": [
            _staged_row(
                draw,
                "fax-draw-" + eid,
                {
                    "draw_input_fingerprint": inputs.fingerprint,
                },
                authority_fingerprint=draw.fingerprint,
                draw_input_fingerprint=inputs.fingerprint,
            )
        ],
    }
    return {"fingerprint": _digest(body), **body}
