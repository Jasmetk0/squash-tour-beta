"""Deterministic initial player-pool preview and regeneration foundation."""

from __future__ import annotations

import hashlib
import math
from beta_engine.core.sport_arithmetic import total as sum
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.domain.calendar import DEFAULT_WEEKS_PER_CALENDAR_YEAR
from beta_engine.domain.countries import Country, CountryTalentModel
from beta_engine.domain.countries.population_resolver import (
    DEFAULT_POPULATION_YEAR,
    resolve_effective_population,
)
from beta_engine.domain.players.models import HiddenCareerTraits
from beta_engine.infrastructure.world_config import PlayerIdentityConfig

CareerStage = Literal[
    "junior", "developing", "breakthrough", "prime", "veteran", "late_career"
]
PotentialTier = Literal["S", "A", "B", "C", "D"]
GenerationSource = Literal["initial_pool", "annual_intake", "manual", "imported"]
# Naming is explicit: legacy persisted requests must remain bit-for-bit replayable.
InitialPoolNamingPolicy = Literal["country_serial.v1"]
InitialPoolAuditAction = Literal[
    "create_custom_player",
    "update_player",
    "lock_player",
    "unlock_player",
    "regenerate_unlocked",
    "generate_pool",
]

DEFAULT_ARCHETYPES = (
    "all_court",
    "power_attacker",
    "counterpuncher",
    "retriever",
    "shotmaker",
    "attritional_runner",
    "tactical_controller",
)
DEFAULT_PLAY_STYLES = (
    "balanced",
    "front_court_attacker",
    "counter_attacker",
    "defensive_retriever",
    "creative_shotmaker",
    "attritional_runner",
    "tempo_controller",
)
DEFAULT_GROWTH_CURVES = ("early", "steady", "late", "volatile")
DEFAULT_GIVEN_NAMES = (
    "Adam",
    "Karim",
    "Miguel",
    "Sam",
    "Jonas",
    "Leo",
    "Omar",
    "Ravi",
    "Tariq",
    "Youssef",
)
DEFAULT_FAMILY_NAMES = (
    "Ahmed",
    "Khan",
    "Rossi",
    "Smith",
    "Patel",
    "Garcia",
    "Hassan",
    "Muller",
    "Ali",
    "Brown",
)

STAGE_AGE_RANGES: dict[CareerStage, tuple[int, int]] = {
    "junior": (15, 18),
    "developing": (18, 22),
    "breakthrough": (20, 24),
    "prime": (24, 30),
    "veteran": (30, 34),
    "late_career": (35, 45),
}
STAGE_WEIGHTS: tuple[tuple[CareerStage, float], ...] = (
    ("junior", 0.14),
    ("developing", 0.20),
    ("breakthrough", 0.18),
    ("prime", 0.26),
    ("veteran", 0.14),
    ("late_career", 0.08),
)


class GeneratedPlayerAttributes(BaseModel):
    technique: int = Field(ge=1, le=99)
    movement: int = Field(ge=1, le=99)
    physical: int = Field(ge=1, le=99)
    mental: int = Field(ge=1, le=99)
    consistency: int = Field(ge=1, le=99)
    clutch: int = Field(ge=1, le=99)
    recovery: int = Field(ge=1, le=99)


class InitialPoolAuditEvent(BaseModel):
    """Compact audit record for intentional Admin initial-pool mutations."""

    model_config = ConfigDict(extra="forbid")

    audit_id: str
    timestamp_utc: str | None = None
    actor: str = "admin"
    action: InitialPoolAuditAction
    player_id: str | None = None
    season: str
    reason: str | None = None
    changed_fields: list[str] = Field(default_factory=list)
    before_fingerprint: str | None = None
    after_fingerprint: str | None = None


class InitialPoolAuditList(BaseModel):
    audit_events: list[InitialPoolAuditEvent] = Field(default_factory=list)


class CustomInitialPoolPlayerCreate(BaseModel):
    """Validated command payload for manual initial-pool player creation."""

    model_config = ConfigDict(extra="forbid")

    player_id: str | None = None
    name: str = Field(min_length=1, max_length=120)
    country_code: str = Field(min_length=3, max_length=3)
    nationality: str | None = Field(default=None, min_length=3, max_length=3)
    birth_year: int = Field(ge=1900, le=2100)
    birth_year_week: int = Field(ge=1, le=DEFAULT_WEEKS_PER_CALENDAR_YEAR)
    current_ability: int = Field(ge=1, le=99)
    potential_ability: int = Field(ge=1, le=99)
    potential_tier: PotentialTier
    career_stage: CareerStage
    play_style: str = Field(min_length=1, max_length=80)
    archetype: str = Field(min_length=1, max_length=80)
    attributes: GeneratedPlayerAttributes
    hidden_career_traits: HiddenCareerTraits
    created_for_season: str = "2000/2001"
    reason: str | None = Field(default=None, max_length=500)
    actor: str = Field(default="admin", min_length=1, max_length=80)

    @field_validator("country_code", "nationality")
    @classmethod
    def normalize_country_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("player_id", "name", "play_style", "archetype", "reason", "actor")
    @classmethod
    def trim_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None

    @model_validator(mode="after")
    def validate_custom_player(self) -> "CustomInitialPoolPlayerCreate":
        if self.current_ability > self.potential_ability + 4:
            raise ValueError(
                "current_ability may not exceed potential_ability by more than 4"
            )
        if self.hidden_career_traits.potential_ceiling < self.potential_ability:
            raise ValueError("potential_ceiling must be at least potential_ability")
        if self.nationality is None:
            self.nationality = self.country_code
        return self


