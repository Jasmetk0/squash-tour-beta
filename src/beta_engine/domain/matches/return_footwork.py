"""Opt-in mechanics for canonical Footwork on the receiving side of the opening."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from beta_engine.domain.players.models import Player


class ReturnFootworkExperiment(BaseModel):
    """Effective v1 inputs for the standalone match experiment."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    player_ids: tuple[str, str]
    player_a_footwork: int = Field(ge=0, le=200)
    player_b_footwork: int = Field(ge=0, le=200)
    blend_basis_points: int = Field(ge=0, le=10_000)

    def blend_return_movement(self, receiver: Player) -> float:
        footwork = (
            self.player_a_footwork
            if receiver.player_id == self.player_ids[0]
            else self.player_b_footwork
        )
        projected_footwork = 1.0 + 98.0 * footwork / 200.0
        blend = self.blend_basis_points / 10_000.0
        return receiver.movement + (projected_footwork - receiver.movement) * blend
