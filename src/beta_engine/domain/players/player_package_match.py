"""Canonical authored Player source for one real opening standalone match.

The versioned 57-to-MatchEngine compatibility projection is recorded and checked.
No seven-attribute bootstrap, AI input, weekly development or career is invented.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchContext, MatchParticipantContext, MatchResult
from beta_engine.domain.players.player_package_runtime import (
    PlayerPackageInitialWorldState,
    PlayerPackageRuntimePlayer,
    authored_player_sporting_record,
)
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.simulation_slots import (
    CanonicalMatchInputProjectionPolicy,
    CanonicalPlayerMatchProjection,
    project_player,
    projected_engine_player,
)


class PlayerPackageCanonicalMatchSource(FrozenInput):
    schema_version: Literal["player_package_canonical_match_source.v1"] = (
        "player_package_canonical_match_source.v1"
    )
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    calendar: RunCalendar
    source_initial_world_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    players: tuple[PlayerPackageRuntimePlayer, ...]
    records: tuple[PlayerSportingRecord, ...]
    projection_policy: CanonicalMatchInputProjectionPolicy

    @model_validator(mode="after")
    def validate_authored_source(self):
        ids = tuple(player.player_id for player in self.players)
        if len(ids) != 2 or ids != tuple(sorted(set(ids))):
            raise ValueError("Player Package standalone source requires two canonical distinct players")
        if any(player.run_id != self.run_id or player.calendar != self.calendar for player in self.players):
            raise ValueError("Player Package match profiles belong to another Run/calendar")
        if self.records != tuple(authored_player_sporting_record(player) for player in self.players):
            raise ValueError("Match source differs from exact authored 57-attribute baselines")
        if self.projection_policy != CanonicalMatchInputProjectionPolicy():
            raise ValueError("Player Package match projection differs from its stored policy version")
        return self

    @classmethod
    def from_world(cls, world: PlayerPackageInitialWorldState, player_ids: tuple[str, str]):
        roster = {player.player_id: player for player in world.players}
        if len(player_ids) != 2 or len(set(player_ids)) != 2 or not set(player_ids) <= set(roster):
            raise ValueError("Both standalone players must belong to the Saved Player population")
        players = tuple(roster[player_id] for player_id in sorted(player_ids))
        return cls(
            run_id=world.run_id, branch_id=world.branch_id, calendar=world.run_calendar,
            source_initial_world_fingerprint=world.fingerprint, players=players,
            records=tuple(authored_player_sporting_record(player) for player in players),
            projection_policy=CanonicalMatchInputProjectionPolicy(),
        )

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))

    def project(self, player_id: str) -> CanonicalPlayerMatchProjection:
        player = next((player for player in self.players if player.player_id == player_id), None)
        if player is None:
            raise ValueError("Player is outside the frozen canonical match source")
        record = next(record for record in self.records if record.player_id == player_id)
        definition = player.definition
        return project_player(
            record,
            source_sporting_fingerprint=self.fingerprint,
            policy=self.projection_policy,
            profile_source_fingerprint=player.fingerprint,
            profile_provenance="Frozen authored Player Package baseline; no legacy bootstrap or annual development",
            age=player.age_years_at_season_start, name=player.name,
            nationality=player.representation_country_code,
            play_style=definition["play_style"], archetype=definition["archetype"],
            # MatchEngine does not consume career traits. Its legacy optional
            # DTO cannot represent canonical potential 0..200; inventing a
            # 50..99 ceiling here would misrepresent the authored definition.
            # All six actual traits remain in the frozen source profile.
            hidden_career_traits=None,
        )


def player_package_participant(projection: CanonicalPlayerMatchProjection):
    return MatchParticipantContext(
        player=projected_engine_player(projection),
        form_modifier=projection.form_modifier,
        sharpness_modifier=projection.sharpness_modifier,
        fatigue_modifier=projection.fatigue_modifier,
    )


def player_package_match_anchor(
    *, run_id: str, branch_id: str, source_saved_head: str,
    week: RunWeekPosition, seed: int,
    canonical_source: PlayerPackageCanonicalMatchSource,
    projections: tuple[CanonicalPlayerMatchProjection, ...],
    input_context: MatchContext,
) -> str:
    return canonical_hash({
        "schema_version": "player_package_standalone_anchor.v1",
        "run_id": run_id, "branch_id": branch_id,
        "calendar": week.calendar.to_metadata(), "week": [week.season_index, week.week],
        "saved_head": source_saved_head,
        "world_fingerprint": canonical_source.source_initial_world_fingerprint,
        "canonical_source_fingerprint": canonical_source.fingerprint,
        "projections": [projection.model_dump(mode="json") for projection in projections],
        "match_context": input_context.model_dump(mode="json"), "seed": seed,
    })


class PlayerPackageStandaloneMatch(FrozenInput):
    schema_version: Literal["calendar_standalone_match.v2"] = "calendar_standalone_match.v2"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    match_id: str = Field(min_length=1, max_length=128)
    command_id: str = Field(min_length=1, max_length=128)
    request_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_saved_head: str = Field(min_length=1)
    source_initial_world_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    week: RunWeekPosition
    seed: int
    canonical_source: PlayerPackageCanonicalMatchSource
    player_projections: tuple[CanonicalPlayerMatchProjection, ...]
    input_context: MatchContext
    result: MatchResult
    operator_label: str = Field(min_length=1)
    audit_reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_match(self):
        if self.week.ordinal != 0:
            raise ValueError("Player Package standalone supports opening Week 1 only")
        source = self.canonical_source
        if (
            source.run_id, source.branch_id, source.calendar, source.source_initial_world_fingerprint
        ) != (self.run_id, self.branch_id, self.week.calendar, self.source_initial_world_fingerprint):
            raise ValueError("Canonical Player source differs from standalone match ownership")
        player_ids = (
            self.input_context.player_a.player.player_id,
            self.input_context.player_b.player.player_id,
        )
        if len(set(player_ids)) != 2:
            raise ValueError("Standalone Player match requires distinct players")
        projections = tuple(source.project(player_id) for player_id in player_ids)
        if self.player_projections != projections:
            raise ValueError("Standalone projections differ from frozen canonical Player inputs")
        expected_context = MatchContext(
            match_id=self.match_id,
            player_a=player_package_participant(projections[0]),
            player_b=player_package_participant(projections[1]),
            best_of=5, games_to=11, win_by=2,
        )
        if self.input_context != expected_context:
            raise ValueError("Standalone MatchEngine context differs from canonical projections")
        if self.result.match_id != self.match_id or (
            self.result.player_a_id, self.result.player_b_id
        ) != player_ids:
            raise ValueError("Standalone result identity differs from its canonical input")
        if {self.result.winner_player_id, self.result.loser_player_id} != set(player_ids):
            raise ValueError("Standalone winner/loser differs from participants")
        if (
            self.result.rally_log is None or not self.result.rally_log.events
            or self.result.timeline_log is None or self.result.stamina_log is None
        ):
            raise ValueError("Standalone requires complete real MatchEngine evidence")
        return self

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))

    @property
    def anchor(self) -> str:
        return player_package_match_anchor(
            run_id=self.run_id, branch_id=self.branch_id,
            source_saved_head=self.source_saved_head, week=self.week, seed=self.seed,
            canonical_source=self.canonical_source, projections=self.player_projections,
            input_context=self.input_context,
        )


def verify_player_package_match(
    world: PlayerPackageInitialWorldState,
    match: PlayerPackageStandaloneMatch,
    *,
    replay: bool = True,
) -> None:
    """Authenticate actual source population and, by default, full engine replay."""
    if not isinstance(world, PlayerPackageInitialWorldState):
        raise ValueError("Player Package match requires its versioned authored population")
    expected = PlayerPackageCanonicalMatchSource.from_world(world, (
        match.input_context.player_a.player.player_id,
        match.input_context.player_b.player.player_id,
    ))
    if match.canonical_source != expected:
        raise ValueError("Played canonical Player source differs from Saved InitialWorld")
    if replay:
        result = MatchEngine(DeterministicRng(match.seed)).simulate(
            match.input_context, log_anchor_hash=match.anchor
        )
        if canonical_hash(result.model_dump(mode="json")) != canonical_hash(match.result.model_dump(mode="json")):
            raise ValueError("Player Package standalone deterministic replay differs from stored logs")
