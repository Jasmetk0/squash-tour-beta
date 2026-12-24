"""Opt-in test Calendar for FAX Finals. No results or eligibility are inferred."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.draw_input_authority import canonical_classic_seed_count
from beta_engine.domain.tournaments.models import (
    LuckyLoserRules,
    SeasonCalendarEvent,
    TournamentPointDistribution,
    TournamentTemplate,
)

FINALS_KEY = "fax_reference_finals"
FINALS_ID = "FAX-ACCEPT-WT-FINALS"
FINALS_NATIVE_BLOCKER = "FAX_FINALS_MAIN_ONLY_UNSUPPORTED"


class FaxReferenceFinalsPlan(BaseModel):
    """The V1 fixture replaces position 80. All sporting values are explicit inputs."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal["fax_reference_finals.v1"]
    season: Literal["2000/2001"]
    finals_event_id: Literal["FAX-ACCEPT-WT-FINALS"]
    play_week: Literal[61]
    format: Literal["knockout"]
    capacity: int
    host_country: str = Field(pattern=r"^[A-Z]{3}$")
    region: str = Field(min_length=1, max_length=80)
    cutoff_week: Literal[60]
    race_best_n: int = Field(ge=1, le=79)
    eligible_categories: list[str] = Field(min_length=1)
    direct_entry_event_ids: list[str]
    ranking_points_table: dict[str, int]

    @model_validator(mode="after")
    def check_inputs(self) -> FaxReferenceFinalsPlan:
        if self.capacity not in (4, 8, 16, 32):
            raise ValueError("The V1 test bracket supports 4, 8, 16 or 32 entrants")
        if len(self.direct_entry_event_ids) >= self.capacity:
            raise ValueError("Finals must leave at least one Race place")
        for values in (self.eligible_categories, self.direct_entry_event_ids):
            if values != sorted(set(values)) or any(not v or v != v.strip() for v in values):
                raise ValueError("Finals categories and direct entries must be sorted, unique and normalized")
        stages = SeasonCalendarEvent._main_draw_point_stages(self.capacity)
        if set(self.ranking_points_table) != set(stages) or min(self.ranking_points_table.values()) < 0:
            raise ValueError("Specify exactly the non-negative awards for the Finals Main rounds")
        return self

    @staticmethod
    def planned_announcement() -> RunWeekPosition:
        """Fixed V1 fixture date. The public transition must still happen separately."""
        return RunWeekPosition(calendar=RunCalendar.fax_default(), season_index=0, week=60)

    def template(self) -> TournamentTemplate:
        table = self.ranking_points_table
        return TournamentTemplate(
            template_id="fax_reference_finals_v1", tour_level="WORLD_TOUR",
            category="FINALS", event_name="FAX Test Finals", region=self.region,
            host_country=self.host_country, main_draw_size=self.capacity,
            qualification_draw_size=0, qualifier_spots=0, wild_cards=0, byes=0,
            seeds_count=canonical_classic_seed_count(
                bracket_capacity=self.capacity, actual_player_count=self.capacity,
            ),
            event_duration_days=self.capacity.bit_length() - 1,
            qualification_duration_days=0, lucky_loser_rules=LuckyLoserRules(enabled=False, max_spots=0),
            point_distribution=TournamentPointDistribution(
                winner=table["champion"], finalist=table["finalist"],
                semifinalist=table["semifinal"], quarterfinalist=table.get("quarterfinal", 0),
                round_of_16=table.get("round_of_16", 0), round_of_32=table.get("round_of_32", 0),
            ),
        )

    def validate_calendar(self, events: list[SeasonCalendarEvent]) -> None:
        """Check dates and source identities both before review and on a Saved copy."""
        if len({event.event_id for event in events}) != len(events):
            raise ValueError("Duplicate Edition in the FAX test Calendar")
        finals = [event for event in events if event.category == "FINALS" or event.event_id == FINALS_ID]
        if len(finals) != 1:
            raise ValueError("The FAX test Calendar needs exactly one Finals Edition")
        self._validate_final(finals[0])
        eligible = {
            event.event_id: event for event in events
            if event.season == self.season and event.tour_level == "WORLD_TOUR"
            and event.ranking_status == "ranked" and event.end_season_week < self.cutoff_week
        }
        if not set(self.eligible_categories) <= {event.category for event in eligible.values()}:
            raise ValueError("Race categories must have a ranked source before cutoff")
        if not set(self.direct_entry_event_ids) <= eligible.keys():
            raise ValueError("Direct entries require a ranked Edition with time to publish by cutoff")

    def _validate_final(self, event: SeasonCalendarEvent) -> None:
        template = self.template()
        if (
            event.event_id != self.finals_event_id or event.category != "FINALS"
            or event.season != self.season or event.tour_level != "WORLD_TOUR"
            or event.template_id != template.template_id
            or not event.is_world_tour or event.is_elite_tour
            or event.event_level_overrides.get("pre_alpha_release_fixture") is not True
            or (event.host_country, event.region) != (self.host_country, self.region)
            or (event.season_week, event.start_season_week, event.end_season_week) != (61, 61, 61)
            or (event.calendar_year, event.year_week) != (self.planned_announcement().calendar_position.calendar_year, 36)
            or event.event_level_overrides.get(FINALS_KEY) != self.model_dump(mode="json")
            or event.event_level_overrides.get("native_announcement_week")
            != self.planned_announcement().model_dump(mode="json")
        ):
            raise ValueError("Finals identity, calendar or Race inputs differ from the reviewed plan")
        if (
            event.main_draw_size != self.capacity or event.seeds_count != template.seeds_count
            or event.point_distribution != template.point_distribution
            or any((event.qualification_draw_size, event.qualifier_spots, event.wild_cards, event.byes))
            or event.ranking_status != "ranked" or event.ranking_configuration_legacy
            or event.ranking_points_table != self.ranking_points_table or not event.points_table_complete
        ):
            raise ValueError("Finals field or ranking awards differ from the reviewed plan")


def guard_finals_bootstrap(events, week) -> None:
    """The regular copied-FAX helpers must never select Finals through ordinary Entry."""
    if any(
        event.season_week == week.week
        and (event.event_id == FINALS_ID or getattr(event, "category", None) == "FINALS")
        for event in events
    ):
        raise ValueError("FAX_FINALS_RACE_REQUIRED: use the frozen Race and Finals participant selection")
