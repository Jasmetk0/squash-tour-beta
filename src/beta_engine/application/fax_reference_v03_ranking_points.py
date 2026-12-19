"""Reviewed FAX v0.3 ordinary ranked knockout source and result projection.

This is a caller-authenticated component, not a second Tour/slot ledger,
Saved source installer, ranking publisher or career activation command.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.application.fax_reference_v03_entry_plan import FAX_V03_DESIGN_FINGERPRINT
from beta_engine.application.fax_reference_v03_qualification_wild_cards import build_fax_v03_qualification_draw_input
from beta_engine.application.fax_reference_v03_round_plan import build_fax_v03_round_plan
from beta_engine.application.scheduled_knockout_results import (
    complete_validated_scheduled_knockout_result,
    scheduled_knockout_ranking_rows,
)
from beta_engine.application.season_point_awards_service import FrozenPointAwardAuthority
from beta_engine.domain.calendar.run_calendar import CALENDAR_SCHEMA_VERSION, RunCalendar
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.rankings.points import classic_section_point_stages
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority, TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.domain.tournaments.entry_field import TournamentEntryField, TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.domain.tournaments.qualification_wild_card_authority import QualificationWildCardAuthority
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.domain.tournaments.scheduled_knockout_feeders import scheduled_knockout_match_seed
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority


class FaxV03PointProfile(FrozenInput):
    schema_version: Literal["fax_v03_point_profile.v1"] = "fax_v03_point_profile.v1"
    event_id: str = Field(min_length=1)
    main_profile_id: str = Field(min_length=1)
    qualification_profile_id: str = Field(min_length=1)
    main_entrants: StrictInt
    qualification_entrants: StrictInt
    qualifier_spots: StrictInt
    main_wild_cards: StrictInt
    qualification_wild_cards: StrictInt
    main_byes: StrictInt
    main_seeds: StrictInt
    main_points: tuple[tuple[str, StrictInt], ...]
    qualification_points: tuple[tuple[str, StrictInt], ...]

    @property
    def capacity(self):
        return TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=self.main_entrants,
            qualification_draw_size=self.qualification_entrants,
            qualifier_spots=self.qualifier_spots, wild_card_slots=self.main_wild_cards,
        )

    @model_validator(mode="after")
    def validate_contract(self):
        stages = classic_section_point_stages(
            main_entrants=self.main_entrants, qualification_entrants=self.qualification_entrants,
            qualifier_spots=self.qualifier_spots, main_wild_cards=self.main_wild_cards,
            main_byes=self.main_byes,
        )
        main_stages = tuple(s for s in stages if not s.startswith("qualification_"))
        q_stages = tuple(s for s in stages if s.startswith("qualification_"))
        for table, required in ((self.main_points, main_stages), (self.qualification_points, q_stages)):
            values = dict(table)
            if (
                len(values) != len(table) or set(values) != set(required)
                or table != tuple(sorted(table))
                or any(type(n) is not int or n < 0 for n in values.values())
                or any(values[a] <= values[b] for a, b in zip(required, required[1:]))
            ):
                raise ValueError("FAX ranked points must exactly cover ordered physical stages")
        if not 0 < self.qualification_wild_cards <= self.qualification_entrants:
            raise ValueError("FAX Qualification WC reservation is outside capacity")
        if dict(self.qualification_points)["qualification_winner"] >= min(dict(self.main_points).values()):
            raise ValueError("FAX Qualification winner bonus must be below first Main round")
        return self

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    @property
    def distribution(self) -> dict[str, int]:
        return dict((*self.main_points, *self.qualification_points))


def build_fax_v03_point_profile(*, design: dict[str, Any], event_id: str) -> FaxV03PointProfile:
    if canonical_hash(design) != FAX_V03_DESIGN_FINGERPRINT:
        raise ValueError("Unreviewed FAX v0.3 design fingerprint")
    row = next((r for r in design["editions"] if f"FAX-V03-{r['id']}" == event_id), None)
    if row is None:
        raise ValueError("Unknown ordinary FAX v0.3 edition")
    return FaxV03PointProfile(
        event_id=event_id, main_profile_id=row["main_points_profile"],
        qualification_profile_id=row["qualification_points_profile"],
        main_entrants=row["main_draw_size"], qualification_entrants=row["qualification_draw_size"],
        qualifier_spots=row["qualifier_spots"], main_wild_cards=row["main_wild_cards"],
        qualification_wild_cards=row["qualification_wild_cards"], main_byes=row["main_byes"],
        main_seeds=row["main_seeds"],
        main_points=tuple(sorted(design["main_ranking_points"][row["main_points_profile"]].items())),
        qualification_points=tuple(sorted(design["qualification_ranking_points"][row["qualification_points_profile"]].items())),
    )


class FaxV03ScheduledKnockoutPlan(FrozenInput):
    schema_version: Literal["fax_v03_scheduled_knockout_plan.v1"] = "fax_v03_scheduled_knockout_plan.v1"
    design_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_saved_revision_id: str = Field(min_length=1)
    source_saved_content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile: FaxV03PointProfile
    draw_input: TournamentDrawInputAuthority
    draw: TournamentDrawAuthority
    schedule: KnockoutRunSchedule

    @property
    def calendar(self):
        return self.schedule.calendar

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    @property
    def topology(self):
        return project_canonical_draw_nodes(draw=self.draw)

    def match_seed(self, match_id):
        return scheduled_knockout_match_seed(self, match_id)

    @model_validator(mode="after")
    def validate_source(self):
        profile = self.profile.validate_contract()
        if (
            self.design_fingerprint != FAX_V03_DESIGN_FINGERPRINT
            or self.profile_fingerprint != profile.fingerprint
        ):
            raise ValueError("FAX scheduled point profile differs from its frozen source")
        if (
            self.calendar.schema_version != CALENDAR_SCHEMA_VERSION
            or self.calendar.weeks_per_year != 61
            or self.calendar.season_start_year_week != 37
        ):
            raise ValueError("FAX scheduled source requires explicit W61/O37 calendar")
        inputs = TournamentDrawInputAuthority.model_validate_json(self.draw_input.model_dump_json())
        if (
            inputs.schema_version != "tournament_draw_input_authority.v13"
            or inputs.event_id != profile.event_id
            or inputs.capacity != profile.capacity
            or inputs.main_seed_count != profile.main_seeds
            or inputs.qualification_wild_card_slot_count != profile.qualification_wild_cards
            or len(inputs.direct_main_player_ids) != profile.capacity.direct_main_slots
            or len(inputs.qualification_player_ids) != profile.qualification_entrants
        ):
            raise ValueError("FAX scheduled Draw Input differs from reviewed admission")
        expected = TournamentDrawAuthorityBuilder.build(
            draw_input=inputs, command_id=self.draw.generated_by_command_id,
        )
        if expected != self.draw:
            raise ValueError("FAX scheduled Draw differs from committed input")
        self.schedule.validate_capacities(
            main_capacity=self.draw.main.bracket_size,
            qualification_capacities=tuple(b.bracket_size for b in self.draw.qualification_brackets),
        )
        return self


def build_fax_v03_scheduled_knockout_plan(
    *, design: dict[str, Any], calendar: RunCalendar, target_season_index: int,
    ranking: TournamentRankingSnapshotAuthority, field: TournamentEntryField,
    field_sequence: int, main_wild_cards: TournamentWildCardAuthority,
    qualification_wild_cards: QualificationWildCardAuthority,
    input_command_id: str, draw_command_id: str, draw_seed: int,
    source_saved_revision_id: str, source_saved_content_hash: str,
) -> FaxV03ScheduledKnockoutPlan:
    """Freeze the actual QWC draw, reviewed point profiles and exact round dates.

    Caller owns authentication of the supplied Saved/source and slot evidence.
    No Saved revision is created by this function.
    """
    profile = build_fax_v03_point_profile(design=design, event_id=field.event_id)
    inputs = build_fax_v03_qualification_draw_input(
        design=design, ranking=ranking, field=field, field_sequence=field_sequence,
        main_wild_cards=main_wild_cards, qualification_wild_cards=qualification_wild_cards,
        command_id=input_command_id, draw_seed=draw_seed,
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id=draw_command_id)
    rounds = build_fax_v03_round_plan(design=design, calendar=calendar, target_season_index=target_season_index)
    item = next(i for i in rounds.ordinary if i.event_id == field.event_id)
    item.project_reviewed_draw_geometry(draw)
    return FaxV03ScheduledKnockoutPlan(
        design_fingerprint=rounds.design_fingerprint,
        source_saved_revision_id=source_saved_revision_id, source_saved_content_hash=source_saved_content_hash,
        profile_fingerprint=profile.fingerprint, profile=profile, draw_input=inputs,
        draw=draw, schedule=item.schedule,
    )


def fax_v03_knockout_ranking_results(
    *, plan: FaxV03ScheduledKnockoutPlan, expected_plan_fingerprint: str, matches, positions,
    runtime_calendar: RunCalendar | None = None,
):
    """Project one terminal Edition's candidate ranking rows using shared awards.

    The expected plan fingerprint must come from the trusted owner independently
    of this payload. A self-computed hash alone is not Saved/slot authentication.
    Publication is left to the existing weekly ranking authority.
    """
    plan = FaxV03ScheduledKnockoutPlan.model_validate_json(plan.model_dump_json())
    if plan.fingerprint != expected_plan_fingerprint:
        raise ValueError("FAX scheduled plan differs from authenticated source fingerprint")
    clock = runtime_calendar or plan.calendar
    result = complete_validated_scheduled_knockout_result(
        plan=plan, matches=matches, positions=positions, runtime_calendar=clock,
    )
    rows = scheduled_knockout_ranking_rows(
        result=result, clock=clock, draw_seed=plan.draw_input.draw_seed,
        point_authority=FrozenPointAwardAuthority(
            ranking_status="ranked", point_distribution=plan.profile.distribution,
            point_distribution_source="fax_reference_v03.reviewed_point_profiles.v1",
        ),
    )
    return result, rows
