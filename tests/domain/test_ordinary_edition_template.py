"""Joint synthetic binding checks; no historical profile or persisted authority."""
from __future__ import annotations

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingEditionRef, EntryTimingTemplate,
)
from beta_engine.domain.tournaments.knockout_award_template import (
    KnockoutAwardEditionRef, KnockoutAwardTemplate, StageAward,
)
from beta_engine.domain.tournaments.ordinary_edition_template import (
    EditionScheduleWitness, OrdinaryEditionTemplateBinding,
    OrdinaryEditionTemplateComponents, OrdinaryEditionTemplateProjection,
    project_ordinary_edition_template,
)
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef, OrdinaryKnockoutTemplate,
)

pytestmark = pytest.mark.pr_critical

MAIN_STAGES = (
    "champion", "finalist", "semifinal", "quarterfinal",
    "round_of_16", "round_of_32", "round_of_64", "round_of_128",
)
# All values are invented for testing, not historical schedules or point tables.
SHAPES = (
    (28, 21, 3, 4, 4, 8, 4, 32, 4),
    (32, 25, 3, 4, 6, 8, 8, 32, 8),
    (128, 96, 8, 24, 8, 32, 48, 128, 8),
    (32, 32, 0, 0, 0, 8, 0, 32, 0),
    (32, 25, 3, 4, 16, 8, 8, 32, 16),
)


def format_template(shape=SHAPES[0], **changes):
    main, direct, wc, sections, q, ms, qs, physical, _ = shape
    values = dict(
        template_id="synthetic:geometry", revision=1,
        main_entrants=main, direct_main_entrants=direct, main_wild_cards=wc,
        other_main_reserved=0, main_byes=physical-main,
        qualification_sections=(q,)*sections, qualification_wild_cards=0,
        main_seeds=ms, qualification_seed_policy="master-classic.v1",
        qualification_seeds=qs,
    )
    values.update(changes)
    return OrdinaryKnockoutTemplate(**values)


def award_template(shape=SHAPES[0], *, ranked=True, distinct=False):
    main, q = shape[-2:]
    main_rows = tuple(StageAward(stage=stage, points=100-i*10)
                      for i, stage in enumerate(MAIN_STAGES[:main.bit_length()]))
    rounds = q.bit_length()-1 if q else 0
    q_rows = tuple(
        StageAward(stage=f"round_{n}_loss", points=n if distinct else 3)
        for n in range(rounds, 0, -1)
    )
    if q:
        q_rows = (StageAward(stage="qualifier", points=20), *q_rows)
    return KnockoutAwardTemplate(
        template_id="synthetic:award", revision=1, award_rule="fixed-stage.v1",
        ranking_status="ranked" if ranked else "unranked",
        main_physical_capacity=main, qualification_section_physical_capacity=q,
        main_awards=main_rows if ranked else (),
        qualification_awards=q_rows if ranked else (),
    )


def timing_template(**changes):
    values = dict(
        template_id="synthetic:entry", revision=1,
        announcement_before_play_weeks=8, first_operation_before_play_weeks=7,
        main_open_before_play_weeks=7, main_duration_weeks=2,
        qualification_duration_weeks=1, final_commitment_before_play_weeks=3,
        draw_before_play_weeks=1, ranking_reference_rule="single-main-close.v1",
        main_ranking_publication_before_play_weeks=None,
        qualification_ranking_publication_before_play_weeks=None,
    )
    values.update(changes)
    return EntryTimingTemplate(**values)


def witness(clock=None, *, season=0, week=20, edition_id="synthetic:edition-2090"):
    clock = clock or RunCalendar.earth_default(start_year=2090, season_count=2)
    first_play = RunWeekPosition(calendar=clock, season_index=season, week=week)
    return EditionScheduleWitness(
        edition_id=edition_id,
        schedule_fingerprint=canonical_hash({"synthetic": edition_id, "week": first_play.model_dump(mode="json")}),
        first_play=first_play,
    )


