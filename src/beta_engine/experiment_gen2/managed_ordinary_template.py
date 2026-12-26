"""One immutable synthetic ordinary template for managed Gen II admission."""
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.players.turn_pro_perception import default_self_perception_policy
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingEditionRef, EntryTimingTemplate,
)
from beta_engine.domain.tournaments.knockout_award_template import (
    KnockoutAwardEditionRef, KnockoutAwardTemplate, StageAward,
)
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRoundPosition, KnockoutRunSchedule,
)
from beta_engine.domain.tournaments.ordinary_edition_template import (
    OrdinaryEditionTemplateBinding, OrdinaryEditionTemplateComponents, ScheduledEditionInput,
)
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef, OrdinaryKnockoutTemplate,
)
from beta_engine.domain.tournaments.phase_rankings import PhaseRankingTemplate
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeEditionProfile, NativeTemplateInput, NativeTemplatePackage, compile_native_template_package,
)


def _components():
    return OrdinaryEditionTemplateComponents(
        format_template=OrdinaryKnockoutTemplate(
            template_id="operator:geometry", revision=1, main_entrants=6, direct_main_entrants=4,
            main_wild_cards=0, other_main_reserved=0, main_byes=2, qualification_sections=(4, 4),
            qualification_wild_cards=0, main_seeds=2, qualification_seed_policy="master-classic.v1",
            qualification_seeds=2,
        ),
        award_template=KnockoutAwardTemplate(
            template_id="operator:award", revision=1, award_rule="fixed-stage.v1", ranking_status="ranked",
            main_physical_capacity=8, qualification_section_physical_capacity=4,
            main_awards=tuple(StageAward(stage=stage, points=value) for stage, value in (
                ("champion", 100), ("finalist", 90), ("semifinal", 80), ("quarterfinal", 70),
            )),
            qualification_awards=(StageAward(stage="qualifier", points=20),
                                  StageAward(stage="round_2_loss", points=3),
                                  StageAward(stage="round_1_loss", points=3)),
        ),
        timing_template=EntryTimingTemplate(
            template_id="operator:entry", revision=2, announcement_before_play_weeks=7,
            first_operation_before_play_weeks=5, main_open_before_play_weeks=5, main_duration_weeks=2,
            qualification_duration_weeks=1, final_commitment_before_play_weeks=3, draw_before_play_weeks=1,
            ranking_reference_rule="separate-reference-proposal.v1",
            main_ranking_publication_before_play_weeks=4, qualification_ranking_publication_before_play_weeks=3,
        ),
    )


def _binding(parts, schedule):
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


def _rounds(clock, week, count):
    position = RunWeekPosition(calendar=clock, season_index=0, week=week)
    return tuple(KnockoutRoundPosition(week=position, slot=i) for i in range(1, count+1))


def selection(clock, edition_id):
    parts = _components()
    source = ScheduledEditionInput(
        edition_id=edition_id,
        schedule=KnockoutRunSchedule(calendar=clock, qualification=_rounds(clock, 9, 2), main=_rounds(clock, 10, 3)),
    )
    profile = NativeEditionProfile(
        name="Synthetic W52 split dates", seed=891, host_country="BOG", region="EUROPE",
        site_id="synthetic-site", decision_slots_per_week=2,
        tuning=EntryTuningConfig(baseline_bias=20, main_quality_target=0.0, qualification_quality_target=0.0),
        perception=default_self_perception_policy(),
    )
    policy = PhaseRankingTemplate(
        schema_version="phase_rankings.v1", template_id="operator:phase", revision=2,
        timing_template_fingerprint=parts.timing_template.fingerprint, main_seed_before_play_weeks=2,
        qualification_seed_before_play_weeks=1, promotion_order="qualification-list.v1",
        lucky_loser_reference="qualification_entry",
    )
    item = NativeTemplateInput(binding=_binding(parts, source.witness), components=parts,
                               source=source, profile=profile, phase_policy=policy)
    return NativeTemplatePackage(package_id="synthetic-managed-ordinary", revision=1,
                                 calendar=clock, editions=(item,))


def package(profile):
    return compile_native_template_package(selection(profile.clock, profile.edition_id))
