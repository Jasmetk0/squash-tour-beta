"""Bounded neutral Q/Main source geometry for an explicitly reviewed Gen II package."""

from pydantic import StrictInt, model_validator

from beta_engine.domain.rankings.official import FrozenInput

TEMPLATE = "native_gen2_configured_qmain_v1"
CATEGORY = "CONFIGURED_GEN2_QMAIN"
SOURCE_SCHEMA = "native_configured_qmain_player_draw.v1"
BINDING_SCHEMA = "native_canonical_draw_binding.v3"
CROSS_TEMPLATE = "native_gen2_configured_qmain_v2"
CROSS_SOURCE_SCHEMA = "native_configured_qmain_player_draw.v2"
CROSS_BINDING_SCHEMA = "native_canonical_draw_binding.v4"
CONFIGURED_SOURCES = frozenset((SOURCE_SCHEMA, CROSS_SOURCE_SCHEMA))
CONFIGURED_BINDINGS = frozenset((BINDING_SCHEMA, CROSS_BINDING_SCHEMA))
CROSS_SCHEDULE_KEY = "native_qmain_round_schedule"


class ConfiguredQMainGeometry(FrozenInput):
    main_entrants: StrictInt
    qualification_entrants: StrictInt
    qualifier_spots: StrictInt
    main_seed_count: StrictInt | None = None

    @model_validator(mode="after")
    def supported_shape(self):
        if (self.main_entrants, self.qualification_entrants, self.qualifier_spots) not in {(8, 4, 2), (4, 4, 1)}:
            raise ValueError("Unsupported configured Q/Main geometry")
        if self.main_seed_count is not None and self.main_seed_count != self.standard_main_seeds:
            raise ValueError("Configured Main seed count differs from the canonical seeding rule")
        return self

    @property
    def standard_main_seeds(self):
        from beta_engine.domain.tournaments.draw_input_authority import canonical_classic_seed_count

        return canonical_classic_seed_count(
            bracket_capacity=self.main_entrants, actual_player_count=self.main_entrants - self.qualifier_spots,
        )

    @property
    def main_points_stages(self):
        return ("champion", "finalist", "semifinal", "quarterfinal")[:1 + self.main_rounds]

    @property
    def population(self):
        return self.main_entrants + self.qualification_entrants - self.qualifier_spots

    @property
    def qualification_rounds(self):
        return (self.qualification_entrants // self.qualifier_spots).bit_length() - 1

    @property
    def main_rounds(self):
        return self.main_entrants.bit_length() - 1

    @property
    def qualification_points_stages(self):
        return ("qualification_winner", "qualification_final", "qualification_semifinal")[:1 + self.qualification_rounds]


def configured_ranked_publication_week(week):
    """Use only the supported saved calendar and require a real next publication."""
    calendar = week.calendar
    if calendar.weeks_per_year not in (52, 61) or week.season_index >= 50:
        raise ValueError("Configured Q/Main needs a supported W52 or W61 ranking clock")
    if week.ordinal + 1 == calendar.weeks_per_year * calendar.season_count:
        raise ValueError("Configured Q/Main requires a following publication week")


def cross_week_source_schedule(event):
    """Compile the one W52 Q→Main pilot, with its exact immutable round positions."""
    import json

    from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule

    if event.template_id != CROSS_TEMPLATE:
        raise ValueError("Cross-week Q/Main requires its versioned neutral source")
    schedule = KnockoutRunSchedule.model_validate_json(
        json.dumps(event.event_level_overrides.get(CROSS_SCHEDULE_KEY)),
    )
    if not schedule.qualification:
        raise ValueError("Cross-week Q/Main requires Qualification rounds")
    first = schedule.qualification[0].week
    last = schedule.main[-1].week
    date = last.calendar_position
    if (
        schedule.calendar.weeks_per_year != 52
        or first.ordinal + 1 != last.ordinal
        or first.season_index != last.season_index
        or any(position.week != first for position in schedule.qualification)
        or any(position.week != last for position in schedule.main)
        or (event.main_draw_size, event.qualification_draw_size, event.qualifier_spots) != (4, 4, 1)
        or (event.start_season_week, event.end_season_week, event.season_week, event.duration_in_season_weeks)
        != (first.week, last.week, last.week, 2)
        or (event.calendar_year, event.year_week) != (date.calendar_year, date.year_week)
    ):
        raise ValueError("Cross-week Q/Main supports one consecutive same-season W52 pilot")
    configured_ranked_publication_week(last)
    return schedule
