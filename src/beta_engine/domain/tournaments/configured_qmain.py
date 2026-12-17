"""Bounded neutral Q/Main source geometry for an explicitly reviewed Gen II package."""

from pydantic import StrictInt, model_validator

from beta_engine.domain.rankings.official import FrozenInput

TEMPLATE = "native_gen2_configured_qmain_v1"
CATEGORY = "CONFIGURED_GEN2_QMAIN"
SOURCE_SCHEMA = "native_configured_qmain_player_draw.v1"
BINDING_SCHEMA = "native_canonical_draw_binding.v3"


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
