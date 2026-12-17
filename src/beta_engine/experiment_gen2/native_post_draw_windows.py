"""Opt-in synthetic Draw process windows and exact signed slot evidence.

The package supplies the positions. Nothing here declares a default or
creates a slot, marks a player available, or advances a sporting state.
"""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput

Slot = Annotated[int, Field(ge=1)]


class SyntheticPostDrawWindows(FrozenInput):
    schema_version: Literal["synthetic_post_draw_windows.v1"] = "synthetic_post_draw_windows.v1"
    qualification: tuple[Slot, ...] = Field(min_length=2, max_length=24)
    main: tuple[Slot, ...] = Field(min_length=2, max_length=24)

    @model_validator(mode="after")
    def ordered_boundaries(self):
        for positions in (self.qualification, self.main):
            if positions != tuple(sorted(set(positions))):
                raise ValueError("Synthetic Draw process slots must be distinct and chronological within each component")
        return self

    def validate_same_week(self, *, qualification, main):
        if (
            not qualification or not main
            or self.qualification[-1] > qualification[0]
            or self.main[-1] >= main[0]
            or self.main[-1] not in qualification
        ):
            raise ValueError(
                "Synthetic Draw process must freeze Qualification by its first round "
                "and witness Main Freeze in an actual scheduled Qualification slot before Main"
            )