def components(shape=SHAPES[0], **changes):
    values = dict(format_template=format_template(shape), award_template=award_template(shape),
                  timing_template=timing_template())
    values.update(changes)
    return OrdinaryEditionTemplateComponents(**values)


def binding(parts, schedule):
    fmt, award, timing = parts.format_template, parts.award_template, parts.timing_template
    return OrdinaryEditionTemplateBinding(
        format_ref=KnockoutTemplateEditionRef(
            edition_id=schedule.edition_id, template_id=fmt.template_id,
            template_revision=fmt.revision, template_fingerprint=fmt.fingerprint,
        ),
        award_ref=KnockoutAwardEditionRef(
            edition_id=schedule.edition_id, format_fingerprint=fmt.fingerprint,
            award_template_id=award.template_id, award_template_revision=award.revision,
            award_template_fingerprint=award.fingerprint,
        ),
        timing_ref=EntryTimingEditionRef(
            edition_id=schedule.edition_id, schedule_fingerprint=schedule.schedule_fingerprint,
            template_id=timing.template_id, template_revision=timing.revision,
            template_fingerprint=timing.fingerprint,
        ),
        schedule=schedule,
    )


def project(parts=None, schedule=None, *, selected=None):
    parts = parts or components()
    schedule = schedule or witness()
    return project_ordinary_edition_template(
        binding=selected or binding(parts, schedule), components=parts, schedule=schedule,
    )


@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2090, season_count=2),
    RunCalendar.fax_default(start_year=2090, season_count=2),
], ids=["W52", "W61"])
@pytest.mark.parametrize("shape", SHAPES[:4], ids=["28", "32-padded", "128-q192", "32-no-q"])
def test_joint_projection_resolves_exact_geometry_points_and_schedule(shape, clock):
    parts = components(shape)
    schedule = witness(clock, season=1, week=3)
    p = project(parts, schedule)
    fmt, award, timing = p.format_projection, p.award_projection, p.timing_projection
    assert p.component_blockers == ()
    assert fmt.main_physical_capacity == shape[-2]
    assert fmt.qualification_physical_capacities == (shape[-1],)*shape[3]
    assert award.qualification_physical_capacities == fmt.qualification_physical_capacities
    assert award.edition.format_fingerprint == fmt.template.fingerprint
    assert award.canonical_point_distribution is not None
    assert timing.initial_timing is not None
    assert timing.initial_timing.main_open.season_index == 0
    assert timing.nominal_ordinals.draw == schedule.first_play.ordinal-1
    assert p.sporting_execution_ready is False


def test_identical_binding_replays_the_same_pure_projection():
    parts, schedule = components(), witness()
    selected = binding(parts, schedule)
    restored_binding = OrdinaryEditionTemplateBinding.model_validate_json(selected.model_dump_json())
    assert restored_binding.fingerprint == selected.fingerprint
    p = project(parts, schedule, selected=restored_binding)
    restored = OrdinaryEditionTemplateProjection.model_validate_json(p.model_dump_json())
    assert restored == p
    assert restored.fingerprint == p.fingerprint == project(parts, schedule).fingerprint


def test_reuse_template_revisions_across_editions_without_reusing_binding():
    parts = components()
    a = project(parts)
    b = project(parts, witness(edition_id="synthetic:edition-2091"))
    assert a.format_projection.template.fingerprint == b.format_projection.template.fingerprint
    assert a.award_projection.template.fingerprint == b.award_projection.template.fingerprint
    assert a.timing_projection.template.fingerprint == b.timing_projection.template.fingerprint
    assert a.binding.fingerprint != b.binding.fingerprint
    assert a.fingerprint != b.fingerprint


