"""Closed typed records for the standalone-match archive-copy adapter.

This is a deliberately narrower historical DTO than the general application
InitialWorld. No repository, filesystem, current Package, or SQL state is read.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import Field, ValidationError

from beta_engine.domain.players.models import HiddenCareerTraits
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_branch_archive import decode, digest, encode, fail
WORLD_KEY = "initial_world"
LIFECYCLE_KEY = "player_lifecycle"
HEALTH_KEY = "player_health_state"
SPORTING_KEY = "player_sporting_state"
SIMULATION_KEY = "simulation_slot_match_state"
SPORTING_KEYS = frozenset({
    WORLD_KEY, LIFECYCLE_KEY, HEALTH_KEY, SPORTING_KEY, SIMULATION_KEY,
})
EVENT_ID = "standalone-match"
MATCH_ID = "standalone-match-1"
GROUP_ID = "standalone-match-group-1"
SLOT_ID = "standalone-match-slot-1"


def require(condition, message):
    if not condition:
        fail("unsupported_standalone_copy_source", message)


def canonical_equal(left, right):
    return encode(left) == encode(right)


def model_value(model):
    return model.model_dump(mode="json")


def read_model(model_type, value):
    """Reject unknown fields and coercions, including inside permissive models."""
    try:
        model = model_type.model_validate_json(encode(value))
    except ValidationError as exc:
        fail("unsupported_standalone_copy_source",
             f"Standalone copy record does not satisfy {model_type.__name__}: {exc}")
    require(canonical_equal(model_value(model), value),
            f"Standalone copy requires the complete canonical {model_type.__name__}")
    return model


def read_text_model(model_type, raw):
    require(isinstance(raw, str), "Standalone copy encoded record must be text")
    return read_model(model_type, decode(raw))


def object_fields(value, fields, label):
    require(isinstance(value, dict) and set(value) == set(fields),
            f"Standalone copy has no schema for these {label} fields")
    return value


class Owner(FrozenInput):
    run_id: str = Field(min_length=1, max_length=128)
    branch_id: str = Field(min_length=1, max_length=128)

    @property
    def updates(self):
        return {"run_id": self.run_id, "branch_id": self.branch_id}


@dataclass(frozen=True)
class CopyOwners:
    source: Owner
    target: Owner


def check_owner(record, owner):
    require((record.run_id, record.branch_id) == (owner.run_id, owner.branch_id),
            "Standalone copy record has a foreign Run or Branch owner")


def replace_model(source, updates):
    return type(source).model_validate_json(
        source.model_copy(update=updates).model_dump_json()
    )


class ManualAttributes(FrozenInput):
    technique: int = Field(ge=1, le=99)
    movement: int = Field(ge=1, le=99)
    physical: int = Field(ge=1, le=99)
    mental: int = Field(ge=1, le=99)
    consistency: int = Field(ge=1, le=99)
    clutch: int = Field(ge=1, le=99)
    recovery: int = Field(ge=1, le=99)


class ManualPlayer(FrozenInput):
    """Exact persisted manual-player fields; all historical facts stay unchanged."""
    player_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=120)
    country_code: str = Field(min_length=3, max_length=3)
    nationality: str = Field(min_length=3, max_length=3)
    birth_year: int = Field(ge=1900, le=2100)
    birth_year_week: int = Field(ge=1, le=61)
    age_years_at_season_start: int = Field(ge=0, le=120)
    age_weeks_at_season_start: int = Field(ge=0)
    current_ability: int = Field(ge=1, le=99)
    potential_ability: int = Field(ge=1, le=99)
    potential_tier: Literal["S", "A", "B", "C", "D"]
    career_stage: str = Field(min_length=1, max_length=80)
    play_style: str = Field(min_length=1, max_length=80)
    archetype: str = Field(min_length=1, max_length=80)
    attributes: ManualAttributes
    hidden_career_traits: HiddenCareerTraits
    health_status: Literal["fresh"] = "fresh"
    active_status: Literal["active"] = "active"
    ranking_points: Literal[0] = 0
    race_points: Literal[0] = 0
    protected_ranking_points: Literal[0] = 0
    season: Literal["2000/2001"] = "2000/2001"
    source_pool_player_id: str = Field(min_length=1)
    source_generation_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_generation: Literal["manual"] = "manual"
    manual_override: Literal[True] = True
    locked_from_initial_pool: Literal[True] = True
    bootstrap_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    bootstrap_seed: int
    bootstrap_id: str = Field(min_length=1)


class ManualWorld(FrozenInput):
    schema_version: Literal["initial_world_state.v1"] = "initial_world_state.v1"
    run_id: str = Field(min_length=1, max_length=128)
    branch_id: str = Field(min_length=1, max_length=128)
    season: Literal["2000/2001"] = "2000/2001"
    players: tuple[ManualPlayer, ManualPlayer]
    policies: tuple[()] = ()
    source_kind: Literal["manual_standalone.v1"] = "manual_standalone.v1"
    source_season: Literal["2000/2001"] = "2000/2001"
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    world_package_id: None = None
    world_country_content_fingerprint: None = None
    world_generation_content_fingerprint: None = None
    run_world_pool_preview_fingerprint: None = None
    bootstrap_seed: int
    bootstrap_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    adopted_by_command_id: str = Field(min_length=1, max_length=128)
    audit_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)
    adoption_request_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    selected_appends: tuple[()] = ()

    @property
    def fingerprint(self):
        body = model_value(self)
        body.pop("selected_appends")
        return digest(encode(body))


class SlotRow(FrozenInput):
    run_id: str
    branch_id: str
    week_ordinal: Literal[0]
    slot_id: Literal["standalone-match-slot-1"]
    slot_ordinal: Literal[1]
    plan_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    slot_start_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    status: Literal["complete"]
    payload_json: str
    slot_start_checkpoint_json: str
    terminal_checkpoint_json: str


class GroupRow(FrozenInput):
    run_id: str
    branch_id: str
    week_ordinal: Literal[0]
    slot_id: Literal["standalone-match-slot-1"]
    group_id: Literal["standalone-match-group-1"]
    command_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    match_id: Literal["standalone-match-1"]
    match_input_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    result_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    payload_json: str


class CommandRow(FrozenInput):
    run_id: str
    branch_id: str
    command_id: str = Field(min_length=1, max_length=128)
    request_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    status: Literal["complete"]
    result_json: str