class InitialPoolPlayerUpdate(BaseModel):
    """Safe partial update payload for Admin initial-pool edits."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    nationality: str | None = Field(default=None, min_length=3, max_length=3)
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    birth_year_week: int | None = Field(
        default=None, ge=1, le=DEFAULT_WEEKS_PER_CALENDAR_YEAR
    )
    current_ability: int | None = Field(default=None, ge=1, le=99)
    potential_ability: int | None = Field(default=None, ge=1, le=99)
    potential_tier: PotentialTier | None = None
    career_stage: CareerStage | None = None
    play_style: str | None = Field(default=None, min_length=1, max_length=80)
    archetype: str | None = Field(default=None, min_length=1, max_length=80)
    attributes: GeneratedPlayerAttributes | None = None
    hidden_career_traits: HiddenCareerTraits | None = None
    reason: str | None = Field(default=None, max_length=500)
    actor: str = Field(default="admin", min_length=1, max_length=80)

    @field_validator("nationality")
    @classmethod
    def normalize_country_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("name", "play_style", "archetype", "reason", "actor")
    @classmethod
    def trim_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None


class InitialPoolGeneratedPlayer(BaseModel):
    """Canonical DTO for inspectable pre-season initial-pool generation.

    birth_year_week is a FAX year_week in the 1–61 model, not an ISO week.
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    name: str
    country_code: str = Field(min_length=3, max_length=3)
    nationality: str | None = None
    birth_year: int = Field(ge=1900, le=2100)
    birth_year_week: int = Field(ge=1, le=DEFAULT_WEEKS_PER_CALENDAR_YEAR)
    age_at_generation: int = Field(ge=15, le=45)
    current_age_years: int = Field(ge=15, le=45)
    current_ability: int = Field(ge=1, le=99)
    potential_ability: int = Field(ge=1, le=99)
    potential_tier: PotentialTier
    career_stage: CareerStage
    play_style: str
    archetype: str
    attributes: GeneratedPlayerAttributes
    hidden_career_traits: HiddenCareerTraits
    locked: bool
    generation_source: GenerationSource
    manual_override: bool
    generation_seed: int
    generation_fingerprint: str
    created_for_season: str = "2000/2001"

    @model_validator(mode="after")
    def validate_pool_player(self) -> "InitialPoolGeneratedPlayer":
        if self.current_ability > self.potential_ability + 4:
            raise ValueError(
                "current_ability may not exceed potential_ability by more than 4"
            )
        if self.hidden_career_traits.potential_ceiling < self.potential_ability:
            raise ValueError("potential_ceiling must be at least potential_ability")
        if self.nationality is None:
            self.nationality = self.country_code
        return self

    @field_validator("country_code", "nationality")
    @classmethod
    def normalize_country_code(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class InitialPoolPopulationWeightingDiagnostic(BaseModel):
    """Per-country explanation of initial-pool population weighting inputs."""

    country_code: str
    allocation_weight: float
    allocation_share: float
    generated_allocation_count: int
    final_country_count: int
    effective_population_quantity: float
    legacy_population: int
    population_year_min: int
    population_year_max: int
    age_min: int
    age_max: int
    source_type_weight_shares: dict[str, float]
    estimated_weight_share: float
    source_year_min: int | None = None
    source_year_max: int | None = None


class InitialPoolMetadata(BaseModel):
    season: str
    seed: int
    target_pool_size: int
    country_code: str | None = None
    region: str | None = None
    dry_run: bool = True
    generated_count: int
    preserved_locked_count: int = 0
    changed_count: int = 0
    generation_fingerprint: str
    population_weighting: str | None = None
    population_year_min: int | None = None
    population_year_max: int | None = None
    default_population_year: int | None = None
    age_min: int | None = None
    age_max: int | None = None
    population_weighting_diagnostics: list[InitialPoolPopulationWeightingDiagnostic] = (
        Field(default_factory=list)
    )


class InitialPoolSummary(BaseModel):
    total_players: int
    locked_players: int
    unlocked_players: int
    countries_represented: int
    average_current_ability: float
    average_potential_ability: float
    by_country: dict[str, int]
    by_career_stage: dict[str, int]
    by_potential_tier: dict[str, int]


class InitialPoolResult(BaseModel):
    players: list[InitialPoolGeneratedPlayer]
    summary: InitialPoolSummary
    metadata: InitialPoolMetadata


class InitialPoolRegistry(BaseModel):
    players: list[InitialPoolGeneratedPlayer] = Field(default_factory=list)
    audit_events: list[InitialPoolAuditEvent] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def load_legacy_registry(cls, value: object) -> object:
        if isinstance(value, list):
            return {"players": value, "audit_events": []}
        if isinstance(value, dict) and "audit_events" not in value:
            return {**value, "audit_events": []}
        return value


def initial_pool_age_weights() -> dict[int, float]:
    """Expected initial-pool age distribution derived from stage weights/ranges."""

    age_weights: dict[int, float] = {}
    for stage, stage_weight in STAGE_WEIGHTS:
        age_min, age_max = STAGE_AGE_RANGES[stage]
        per_age_weight = stage_weight / (age_max - age_min + 1)
        for age in range(age_min, age_max + 1):
            age_weights[age] = age_weights.get(age, 0.0) + per_age_weight
    total_weight = sum(age_weights.values())
    if total_weight <= 0:
        raise ValueError(
            "initial-pool age distribution must have positive total weight"
        )
    return {age: weight / total_weight for age, weight in sorted(age_weights.items())}


def initial_pool_effective_population_quantity(
    country: Country, season_start_year: int
) -> float:
    """Weighted effective population quantity for initial-pool country allocation.

    Population years follow the initial-pool birth-year rule: populationYear =
    birthYear = season_start_year - generated_age. The age distribution is the
    expected value of the generator's public career-stage weights and ranges.
    """

    return initial_pool_effective_population_diagnostics(
        country, season_start_year
    ).effective_population_quantity


def initial_pool_birth_year_weights(season_start_year: int) -> dict[int, float]:
    """Expected birth years for players already fifteen before opening Week 1."""
    from beta_engine.domain.calendar.season_weeks import (
        birth_year_for_age_at_calendar_position,
        season_week_to_calendar_position,
    )

    position = season_week_to_calendar_position(season_start_year, 1)
    result: dict[int, float] = {}
    for age, age_weight in initial_pool_age_weights().items():
        weeks = tuple(week for week in range(1, DEFAULT_WEEKS_PER_CALENDAR_YEAR + 1)
                      if age != 15 or week != position.year_week)
        for birth_week in weeks:
            birth_year = birth_year_for_age_at_calendar_position(
                age=age,
                birth_year_week=birth_week,
                calendar_year=position.calendar_year,
                year_week=position.year_week,
            )
            result[birth_year] = (
                result.get(birth_year, 0.0)
                + age_weight / len(weeks)
            )
    return dict(sorted(result.items()))


def initial_pool_effective_population_diagnostics(
    country: Country, season_start_year: int, *,
    birth_year_weights: dict[int, float] | None = None,
    population_resolver=None,
) -> InitialPoolPopulationWeightingDiagnostic:
    """Explain the weighted effective-population aggregate without mutating country data."""

    age_weights = initial_pool_age_weights()
    if population_resolver is None:
        population_resolver = resolve_effective_population
    if birth_year_weights is None:
        birth_year_weights = initial_pool_birth_year_weights(season_start_year)
    source_type_weight_shares: dict[str, float] = {}
    estimated_weight_share = 0.0
    source_years: list[int] = []
    effective_population_quantity = sum(
        population_resolver(country, year).effective_population * weight
        for year, weight in birth_year_weights.items()
    )
    for year, weight in birth_year_weights.items():
        resolved = population_resolver(country, year)
        source_type_weight_shares[resolved.source_type] = (
            source_type_weight_shares.get(resolved.source_type, 0.0) + weight
        )
        if resolved.is_estimated:
            estimated_weight_share += weight
        if resolved.source_year is not None:
            source_years.append(resolved.source_year)
    source_type_weight_shares = {
        source_type: 1.0 if math.isclose(weight, 1.0) else weight
        for source_type, weight in source_type_weight_shares.items()
    }
    if math.isclose(estimated_weight_share, 1.0):
        estimated_weight_share = 1.0
    return InitialPoolPopulationWeightingDiagnostic(
        country_code=country.code,
        allocation_weight=0.0,
        allocation_share=0.0,
        generated_allocation_count=0,
        final_country_count=0,
        effective_population_quantity=effective_population_quantity,
        legacy_population=country.population,
        population_year_min=min(birth_year_weights),
        population_year_max=max(birth_year_weights),
        age_min=min(age_weights),
        age_max=max(age_weights),
        source_type_weight_shares=dict(sorted(source_type_weight_shares.items())),
        estimated_weight_share=estimated_weight_share,
        source_year_min=min(source_years) if source_years else None,
        source_year_max=max(source_years) if source_years else None,
    )


@dataclass(frozen=True, slots=True)
class InitialPoolAllocationPlan:
    counts: dict[str, int]
    diagnostics: list[InitialPoolPopulationWeightingDiagnostic]


@dataclass(slots=True)
class InitialPlayerPoolGenerator:
    identity_config: PlayerIdentityConfig | None = None

    def generate(
        self,
        *,
        countries: list[Country],
        season: str = "2000/2001",
        seed: int,
        target_pool_size: int = 128,
        country_code: str | None = None,
        region: str | None = None,
        min_age: int | None = None,
        max_age: int | None = None,
        existing_locked_players: list[InitialPoolGeneratedPlayer] | None = None,
        country_quotas: dict[str, int] | None = None,
        naming_policy: InitialPoolNamingPolicy | None = None,
        dry_run: bool = True,
    ) -> InitialPoolResult:
        if naming_policy not in (None, "country_serial.v1"):
            raise ValueError("Unsupported initial-pool naming policy")
        if min_age is not None or max_age is not None:
            lower = 15 if min_age is None else min_age
            upper = 45 if max_age is None else max_age
            if not (15 <= lower <= upper <= 45):
                raise ValueError("Initial pool age condition must satisfy 15 <= min_age <= max_age <= 45")
        selected = self._filter_countries(
            countries, country_code=country_code, region=region
        )
        if not selected:
            raise ValueError(
                "initial pool generation requires at least one matching country"
            )
        locked = sorted(
            existing_locked_players or [], key=lambda player: player.player_id
        )
        unlocked_slots = max(0, target_pool_size - len(locked))
        locked_counts = Counter(player.country_code for player in locked)
        if country_quotas:
            # Exact quotas are per country across the WHOLE cohort (including
            # preserved Keep profiles), not weights for an independent batch.
            # Only non-quota countries receive the automatic remainder.
            eligible = {country.code for country in selected}
            invalid = sorted(set(country_quotas) - eligible)
            if invalid:
                raise ValueError(
                    "Country quota references ineligible saved-World countries: "
                    + ", ".join(invalid)
                )
            if any(not isinstance(count, int) or isinstance(count, bool) or count < 0
                   for count in country_quotas.values()):
                raise ValueError("Exact country quota counts must be nonnegative integers")
            if sum(country_quotas.values()) > target_pool_size:
                raise ValueError("Country quota totals exceed the requested cohort size")
            for code, count in country_quotas.items():
                if locked_counts[code] > count:
                    raise ValueError(
                        f"Country quota {code} is {count}, but Keep preserves "
                        f"{locked_counts[code]} players"
                    )
            remaining_countries = [
                country for country in selected if country.code not in country_quotas
            ]
            kept_remainder = sum(
                locked_counts[code] for code in eligible if code not in country_quotas
            )
            automatic = target_pool_size - sum(country_quotas.values())
            remaining = automatic - kept_remainder
            if remaining < 0:
                raise ValueError("Preserved Keep players exceed the automatic country remainder")
            if remaining > 0 and not remaining_countries:
                raise ValueError(
                    "Country quotas leave an automatic remainder with no eligible other countries"
                )
            weighted = (
                self._build_allocation_plan(
                    remaining_countries, remaining, seed=seed, season=season,
                    locked_counts=locked_counts,
                ).counts
                if remaining_countries else {}
            )
            if sum(weighted.values()) != remaining:
                raise ValueError("No weighted population is eligible for the automatic remainder")
            allocations = {
                country.code: (
                    country_quotas[country.code] - locked_counts[country.code]
                    if country.code in country_quotas else weighted[country.code]
                )
                for country in selected
            }
            if sum(allocations.values()) != unlocked_slots:
                raise ValueError("Country quota allocation does not fill the requested cohort")
            diagnostics_base = self._build_allocation_plan(
                selected, 0, seed=seed, season=season, locked_counts=locked_counts,
            )
            allocation_plan = InitialPoolAllocationPlan(
                counts=allocations,
                diagnostics=[diagnostic.model_copy(update={
                    "generated_allocation_count": allocations[diagnostic.country_code],
                    "final_country_count": (
                        allocations[diagnostic.country_code]
                        + locked_counts[diagnostic.country_code]
                    ),
                }) for diagnostic in diagnostics_base.diagnostics],
            )
        else:
            allocation_plan = self._build_allocation_plan(
                selected,
                unlocked_slots,
                seed=seed,
                season=season,
                locked_counts=locked_counts,
            )
            allocations = allocation_plan.counts
        generated: list[InitialPoolGeneratedPlayer] = []
        locked_sequences = {
            country.code: self._locked_sequences_for_country(locked, country.code)
            for country in selected
        }
        for country in selected:
            sequence = 1
            generated_for_country = 0
            while generated_for_country < allocations[country.code]:
                if sequence not in locked_sequences[country.code]:
                    generated.append(
                        self._generate_player(
                            country=country, season=season, seed=seed, sequence=sequence,
                            min_age=min_age, max_age=max_age,
                            naming_policy=naming_policy,
                        )
                    )
                    generated_for_country += 1
                sequence += 1
        players = sorted(
            [*locked, *generated],
            key=lambda player: (player.country_code, player.player_id),
        )
        summary = self._summarize(players)
        fingerprint = self._fingerprint(players, season=season, seed=seed)
        return InitialPoolResult(
            players=players,
            summary=summary,
            metadata=InitialPoolMetadata(
                season=season,
                seed=seed,
                target_pool_size=target_pool_size,
                country_code=country_code.upper() if country_code else None,
                region=region,
                dry_run=dry_run,
                generated_count=len(generated),
                preserved_locked_count=len(locked),
                changed_count=len(generated),
                generation_fingerprint=fingerprint,
                **self._population_weighting_metadata(
                    season, diagnostics=allocation_plan.diagnostics
                ),
            ),
        )

    def regenerate_unlocked(
        self,
        *,
        countries: list[Country],
        current_players: list[InitialPoolGeneratedPlayer],
        season: str,
        seed: int,
        target_pool_size: int | None = None,
        country_code: str | None = None,
        region: str | None = None,
        dry_run: bool = True,
    ) -> InitialPoolResult:
        country_codes = {
            country.code
            for country in self._filter_countries(
                countries, country_code=country_code, region=region
            )
        }
        scoped_locked = [
            player
            for player in current_players
            if player.country_code in country_codes and player.locked
        ]
        outside_scope = [
            player
            for player in current_players
            if player.country_code not in country_codes
        ]
        current_scope_count = sum(
            1 for player in current_players if player.country_code in country_codes
        )
        scope_target = (
            max(current_scope_count, len(scoped_locked))
            if target_pool_size is None
            else target_pool_size
        )
        scoped = self.generate(
            countries=countries,
            season=season,
            seed=seed,
            target_pool_size=scope_target,
            country_code=country_code,
            region=region,
            existing_locked_players=scoped_locked,
            dry_run=dry_run,
        )
        players = sorted(
            [*outside_scope, *scoped.players],
            key=lambda player: (player.country_code, player.player_id),
        )
        fingerprint = self._fingerprint(players, season=season, seed=seed)
        return InitialPoolResult(
            players=players,
            summary=self._summarize(players),
            metadata=scoped.metadata.model_copy(
                update={
                    "target_pool_size": len(players),
                    "generated_count": len(scoped.players) - len(scoped_locked),
                    "preserved_locked_count": len(scoped_locked),
                    "changed_count": len(scoped.players) - len(scoped_locked),
                    "generation_fingerprint": fingerprint,
                }
            ),
        )

    def _locked_sequences_for_country(
        self, players: list[InitialPoolGeneratedPlayer], country_code: str
    ) -> set[int]:
        sequences: set[int] = set()
        for player in players:
            if player.country_code != country_code:
                continue
            try:
                sequences.add(int(player.player_id.rsplit("-", 1)[1]))
            except (IndexError, ValueError):
                continue
        return sequences

    def _filter_countries(
        self, countries: list[Country], *, country_code: str | None, region: str | None
    ) -> list[Country]:
        items = countries
        if country_code:
            normalized = country_code.upper()
            items = [country for country in items if country.code == normalized]
        if region:
            items = [
                country
                for country in items
                if country.region == region or country.effective_travel_region == region
            ]
        return sorted(items, key=lambda country: country.code)

    def _allocate_counts(
        self, countries: list[Country], target: int, *, seed: int, season: str
    ) -> dict[str, int]:
        return self._build_allocation_plan(
            countries, target, seed=seed, season=season
        ).counts

    def _build_allocation_plan(
        self,
        countries: list[Country],
        target: int,
        *,
        seed: int,
        season: str,
        locked_counts: Counter[str] | None = None,
    ) -> InitialPoolAllocationPlan:
        del seed  # Allocation is deterministic and currently seed-independent; keep API unchanged.
        season_start_year = self._season_start_year(season)
        population_diagnostics = {
            country.code: self._population_diagnostics(
                country, season_start_year
            )
            for country in countries
        }
        weights = {
            country.code: self._quantity_weight(
                country, season_start_year=season_start_year
            )
            for country in countries
        }
        total = sum(weights.values())
        counts = {country.code: 0 for country in countries}
        if target > 0 and total > 0:
            counts = {
                country.code: int((weights[country.code] / total) * target)
                for country in countries
            }
            for country in countries:
                if counts[country.code] == 0 and target >= len(countries):
                    counts[country.code] = 1
            remainder = target - sum(counts.values())
            ranked = sorted(
                countries,
                key=lambda c: (
                    -(
                        (weights[c.code] / total) * target
                        - int((weights[c.code] / total) * target)
                    ),
                    c.code,
                ),
            )
            index = 0
            while remainder > 0:
                counts[ranked[index % len(ranked)].code] += 1
                remainder -= 1
                index += 1
            while remainder < 0:
                removable = sorted(countries, key=lambda c: (-counts[c.code], c.code))
                for country in removable:
                    if counts[country.code] > 0:
                        counts[country.code] -= 1
                        remainder += 1
                        break
        locked_counts = locked_counts or Counter()
        diagnostics = []
        for country in countries:
            base = population_diagnostics[country.code]
            diagnostics.append(
                base.model_copy(
                    update={
                        "allocation_weight": weights[country.code],
                        "allocation_share": weights[country.code] / total
                        if total > 0
                        else 0.0,
                        "generated_allocation_count": counts[country.code],
                        "final_country_count": counts[country.code]
                        + locked_counts[country.code],
                    }
                )
            )
        return InitialPoolAllocationPlan(counts=counts, diagnostics=diagnostics)

    def _generate_player(
        self, *, country: Country, season: str, seed: int, sequence: int,
        min_age: int | None = None, max_age: int | None = None,
        naming_policy: InitialPoolNamingPolicy | None = None,
    ) -> InitialPoolGeneratedPlayer:
        rng = DeterministicRng(seed).branch(
            SeedScope.SEASON, "initial_pool", season, country.code, sequence
        )
        development_environment = CountryTalentModel().development_environment(
            self._country_at_year(country, self._season_start_year(season))
        )
        if min_age is None and max_age is None:
            # Preserve the previous unconditioned RNG stream exactly.
            stage = self._choose_stage(rng)
            age_min, age_max = STAGE_AGE_RANGES[stage]
            age = rng.randint(age_min, age_max)
        else:
            # Conditioning the existing stage/age distribution is not a
            # uniform-age redraw and must not retune innate potential.
            # For each stage, use P(stage) * P(age in bounds | stage),
            # then draw age uniformly within that stage's eligible ages.
            lower = 15 if min_age is None else min_age
            upper = 45 if max_age is None else max_age
            eligible: list[tuple[CareerStage, int, int, float]] = []
            total = 0.0
            for candidate_stage, stage_weight in STAGE_WEIGHTS:
                first, last = STAGE_AGE_RANGES[candidate_stage]
                first, last = max(first, lower), min(last, upper)
                if first > last:
                    continue
                original_first, original_last = STAGE_AGE_RANGES[candidate_stage]
                weight = stage_weight * (last - first + 1) / (
                    original_last - original_first + 1
                )
                eligible.append((candidate_stage, first, last, weight))
                total += weight
            if not eligible or total <= 0:
                raise ValueError("Initial pool age condition has no eligible stage")
            roll = rng.random() * total
            cumulative = 0.0
            stage, age_min, age_max, _ = eligible[-1]
            for candidate_stage, first, last, weight in eligible:
                cumulative += weight
                if roll <= cumulative:
                    stage, age_min, age_max = candidate_stage, first, last
                    break
            age = rng.randint(age_min, age_max)
        season_start_year = self._season_start_year(season)
        # Preserve the established pre-birth-week stream separation. Potential
        # is sampled globally from individual RNG, never from country strength.
        rng.randint(1, 52)
        potential_tier, potential = self._potential(rng)
        growth_curve = rng.choice(self._identity().growth_curves)
        current = self._current_ability(
            rng,
            age=age,
            potential=potential,
            growth_curve=growth_curve,
            development_environment=development_environment,
        )
        # Country V1 has no national style DNA. Identity remains individual RNG.
        archetype = rng.choice(self._identity().archetypes)
        play_style = (
            self._identity().play_styles[
                self._identity().archetypes.index(archetype)
                % len(self._identity().play_styles)
            ]
            if archetype in self._identity().archetypes
            else rng.choice(self._identity().play_styles)
        )
        attributes = self._attributes(rng, current=current, archetype=archetype)
        hidden = HiddenCareerTraits(
            potential_ceiling=potential,
            growth_curve=growth_curve,
            **self.personality(rng),
        )
        player_id = f"P-{season_start_year}-{country.code}-{sequence:04d}"
        # Preserve the legacy identity RNG draws even for the opt-in naming
        # convention. Unrelated traits, birth data and replay remain stable.
        legacy_name = self._name(rng, country, sequence)
        name = (
            f"{country.name} {sequence}"
            if naming_policy == "country_serial.v1" else legacy_name
        )
        birth_year, birth_week = self._birth_identity(
            rng=rng, age=age, season_start_year=season_start_year
        )
        fingerprint = hashlib.blake2b(
            f"{season}|{seed}|{country.code}|{sequence}".encode(), digest_size=8
        ).hexdigest()
        return self._make_player(
            player_id=player_id,
            name=name,
            country_code=country.code,
            nationality=country.code,
            birth_year=birth_year,
            birth_year_week=birth_week,
            age_at_generation=age,
            current_age_years=age,
            current_ability=current,
            potential_ability=potential,
            potential_tier=potential_tier,
            career_stage=stage,
            play_style=play_style,
            archetype=archetype,
            attributes=attributes,
            hidden_career_traits=hidden,
            locked=False,
            generation_source="initial_pool",
            manual_override=False,
            generation_seed=rng.seed.value,
            generation_fingerprint=fingerprint,
            created_for_season=season,
        )

    def _make_player(self, **values) -> InitialPoolGeneratedPlayer:
        return InitialPoolGeneratedPlayer(**values)

    def _birth_identity(
        self, *, rng: DeterministicRng, age: int, season_start_year: int,
    ) -> tuple[int, int]:
        """Historical birth stream; versioned generators override this boundary."""
        birth_rng = rng.branch(SeedScope.SEASON, "fax_birth_year_week")
        birth_week = birth_rng.randint(
            1, DEFAULT_WEEKS_PER_CALENDAR_YEAR
        )
        from beta_engine.domain.calendar.season_weeks import (
            birth_year_for_age_at_calendar_position,
            season_week_to_calendar_position,
        )

        initial_position = season_week_to_calendar_position(season_start_year, 1)
        # Opening-week fifteenth birthdays belong to intake, not the initial pool.
        # Keep every other established player draw unchanged; only redistribute
        # this boundary collision uniformly across the sixty eligible birth weeks.
        if age == 15 and birth_week == initial_position.year_week:
            birth_week = birth_rng.choice(tuple(
                week for week in range(1, DEFAULT_WEEKS_PER_CALENDAR_YEAR + 1)
                if week != initial_position.year_week
            ))
        birth_year = birth_year_for_age_at_calendar_position(
            age=age,
            birth_year_week=birth_week,
            calendar_year=initial_position.calendar_year,
            year_week=initial_position.year_week,
        )
        return birth_year, birth_week

    def _identity(self) -> PlayerIdentityConfig:
        return self.identity_config or PlayerIdentityConfig(
            given_names=list(DEFAULT_GIVEN_NAMES),
            family_names=list(DEFAULT_FAMILY_NAMES),
            play_styles=list(DEFAULT_PLAY_STYLES),
            archetypes=list(DEFAULT_ARCHETYPES),
            growth_curves=list(DEFAULT_GROWTH_CURVES),
        )

    def _quantity_weight(self, country: Country, *, season_start_year: int) -> float:
        if country.rating_history is not None:
            # Keep each birth cohort's population and environment in the same year.
            model = CountryTalentModel()
            return max(0.000001, sum(
                cohort_weight * model.effective_squash_pool_weight(
                    self._country_at_year(country, year),
                    self._population_at_year(country, year).effective_population,
                )
                for year, cohort_weight in self._birth_year_weights(season_start_year).items()
            ))
        effective_quantity_population = self._effective_population_quantity(
            country, season_start_year
        )
        # Initial-pool nationality volume follows the same Country V1 boundary
        # as weekly/annual intake: population + popularity + access only, with
        # the shared diminishing-return population curve.
        return max(
            0.000001,
            CountryTalentModel().effective_squash_pool_weight(
                country, effective_quantity_population
            ),
        )

    def _effective_population_quantity(
        self, country: Country, season_start_year: int
    ) -> float:
        return initial_pool_effective_population_quantity(country, season_start_year)

    def _birth_year_weights(self, season_start_year: int) -> dict[int, float]:
        return initial_pool_birth_year_weights(season_start_year)

    def _population_diagnostics(
        self, country: Country, season_start_year: int,
    ) -> InitialPoolPopulationWeightingDiagnostic:
        return initial_pool_effective_population_diagnostics(country, season_start_year)

    def _country_at_year(self, country: Country, year: int) -> Country:
        return country.at_rating_year(year)

    def _population_at_year(self, country: Country, year: int):
        return resolve_effective_population(country, year)

    def _population_weighting_metadata(
        self,
        season: str,
        *,
        diagnostics: list[InitialPoolPopulationWeightingDiagnostic] | None = None,
    ) -> dict[str, int | str | list[InitialPoolPopulationWeightingDiagnostic]]:
        season_start_year = self._season_start_year(season)
        age_weights = initial_pool_age_weights()
        birth_year_weights = self._birth_year_weights(season_start_year)
        return {
            "population_weighting": "effective_population_birth_year_aggregate",
            "population_year_min": min(birth_year_weights),
            "population_year_max": max(birth_year_weights),
            "default_population_year": DEFAULT_POPULATION_YEAR,
            "age_min": min(age_weights),
            "age_max": max(age_weights),
            "population_weighting_diagnostics": diagnostics or [],
        }

    @staticmethod
    def _season_start_year(season: str) -> int:
        return int(season.split("/")[0])

    def _choose_stage(self, rng: DeterministicRng) -> CareerStage:
        roll = rng.random()
        cumulative = 0.0
        for stage, weight in STAGE_WEIGHTS:
            cumulative += weight
            if roll <= cumulative:
                return stage
        return "prime"

    def _potential(self, rng: DeterministicRng) -> tuple[PotentialTier, int]:
        # Keep the established tier thresholds/ranges as an implementation
        # baseline, but replace country quality with an individual global latent
        # draw. Exact calibration remains open under Master v43.
        innate_quality = rng.random()
        score = self._clamp01(innate_quality * 0.72 + rng.random() * 0.42)
        if score >= 0.88:
            return "S", rng.randint(91, 99)
        if score >= 0.72:
            return "A", rng.randint(82, 92)
        if score >= 0.52:
            return "B", rng.randint(72, 84)
        if score >= 0.30:
            return "C", rng.randint(60, 74)
        return "D", rng.randint(50, 62)

    def _current_ability(
        self,
        rng: DeterministicRng,
        *,
        age: int,
        potential: int,
        growth_curve: str,
        development_environment: float = 0.5,
    ) -> int:
        if age < 18:
            factor = 0.48 + (age - 15) * 0.055
        elif age < 23:
            factor = 0.62 + (age - 18) * 0.045
        elif age < 30:
            factor = 0.82 + (age - 23) * 0.025
        elif age < 35:
            factor = 0.93 - (age - 30) * 0.018
        else:
            factor = 0.84 - (age - 35) * 0.025
        if growth_curve == "early":
            factor += 0.05 if age <= 24 else -0.01
        elif growth_curve == "late":
            factor += -0.05 if age <= 22 else 0.03
        elif growth_curve == "volatile":
            factor += rng.uniform(-0.05, 0.05)
        # Country pipeline affects realised level, never the potential ceiling.
        factor += (development_environment - 0.5) * 0.10
        return max(
            1,
            min(99, potential + 4, int(round(potential * factor + rng.uniform(-4, 4)))),
        )

    def _attributes(
        self, rng: DeterministicRng, *, current: int, archetype: str
    ) -> GeneratedPlayerAttributes:
        leans = {
            "power_attacker": {"physical": 6, "clutch": 3, "recovery": -3},
            "counterpuncher": {"movement": 4, "mental": 4, "technique": -1},
            "retriever": {"movement": 6, "recovery": 5, "technique": -3},
            "shotmaker": {"technique": 7, "clutch": 3, "physical": -3},
            "attritional_runner": {"physical": 5, "recovery": 6, "clutch": -2},
            "tactical_controller": {"mental": 7, "consistency": 4, "physical": -2},
        }.get(archetype, {})
        values = {}
        for attr in (
            "technique",
            "movement",
            "physical",
            "mental",
            "consistency",
            "clutch",
            "recovery",
        ):
            values[attr] = max(
                1,
                min(99, int(round(current + leans.get(attr, 0) + rng.uniform(-6, 6)))),
            )
        return GeneratedPlayerAttributes(**values)

    def _name(self, rng: DeterministicRng, country: Country, sequence: int) -> str:
        identity = self._identity()
        return f"{rng.choice(identity.given_names)} {rng.choice(identity.family_names)} {country.code[:2]}{sequence:02d}"

    def _summarize(
        self, players: list[InitialPoolGeneratedPlayer]
    ) -> InitialPoolSummary:
        count = len(players)
        return InitialPoolSummary(
            total_players=count,
            locked_players=sum(1 for player in players if player.locked),
            unlocked_players=sum(1 for player in players if not player.locked),
            countries_represented=len({player.country_code for player in players}),
            average_current_ability=round(
                sum(player.current_ability for player in players) / count, 2
            )
            if count
            else 0.0,
            average_potential_ability=round(
                sum(player.potential_ability for player in players) / count, 2
            )
            if count
            else 0.0,
            by_country=dict(
                sorted(Counter(player.country_code for player in players).items())
            ),
            by_career_stage=dict(
                sorted(Counter(player.career_stage for player in players).items())
            ),
            by_potential_tier=dict(
                sorted(Counter(player.potential_tier for player in players).items())
            ),
        )

    def _fingerprint(
        self, players: list[InitialPoolGeneratedPlayer], *, season: str, seed: int
    ) -> str:
        material = "|".join(
            [season, str(seed), *(player.model_dump_json() for player in players)]
        )
        return hashlib.blake2b(material.encode(), digest_size=16).hexdigest()

    @classmethod
    def personality(cls, rng):
        return dict(
            # Personality/career traits are individual in V1; country strength
            # does not create a national mental or personality bias.
            professionalism=cls._clamp01(0.48 + rng.uniform(-0.22, 0.24)),
            ambition=cls._clamp01(rng.uniform(0.22, 0.88)),
            travel_tolerance=cls._clamp01(rng.uniform(0.18, 0.86)),
            schedule_aggression=cls._clamp01(rng.uniform(0.18, 0.82)),
            injury_proneness=cls._clamp01(rng.uniform(0.08, 0.72)),
            resilience=cls._clamp01(rng.uniform(0.22, 0.90)),
        )

    @staticmethod
    def _clamp01(value: float) -> float:
        return round(max(0.0, min(1.0, value)), 4)