def test_each_component_blocker_survives_joint_projection():
    shape = SHAPES[4]
    parts = components(
        shape, format_template=format_template(shape, qualification_seed_policy="template-count.v1"),
        award_template=award_template(shape, distinct=True),
        timing_template=timing_template(
            ranking_reference_rule="separate-reference-proposal.v1",
            main_ranking_publication_before_play_weeks=6,
            qualification_ranking_publication_before_play_weeks=5,
        ),
    )
    p = project(parts, witness(week=3))
    assert p.component_blockers == (
        "format:Q_SEED_POLICY_RUNTIME_REQUIRED",
        "award:Q_STAGE_COLLISION",
        "timing:PRESTART_BINDING_REQUIRED",
        "timing:SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY",
    )
    assert p.format_projection.initial_entry_capacity is None
    assert p.award_projection.canonical_point_distribution is None
    assert p.timing_projection.initial_timing is None
    assert p.sporting_execution_ready is False


def test_unranked_stays_distinct_from_incompatible_award_projection():
    p = project(components(award_template=award_template(ranked=False)))
    assert p.component_blockers == ()
    assert p.award_projection.canonical_point_distribution == ()
    assert p.sporting_execution_ready is False


@pytest.mark.parametrize("ref_name", ["format_ref", "award_ref", "timing_ref"])
def test_cross_edition_component_rejected_even_after_unvalidated_copy(ref_name):
    parts, schedule = components(), witness()
    selected = binding(parts, schedule)
    foreign = getattr(selected, ref_name).model_copy(update={"edition_id": "synthetic:foreign"})
    with pytest.raises(ValueError, match="EDITION_COMPONENT_ID_MISMATCH"):
        project(parts, schedule, selected=selected.model_copy(update={ref_name: foreign}))


def test_award_format_hash_and_timing_schedule_hash_checked_jointly():
    parts, schedule = components(), witness()
    selected = binding(parts, schedule)
    wrong = canonical_hash("wrong")
    award = selected.award_ref.model_copy(update={"format_fingerprint": wrong})
    with pytest.raises(ValueError, match="EDITION_AWARD_FORMAT_MISMATCH"):
        project(parts, schedule, selected=selected.model_copy(update={"award_ref": award}))
    timing = selected.timing_ref.model_copy(update={"schedule_fingerprint": wrong})
    with pytest.raises(ValueError, match="EDITION_TIMING_SCHEDULE_MISMATCH"):
        project(parts, schedule, selected=selected.model_copy(update={"timing_ref": timing}))


@pytest.mark.parametrize("changes", [
    {"edition_id": "synthetic:foreign"},
    {"schedule_fingerprint": canonical_hash("wrong")},
    {"first_play": witness(week=21).first_play},
])
def test_actual_schedule_witness_must_match_exact_binding(changes):
    parts, schedule = components(), witness()
    selected = binding(parts, schedule)
    with pytest.raises(ValueError, match="EDITION_SCHEDULE_WITNESS_MISMATCH"):
        project(parts, schedule.model_copy(update=changes), selected=selected)


@pytest.mark.parametrize(("field", "message"), [
    ("format_template", "TEMPLATE_REVISION_MISMATCH"),
    ("award_template", "AWARD_BINDING_MISMATCH"),
    ("timing_template", "ENTRY_TIMING_BINDING_MISMATCH"),
])
def test_component_revision_change_requires_new_binding(field, message):
    parts, schedule = components(), witness()
    replacement = getattr(parts, field).model_copy(update={"revision": 2})
    with pytest.raises(ValueError, match=message):
        project(parts.model_copy(update={field: replacement}), schedule, selected=binding(parts, schedule))


def test_bound_awards_cannot_claim_same_format_digest_but_different_capacity():
    parts = components(award_template=award_template(SHAPES[1]))
    with pytest.raises(ValueError, match="AWARD_FORMAT_MISMATCH"):
        project(parts)


def test_different_physical_q_sections_fail_closed():
    # Nominal 3/5/4/4: physical 4/8/4/4, no single fixed-stage award shape.
    fmt = format_template(qualification_sections=(3,5,4,4))
    with pytest.raises(ValueError, match="AWARD_FORMAT_MISMATCH"):
        project(components(format_template=fmt))
