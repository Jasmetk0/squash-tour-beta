"""Pure Finals sporting proposals from an already authenticated qualification.

This does not replace persisted authority checks or build the complete Saved
simulation component. Finals capture remains guarded by its SQL stores.
"""

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.format_authority import TournamentFormatAuthority
from beta_engine.domain.tournaments.topology_authority import (
    TournamentTopologyAuthorityBuilder,
)

# Reviewed #2084 test input only. PLATINUM 080 remains unsupported.
PLAN = "db6a815b8aea0c8e5d5e1e9f76a94b7f90c5d70e04bb90cd93cfeb5fc4880a8b"

# Same V1 format, distinct approved edition and direct-entry identities.
_SECOND_PLAN = "4d19be5977cdc639853a9648b78470db2a95a130d6a0499ab1db8f8492f8ae3e"


def _check_scope(qualification, plan):
    config, race, field_config, selected = qualification
    season = plan.planned_announcement().season_index
    pinned = {0: PLAN, 1: _SECOND_PLAN}
    if canonical_hash(plan.model_dump(mode="json")) != pinned.get(season):
        raise ValueError("Unreviewed FAX Finals plan")
    expected = config.run_id, config.branch_id, season
    if any((row.run_id, row.branch_id, row.target_season_index) != expected for row in qualification):
        raise ValueError("Foreign FAX Finals season, Run or Branch")
    if any(row.finals_event_id != plan.finals_event_id for row in (config, field_config, selected)):
        raise ValueError("Foreign FAX Finals Edition")
    if (config.cutoff_week.week != plan.cutoff_week or config.best_n != plan.race_best_n
            or config.eligible_categories != tuple(plan.eligible_categories)
            or config.calendar_content_fingerprint != field_config.calendar_content_fingerprint
            or field_config.participant_capacity != plan.capacity
            or field_config.direct_entry_event_ids != tuple(plan.direct_entry_event_ids)
            or field_config.race_snapshot_fingerprint != race.fingerprint):
        raise ValueError("FAX Finals authorities differ from the reviewed plan")


def check_draw_inputs(selected, race, field, inputs):
    entrants = tuple(p.player_id for p in selected.participants)
    if (inputs.direct_main_player_ids != entrants or inputs.main_seed_player_ids != entrants[:2]
            or inputs.entry_field_fingerprint != field.fingerprint
            or inputs.finals_participant_selection_fingerprint != selected.fingerprint
            or inputs.finals_race_snapshot_fingerprint != race.fingerprint
            or inputs.tournament_ranking_authority_fingerprint or inputs.ranking_snapshot_fingerprint
            or inputs.withdrawn_player_ids or inputs.qualification_seed_count or inputs.main_seed_count != 2):
        raise ValueError("Finals field, Race or seed mismatch")



def draw_seed(bootstrap_seed, plan):
    return int(canonical_hash([bootstrap_seed, plan.finals_event_id, "draw"])[:12], 16)


def stage_draw_models(qualification, bootstrap_seed, plan):
    """Propose the five sporting models, never persisted proof or approval."""
    _check_scope(qualification, plan)
    config, race, _, selected = qualification
    eid = plan.finals_event_id
    owner = dict(run_id=config.run_id, branch_id=config.branch_id, event_id=eid)
    field = TournamentEntryFieldResolver.build_from_finals_participant_selection(selection=selected)
    format_authority = TournamentFormatAuthority(
        **owner, target_season_index=config.target_season_index,
        configured_by_command_id="fax-format-" + eid,
        entry_field_fingerprint=field.fingerprint, format_kind=plan.format,
        group_configuration=None,
    )
    inputs = TournamentDrawInputAuthorityBuilder.build_finals_knockout(
        selection=selected, field=field, field_sequence=1,
        format_authority=format_authority, command_id="fax-input-" + eid,
        draw_seed=draw_seed(bootstrap_seed, plan), effective_state=None,
    )
    check_draw_inputs(selected, race, field, inputs)
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="fax-draw-" + eid)
    topology = TournamentTopologyAuthorityBuilder.build_knockout_reference(
        format_authority=format_authority, entry_field=field,
        draw_fingerprint=draw.fingerprint, command_id="fax-topology-" + eid,
        participant_order_player_ids=(),
    )
    return {
        "entry_fields": field,
        "format_authorities": format_authority,
        "draw_inputs": inputs,
        "draw_authorities": draw,
        "topology_authorities": topology,
    }
