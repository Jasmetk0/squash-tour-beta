"""Bounded neutral Q/Main source geometry for an explicitly reviewed Gen II package."""

from typing import ClassVar

from pydantic import StrictInt, model_validator

from beta_engine.domain.rankings.official import FrozenInput

TEMPLATE = "native_gen2_configured_qmain_v1"
CATEGORY = "CONFIGURED_GEN2_QMAIN"
SOURCE_SCHEMA = "native_configured_qmain_player_draw.v1"
BINDING_SCHEMA = "native_canonical_draw_binding.v3"
CROSS_TEMPLATE = "native_gen2_configured_qmain_v2"
CROSS_SOURCE_SCHEMA = "native_configured_qmain_player_draw.v2"
CROSS_BINDING_SCHEMA = "native_canonical_draw_binding.v4"
PADDED_TEMPLATE = "native_gen2_configured_qmain_v3"
PADDED_SOURCE_SCHEMA = "native_configured_qmain_player_draw.v3"
PADDED_BINDING_SCHEMA = "native_canonical_draw_binding.v5"
CONFIGURED_TEMPLATES_BY_SOURCE = {
    SOURCE_SCHEMA: TEMPLATE,
    CROSS_SOURCE_SCHEMA: CROSS_TEMPLATE,
    PADDED_SOURCE_SCHEMA: PADDED_TEMPLATE,
}
CONFIGURED_BINDINGS_BY_SOURCE = {
    SOURCE_SCHEMA: BINDING_SCHEMA,
    CROSS_SOURCE_SCHEMA: CROSS_BINDING_SCHEMA,
    PADDED_SOURCE_SCHEMA: PADDED_BINDING_SCHEMA,
}
CONFIGURED_SOURCES_BY_BINDING = {b: s for s, b in CONFIGURED_BINDINGS_BY_SOURCE.items()}
CONFIGURED_SOURCES = frozenset(CONFIGURED_TEMPLATES_BY_SOURCE)
CONFIGURED_BINDINGS = frozenset(CONFIGURED_SOURCES_BY_BINDING)
CROSS_SCHEDULE_KEY = "native_qmain_round_schedule"
EXPLICIT_SCHEDULE_KEY = "native_explicit_round_schedule"
EXPLICIT_SCHEDULE_VERSION = "native_explicit_round_schedule.v1"


# Explicit generated proof only. No configured Q/Main package gains WC slots by default.
SYNTHETIC_WC_OVERRIDE = "native_synthetic_initial_wild_card_slots"


class ConfiguredQMainGeometry(FrozenInput):
    reviewed_shapes: ClassVar[frozenset[tuple[int, int, int]]] = frozenset({(8, 4, 2), (4, 4, 1)})
    draw_input_schema: ClassVar[str] = "tournament_draw_input_authority.v3"
    main_entrants: StrictInt
    qualification_entrants: StrictInt
    qualifier_spots: StrictInt
    main_seed_count: StrictInt | None = None

    @model_validator(mode="after")
    def supported_shape(self):
        if (self.main_entrants, self.qualification_entrants, self.qualifier_spots) not in self.reviewed_shapes:
            raise ValueError("Unsupported configured Q/Main geometry")
        if self.main_seed_count is not None and self.main_seed_count != self.standard_main_seeds:
            raise ValueError("Configured Main seed count differs from the canonical seeding rule")
        return self

    @property
    def main_capacity(self):
        return 1 << (self.main_entrants - 1).bit_length()

    @property
    def main_byes(self):
        return self.main_capacity - self.main_entrants

    @property
    def qualification_section_capacity(self):
        return 1 << (self.qualification_entrants // self.qualifier_spots - 1).bit_length()

    @property
    def standard_main_seeds(self):
        from beta_engine.domain.tournaments.draw_input_authority import canonical_classic_seed_count

        return canonical_classic_seed_count(
            bracket_capacity=self.main_capacity, actual_player_count=self.main_entrants - self.qualifier_spots,
        )

    @property
    def main_points_stages(self):
        return ("champion", "finalist", "semifinal", "quarterfinal", "round_of_16")[:1 + self.main_rounds]

    @property
    def population(self):
        return self.main_entrants + self.qualification_entrants - self.qualifier_spots

    @property
    def qualification_rounds(self):
        return self.qualification_section_capacity.bit_length() - 1

    @property
    def main_rounds(self):
        return self.main_capacity.bit_length() - 1

    @property
    def qualification_points_stages(self):
        return ("qualification_winner", "qualification_final", "qualification_semifinal")[:1 + self.qualification_rounds]


class PaddedConfiguredQMainGeometry(ConfiguredQMainGeometry):
    """First exact neutral geometry with physical Main and Qualification BYEs."""

    reviewed_shapes: ClassVar[frozenset[tuple[int, int, int]]] = frozenset({(13, 12, 4)})
    draw_input_schema: ClassVar[str] = "tournament_draw_input_authority.v12"


def configured_ranked_publication_week(week):
    """Use only the supported saved calendar and require a real next publication."""
    calendar = week.calendar
    if calendar.weeks_per_year not in (52, 61) or week.season_index >= 50:
        raise ValueError("Configured Q/Main needs a supported W52 or W61 ranking clock")
    if week.ordinal + 1 == calendar.weeks_per_year * calendar.season_count:
        raise ValueError("Configured Q/Main requires a following publication week")


def cross_week_source_schedule(event):
    """Compile exact frozen positions; legacy sources keep their narrower shape."""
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
    if EXPLICIT_SCHEDULE_KEY in event.event_level_overrides:
        if event.event_level_overrides[EXPLICIT_SCHEDULE_KEY] != EXPLICIT_SCHEDULE_VERSION:
            raise ValueError("Unknown explicit round schedule version")
        shape = ConfiguredQMainGeometry(
            main_entrants=event.main_draw_size,
            qualification_entrants=event.qualification_draw_size,
            qualifier_spots=event.qualifier_spots,
        )
        schedule.validate_capacities(
            main_capacity=shape.main_capacity,
            qualification_capacities=(shape.qualification_section_capacity,) * shape.qualifier_spots,
        )
        if (
            first.ordinal >= last.ordinal
            or (event.start_season_week, event.end_season_week, event.season_week,
                event.duration_in_season_weeks)
            != (first.week, last.week, last.week, last.ordinal - first.ordinal + 1)
            or (event.calendar_year, event.year_week) != (date.calendar_year, date.year_week)
            or int(str(event.season).split("/")[0]) != schedule.calendar.start_year + last.season_index
        ):
            raise ValueError("Explicit multi-week schedule differs from the frozen Edition dates")
        configured_ranked_publication_week(last)
        return schedule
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
