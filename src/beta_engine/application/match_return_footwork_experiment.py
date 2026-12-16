"""Replay one captured slot match with an explicit Footwork-at-return coefficient."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchParticipantContext, MatchResult
from beta_engine.domain.matches.return_footwork import ReturnFootworkExperiment
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.simulation_slots import (
    AuthoritativeMatchInput,
    CanonicalPlayerMatchProjection,
    fingerprint,
    projected_engine_player,
)


_SCHEMA_VERSION = "match_return_footwork_replay.v1"


def _replay_hash(source: AuthoritativeMatchInput, blend_basis_points: int) -> str:
    return fingerprint(
        {
            "schema_version": _SCHEMA_VERSION,
            "authoritative_input_fingerprint": source.fingerprint,
            "blend_basis_points": blend_basis_points,
        }
    )


def _validate_canonical_scores(attributes: tuple[tuple[str, int], ...]) -> None:
    names = tuple(name for name, _ in attributes)
    if names != CANONICAL_PLAYER_ATTRIBUTES:
        raise ValueError("return Footwork requires all 57 canonical scores in order")
    if not all(type(value) is int and 0 <= value <= 200 for _, value in attributes):
        raise ValueError("return Footwork requires canonical integer scores in 0..200")


def _validate_projection(
    projection: CanonicalPlayerMatchProjection,
    participant: MatchParticipantContext,
    slot_start_fingerprint: str,
) -> None:
    _validate_canonical_scores(projection.canonical_attributes)
    if projection.source_sporting_fingerprint != slot_start_fingerprint:
        raise ValueError("return Footwork projection must belong to the source slot")
    if projected_engine_player(projection) != participant.player:
        raise ValueError("return Footwork source differs from its engine participant")

    projection_modifiers = (
        projection.form_modifier,
        projection.sharpness_modifier,
        projection.fatigue_modifier,
    )
    participant_modifiers = (
        participant.form_modifier,
        participant.sharpness_modifier,
        participant.fatigue_modifier,
    )
    if projection_modifiers != participant_modifiers:
        raise ValueError("return Footwork source differs from its engine participant")


class ReturnFootworkReplayInput(FrozenInput):
    """Standalone replay input for an experiment on a current slot match."""

    schema_version: Literal["match_return_footwork_replay.v1"] = _SCHEMA_VERSION
    source: AuthoritativeMatchInput
    blend_basis_points: int = Field(ge=0, le=10_000)
    replay_hash: str

    @classmethod
    def create(
        cls, source: AuthoritativeMatchInput, *, blend_basis_points: int
    ) -> ReturnFootworkReplayInput:
        return cls(
            source=source,
            blend_basis_points=blend_basis_points,
            replay_hash=_replay_hash(source, blend_basis_points),
        )

    @model_validator(mode="after")
    def validate_experiment(self) -> ReturnFootworkReplayInput:
        engine_input = self.source.engine_input
        if (
            engine_input.schema_version != "match_input_snapshot.v11"
            or engine_input.match_engine_version != "match_engine_v11"
        ):
            raise ValueError("return Footwork requires a v11 native match input")
        if self.replay_hash != _replay_hash(self.source, self.blend_basis_points):
            raise ValueError("return Footwork replay hash mismatch")

        for projection, participant in zip(
            self.source.player_projections,
            (engine_input.context.player_a, engine_input.context.player_b),
            strict=True,
        ):
            _validate_projection(
                projection, participant, self.source.slot_start_fingerprint
            )
        return self

    def effective_experiment(self) -> ReturnFootworkExperiment:
        player_a, player_b = self.source.player_projections
        return ReturnFootworkExperiment(
            player_ids=(player_a.player_id, player_b.player_id),
            player_a_footwork=dict(player_a.canonical_attributes)["Footwork"],
            player_b_footwork=dict(player_b.canonical_attributes)["Footwork"],
            blend_basis_points=self.blend_basis_points,
        )

    def replay(self) -> MatchResult:
        # Validate a detached copy. Some nested native match DTOs remain mutable.
        verified = self.model_validate_json(self.model_dump_json())
        engine_input = verified.source.engine_input
        return MatchEngine(rng=DeterministicRng(engine_input.simulation_seed)).simulate(
            engine_input.context,
            log_anchor_hash=(
                verified.replay_hash
                if verified.blend_basis_points
                else engine_input.snapshot_hash
            ),
            effective_match_timing=engine_input.effective_match_timing,
            effective_match_stamina=engine_input.effective_match_stamina,
            rally_calibration_profile=engine_input.rally_calibration_profile,
            effective_match_gameplans=engine_input.effective_match_gameplans,
            effective_rally_rules=engine_input.effective_rally_rules,
            effective_match_health=engine_input.effective_match_health,
            return_footwork_experiment=verified.effective_experiment(),
        )
