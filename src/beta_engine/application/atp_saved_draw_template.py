"""Compare an authenticated initial ATP Draw with the universal format and Q seeding.

Only the complete v3/v12 input from a scheduled plan provides the seed order
and allocation. A source profile alone cannot supply either.
"""
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef,
    KnockoutTemplateProjection,
    OrdinaryKnockoutTemplate,
    project_full_field_qualification_seed_plan,
    project_ordinary_knockout_template,
)
from beta_engine.domain.tournaments.scheduled_knockout_feeders import ScheduledKnockoutFeederPlan


def _check_seeds(plan: ScheduledKnockoutFeederPlan, shape: KnockoutTemplateProjection) -> None:
    inputs = plan.draw_input
    q = project_full_field_qualification_seed_plan(
        template=shape.template, edition=shape.edition,
        ranked_qualification_player_ids=inputs.qualification_player_ids, draw_seed=inputs.draw_seed,
    )
    actual = [
        (section, slot.slot_index, slot.seed_number, slot.player_id)
        for section, bracket in enumerate(plan.draw.qualification_brackets, 1)
        for slot in bracket.slots if slot.seed_number is not None
    ]
    expected = [(s.section_ordinal, s.slot_index, s.seed_number, s.player_id) for s in q.placements]
    main = sorted((s.seed_number, s.player_id) for s in plan.draw.main.slots if s.seed_number is not None)
    if (len(actual) != inputs.qualification_seed_count or sorted(actual) != sorted(expected)
            or inputs.qualification_seed_player_ids != inputs.qualification_player_ids[:q.seed_count]
            or main != list(enumerate(inputs.main_seed_player_ids, 1))):
        raise ValueError("Initial ATP seed positions differ from the Saved Draw Input")


def compare_initial_draw_template(plan: ScheduledKnockoutFeederPlan) -> KnockoutTemplateProjection:
    """Read-only binding for an exact initial field. No registration or execution."""
    plan = ScheduledKnockoutFeederPlan.model_validate_json(plan.model_dump_json())
    inputs, source, draw = plan.draw_input, plan.profile, plan.draw
    sections = draw.qualification_brackets
    geometry = {
        "main_entrants": source.main_entrants,
        "direct_main_entrants": len(inputs.direct_main_player_ids),
        "main_wild_cards": len(inputs.wild_card_player_ids),
        "other_main_reserved": 0,  # complete direct, WC and qualifier seats required by the plan
        "main_byes": source.byes,
        "qualification_sections": tuple(sum(s.entrant_kind == "player" for s in b.slots) for b in sections),
        "qualification_wild_cards": inputs.qualification_wild_card_slot_count,
        "main_seeds": inputs.main_seed_count,
        "qualification_seed_policy": "master-classic.v1",  # initial v3 and v12
        "qualification_seeds": inputs.qualification_seed_count,
    }
    template = OrdinaryKnockoutTemplate(template_id="saved-atp:initial:" + canonical_hash(geometry),
                                         revision=1, **geometry)
    ref = KnockoutTemplateEditionRef(edition_id=draw.event_id, template_id=template.template_id,
                                     template_revision=template.revision, template_fingerprint=template.fingerprint)
    shape = project_ordinary_knockout_template(template=template, edition=ref)
    if (shape.blockers or shape.initial_draw_input_schema != inputs.schema_version
            or shape.initial_entry_capacity != inputs.capacity
            or shape.main_master_seed_count != source.seeds_count
            or shape.qualification_master_seed_count != inputs.qualification_seed_count
            or shape.main_physical_capacity != draw.main.bracket_size
            or shape.qualification_physical_capacities != tuple(b.bracket_size for b in sections)
            or shape.qualification_byes != tuple(sum(s.entrant_kind == "bye" for s in b.slots) for b in sections)
            or shape.nominal_played_match_count != len(plan.topology.plans)):
        raise ValueError("Initial ATP template differs from the Saved Draw")
    _check_seeds(plan, shape)
    return shape
