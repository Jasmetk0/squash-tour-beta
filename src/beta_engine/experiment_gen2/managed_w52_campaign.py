"""Pinned synthetic two-season W52 recipe for the local managed Admin."""
from functools import lru_cache

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.players.turn_pro_perception import default_self_perception_policy
from beta_engine.domain.tournaments.entry_timing_template import EntryTimingTemplate
from beta_engine.domain.tournaments.knockout_award_template import KnockoutAwardTemplate, StageAward
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRoundPosition, KnockoutRunSchedule
from beta_engine.domain.tournaments.ordinary_edition_template import (
    OrdinaryEditionTemplateComponents, ScheduledEditionInput,
)
from beta_engine.domain.tournaments.ordinary_knockout_template import OrdinaryKnockoutTemplate
from beta_engine.experiment_gen2.managed_ordinary_template import _binding
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.native_initial_wild_cards import ReviewedInitialWildCardFieldPositions
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeEditionProfile, NativeNominationReview, NativeTemplateInput, NativeTemplatePackage,
    compile_native_template_package,
)

SOURCE = "6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77"
CHRONOLOGICAL_SOURCE = "06338953e9ffcf1b40f263d6e1973e108953a22560e4224fcc9edf2e031696d4"
_STAGES = ("champion", "finalist", "semifinal", "quarterfinal",
           "round_of_16", "round_of_32", "round_of_64", "round_of_128")


def _geometry(sections):
    if sections == 2:
        return OrdinaryKnockoutTemplate(
            template_id="synthetic:geometry", revision=1,
            main_entrants=6, direct_main_entrants=4, main_wild_cards=0, other_main_reserved=0, main_byes=2,
            qualification_sections=(3, 3), qualification_wild_cards=0, main_seeds=2,
            qualification_seed_policy="master-classic.v1", qualification_seeds=2,
        )
    return OrdinaryKnockoutTemplate(
        template_id=f"synthetic:large-{sections}", revision=1,
        main_entrants=128, direct_main_entrants=120-sections, main_wild_cards=8, other_main_reserved=0,
        main_byes=0, qualification_sections=(8,)*sections, qualification_wild_cards=8, main_seeds=32,
        qualification_seed_policy="master-classic.v1", qualification_seeds=2*sections,
    )


def _awards(season, large):
    # Only large fields change champion points at the season boundary.
    changed = large and season == 1
    main = (111 if changed else 100, 90, 80, 70, 60, 50, 40, 30)
    losses = (1, 2, 3) if large else (3, 3)
    return KnockoutAwardTemplate(
        template_id="synthetic:large-awards" if large else "synthetic:award",
        revision=2 if changed else 1, award_rule="fixed-stage.v1", ranking_status="ranked",
        main_physical_capacity=128 if large else 8, qualification_section_physical_capacity=8 if large else 4,
        main_awards=tuple(StageAward(stage=stage, points=main[i])
                          for i, stage in enumerate(_STAGES[:8 if large else 4])),
        qualification_awards=(StageAward(stage="qualifier", points=20), *(
            StageAward(stage=f"round_{n}_loss", points=losses[n-1]) for n in range(len(losses), 0, -1)
        )),
    )


def _timing():
    return EntryTimingTemplate(
        template_id="synthetic:entry", revision=1,
        announcement_before_play_weeks=7, first_operation_before_play_weeks=5,
        main_open_before_play_weeks=5, main_duration_weeks=2, qualification_duration_weeks=1,
        final_commitment_before_play_weeks=3, draw_before_play_weeks=1,
        ranking_reference_rule="single-main-close.v1",
        main_ranking_publication_before_play_weeks=None, qualification_ranking_publication_before_play_weeks=None,
    )


def _schedule(clock, season, week, large):
    def rounds(at, count):
        position = RunWeekPosition(calendar=clock, season_index=season, week=at)
        return tuple(KnockoutRoundPosition(week=position, slot=i) for i in range(1, count+1))

    main = rounds(week+1, 7 if large else 3)
    if week == 50:
        main = main[:4] + rounds(52, 3)
    return KnockoutRunSchedule(calendar=clock, main=main, qualification=rounds(week, 3 if large else 2))


def _nominations(sections):
    def places(first, unavailable=()):
        return ReviewedInitialWildCardFieldPositions(
            nominees=(1, *range(first, first+7)), reserve_order=(first+7,),
            explicitly_unavailable=unavailable, operator_label="Synthetic fixture",
            audit_reason="Frozen application positions",
        )

    return NativeNominationReview(main=places(121-sections), qualification=places(sections*8-7, (1,)))


def _edition(start: RunWeekPosition, key, sections):
    season = start.season_index
    large = sections != 2
    schedule = _schedule(start.calendar, season, start.week, large)
    source = ScheduledEditionInput(edition_id=key, schedule=schedule)
    parts = OrdinaryEditionTemplateComponents(
        format_template=_geometry(sections), award_template=_awards(season, large), timing_template=_timing(),
    )
    profile = NativeEditionProfile(
        name="Synthetic template Open", seed=891, host_country="BOG", region="EUROPE",
        site_id="synthetic-site", decision_slots_per_week=2,
        tuning=EntryTuningConfig(baseline_bias=20, main_quality_target=0.0, qualification_quality_target=0.0),
        perception=default_self_perception_policy(),
    )
    return NativeTemplateInput(
        binding=_binding(parts, source.witness), components=parts, source=source, profile=profile,
        nominations=_nominations(sections) if large else None,
    )


def selection(clock, *, chronological=False):
    items = []
    for season in range(2):
        for number, week in enumerate((4 if season else 9, 20, 33, 50), 1):
            sections = 24 if (season, number) == (1, 4) else 16
            start = RunWeekPosition(calendar=clock, season_index=season, week=week)
            items.append(_edition(start, f"synthetic-large-{season}-{number}", sections))
        padded = RunWeekPosition(calendar=clock, season_index=season, week=15)
        items.append(_edition(padded, f"synthetic-padded-{season}", 2))
    return NativeTemplatePackage(
        # Keep the canonical entity list in ID order. Only the versioned
        # schedule policy changes which completed prefixes can be archived.
        schema_version=("synthetic_ordinary_chronological_package.v1" if chronological
                        else "synthetic_ordinary_package.v1"),
        package_id="synthetic-ordinary", revision=1, calendar=clock,
        editions=tuple(sorted(items, key=lambda i: i.source.edition_id)),
        availability_policy=CONCRETE_AVAILABILITY,
    )


@lru_cache(maxsize=2)
def _verified_bytes(clock, chronological):
    document = compile_native_template_package(selection(clock, chronological=chronological))
    if document.source_fingerprint != (CHRONOLOGICAL_SOURCE if chronological else SOURCE):
        raise ValueError("Synthetic W52 selection differs from the frozen review")
    return document.model_dump_json()


def package(clock, *, chronological=False):
    from beta_engine.domain.run_packages import CanonicalPackageDocument

    return CanonicalPackageDocument.model_validate_json(_verified_bytes(clock, chronological))
