"""Versioned authored Player Package population; no legacy player generation.

The exact portable definition stays frozen. Target dates, Run identities and
country resolutions are recorded separately and can never rewrite that source.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.countries import Country
from beta_engine.domain.player_packages import inspect_player_entity
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarInitialProfessionalIdentity,
    CalendarPlayerLifecycleIdentity,
    CalendarPlayerLifecycleState,
)
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.players.turn_pro import opening_turn_pro_tie_break_token
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import (
    PackageEntity,
    RunPackageEntity,
    canonical_hash,
)

HASH_PATTERN = r"^[0-9a-f]{64}$"
PLAYER_PACKAGE_WORLD_SCHEMA = "initial_world_state.v3"


def player_package_lifecycle_policy() -> PlayerLifecyclePolicy:
    return PlayerLifecyclePolicy(
        policy_id="player-package-opening.v1",
        automatic_retirement_age=46,
        provenance="Authored opening premise; no imported career events or AI decision",
        tour_entry_rule="turn_pro.v87",
    )


def package_runtime_player_id(*, run_id: str, entity: RunPackageEntity) -> str:
    """Run ownership is part of the key; source names and payload are not."""
    return "pp-" + canonical_hash({
        "schema_version": "player_package_runtime_identity.v1",
        "run_id": run_id,
        "run_local_id": entity.run_local_id,
        "source_package_id": entity.source_package_id,
        "source_entity_id": entity.source_entity_id,
    })


def _source_definition(entity: RunPackageEntity) -> dict[str, Any]:
    source = PackageEntity(
        source_entity_id=entity.source_entity_id,
        entity_kind=entity.entity_kind,
        entity_schema_version=entity.entity_schema_version,
        scope=entity.scope,
        payload=entity.payload,
        references=entity.references,
    )
    inspection = inspect_player_entity(source)
    if not inspection.ready:
        detail = ", ".join(inspection.missing_fields) or ", ".join(
            issue.path + ": " + issue.code for issue in inspection.issues
        )
        raise ValueError("Runtime Player requires a complete valid definition: " + detail)
    if entity.source_baseline_fingerprint != entity.content_fingerprint:
        raise ValueError("Runtime Player requires its exact reviewed source baseline")
    return inspection.normalized_payload


class PlayerRuntimePosition(FrozenInput):
    year: int
    year_week: int = Field(ge=1)


class PlayerRuntimeDateMapping(FrozenInput):
    birth_year: int
    birth_year_week: int = Field(ge=1)
    as_of: PlayerRuntimePosition


def effective_player_dates(
    definition: dict[str, Any],
    calendar: RunCalendar,
    mapping: PlayerRuntimeDateMapping | None,
) -> PlayerRuntimeDateMapping:
    """Explicit target correction only; never modulo, clamp, age or develop."""
    original = PlayerRuntimeDateMapping(
        birth_year=definition["birth_year"],
        birth_year_week=definition["birth_year_week"],
        as_of=PlayerRuntimePosition(**definition["baseline"]["as_of"]),
    )
    source_basis = definition["time_basis"]
    target_as_of = PlayerRuntimePosition(
        year=calendar.start_year, year_week=calendar.season_start_year_week
    )
    if mapping is None and (
        (source_basis["weeks_per_year"], source_basis["season_start_year_week"])
        != (calendar.weeks_per_year, calendar.season_start_year_week)
        or original.as_of != target_as_of
    ):
        raise ValueError("Player time basis/as_of requires an explicit reviewed target date mapping")
    effective = original if mapping is None else mapping
    if effective.as_of != target_as_of:
        raise ValueError("Player baseline as_of must equal the target opening position")
    if effective.birth_year_week > calendar.weeks_per_year:
        raise ValueError("Player target birth week is outside the Run year")
    elapsed = (
        (calendar.start_year - effective.birth_year) * calendar.weeks_per_year
        + calendar.season_start_year_week - effective.birth_year_week
    )
    if elapsed <= 15 * calendar.weeks_per_year:
        raise ValueError("Initial Player must have passed the fifteenth birthday before opening")
    if elapsed // calendar.weeks_per_year >= 46:
        raise ValueError("Initial Player already reached the stored retirement age")
    return effective


class PlayerPackageRuntimeCountry(FrozenInput):
    source_entity: RunPackageEntity

    @model_validator(mode="after")
    def validate_country(self):
        entity = self.source_entity
        if entity.entity_kind != "world.country.v1" or entity.entity_schema_version < 1:
            raise ValueError("Player country snapshot requires world.country.v1")
        country = Country.model_validate(entity.payload)
        if country.code != entity.source_entity_id:
            raise ValueError("Player country source identity differs from country code")
        if len(country.code) != 3 or not country.code.isalpha():
            raise ValueError("Player runtime country code must have three letters")
        return self

    @property
    def code(self) -> str:
        return self.source_entity.payload["code"]

    @property
    def source_key(self) -> tuple[str, str]:
        entity = self.source_entity
        return entity.source_package_id, entity.source_entity_id


class PlayerPackageRuntimePlayer(FrozenInput):
    schema_version: Literal["season_active_player.player_package.v1"] = (
        "season_active_player.player_package.v1"
    )
    run_id: str = Field(min_length=1)
    player_id: str = Field(min_length=1, max_length=128)
    source_entity: RunPackageEntity
    calendar: RunCalendar
    date_mapping: PlayerRuntimeDateMapping | None
    birth_year: int
    birth_year_week: int = Field(ge=1)
    baseline_as_of: PlayerRuntimePosition
    origin_country_run_local_id: int = Field(ge=1)
    origin_country_code: str = Field(pattern=r"^[A-Z]{3}$")
    representation_country_run_local_id: int = Field(ge=1)
    representation_country_code: str = Field(pattern=r"^[A-Z]{3}$")
    locked_from_initial_pool: Literal[True] = True
    source_generation: Literal["imported"] = "imported"
    active_status: Literal["active"] = "active"

    @model_validator(mode="after")
    def validate_authored_profile(self):
        definition = _source_definition(self.source_entity)
        if self.player_id != package_runtime_player_id(
            run_id=self.run_id, entity=self.source_entity
        ):
            raise ValueError("Player runtime identity differs from its Run-owned mapping")
        if definition["sporting_representation"]["kind"] != "Country":
            raise ValueError("This runtime version requires Country sporting representation")
        effective = effective_player_dates(definition, self.calendar, self.date_mapping)
        if (
            self.birth_year, self.birth_year_week, self.baseline_as_of
        ) != (effective.birth_year, effective.birth_year_week, effective.as_of):
            raise ValueError("Player runtime dates differ from explicit reviewed mapping")
        return self

    @property
    def definition(self) -> dict[str, Any]:
        return _source_definition(self.source_entity)

    @property
    def source_label(self) -> str:
        return self.source_entity.source_package_id + "/" + self.source_entity.source_entity_id

    @property
    def name(self) -> str:
        definition = self.definition
        return (definition["given_name"] + " " + definition["family_name"]).strip()

    @property
    def country_code(self) -> str:
        return self.representation_country_code

    @property
    def nationality(self) -> str:
        return self.representation_country_code

    @property
    def age_weeks_at_season_start(self) -> int:
        return (
            (self.calendar.start_year - self.birth_year) * self.calendar.weeks_per_year
            + self.calendar.season_start_year_week - self.birth_year_week
        )

    @property
    def age_years_at_season_start(self) -> int:
        return self.age_weeks_at_season_start // self.calendar.weeks_per_year

    @property
    def source_generation_fingerprint(self) -> str:
        return self.source_entity.source_package_fingerprint

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


class PlayerPackageOpeningPremise(FrozenInput):
    schema_version: Literal["player_package_opening_premise.v1"] = (
        "player_package_opening_premise.v1"
    )
    origin: Literal["authored_source_baseline"] = "authored_source_baseline"
    professional_player_ids: tuple[str, ...]


class PlayerPackageInitialWorldState(FrozenInput):
    schema_version: Literal["initial_world_state.v3"] = "initial_world_state.v3"
    source_kind: Literal["player_package.v1"] = "player_package.v1"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    run_calendar: RunCalendar
    season: str = Field(min_length=1)
    players: tuple[PlayerPackageRuntimePlayer, ...] = Field(min_length=1)
    countries: tuple[PlayerPackageRuntimeCountry, ...] = Field(min_length=1)
    lifecycle_policy: PlayerLifecyclePolicy
    opening_premise: PlayerPackageOpeningPremise
    adopted_by_command_id: str = Field(min_length=1, max_length=128)
    adoption_request_fingerprint: str = Field(pattern=HASH_PATTERN)

    @model_validator(mode="after")
    def validate_world(self):
        if self.run_calendar.schema_version != "run_calendar.v1":
            raise ValueError("Player Package runtime requires an explicit Saved Run calendar")
        if self.run_calendar.weeks_per_year not in (52, 61):
            raise ValueError("Player Package runtime v1 supports W52 and W61")
        if self.season != self.run_calendar.label(0):
            raise ValueError("Player Package population season differs from its Run")
        if self.lifecycle_policy != player_package_lifecycle_policy():
            raise ValueError("Player Package opening policy differs from its recorded version")
        ids = tuple(player.player_id for player in self.players)
        labels = tuple(player.source_label for player in self.players)
        if ids != tuple(sorted(set(ids))) or len(labels) != len(set(labels)):
            raise ValueError("Player Package population requires distinct canonical identities")
        if any(
            player.run_id != self.run_id or player.calendar != self.run_calendar
            for player in self.players
        ):
            raise ValueError("Player Package profile belongs to another Run/calendar")
        countries = {country.source_key: country for country in self.countries}
        country_ids = tuple(country.source_entity.run_local_id for country in self.countries)
        if len(countries) != len(self.countries) or country_ids != tuple(sorted(set(country_ids))):
            raise ValueError("Player Package countries require canonical distinct mappings")
        used_countries = set()
        for player in self.players:
            definition = player.definition
            for ref, local_id, code in (
                (definition["origin_country_ref"], player.origin_country_run_local_id,
                 player.origin_country_code),
                (definition["sporting_representation"]["country_ref"],
                 player.representation_country_run_local_id,
                 player.representation_country_code),
            ):
                key = (ref["source_package_id"], ref["source_entity_id"])
                country = countries.get(key)
                if country is None or (
                    country.source_entity.run_local_id != local_id
                    or country.code != code
                    or country.source_entity.entity_schema_version < ref["minimum_schema_version"]
                ):
                    raise ValueError("Player country role differs from its frozen Run snapshot")
                used_countries.add(key)
        if used_countries != set(countries):
            raise ValueError("Player population contains an unrelated country snapshot")
        snapshots = (
            *(player.source_entity for player in self.players),
            *(country.source_entity for country in self.countries),
        )
        all_local_ids = tuple(entity.run_local_id for entity in snapshots)
        if len(all_local_ids) != len(set(all_local_ids)):
            raise ValueError("Player/country Run-local mappings overlap")
        professional = tuple(
            player.player_id for player in self.players
            if player.definition["baseline"]["lifecycle_status"] == "tour_player"
        )
        if self.opening_premise.professional_player_ids != professional:
            raise ValueError("Opening professional premise differs from authored source status")
        return self

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


def derive_player_package_lifecycle(
    world: PlayerPackageInitialWorldState,
) -> CalendarPlayerLifecycleState:
    """Project authored opening status without simulating or importing a career."""
    opening = RunWeekPosition(calendar=world.run_calendar, season_index=0, week=1)
    professional = set(world.opening_premise.professional_player_ids)
    players = []
    for player in world.players:
        fields = dict(
            player_id=player.player_id,
            birth_year=player.birth_year,
            birth_year_week=player.birth_year_week,
            age=player.age_years_at_season_start,
            source_generation_fingerprint=player.source_generation_fingerprint,
        )
        if player.player_id in professional:
            identity = CalendarInitialProfessionalIdentity(
                **fields,
                tour_entry_week=opening,
                tie_break_token=opening_turn_pro_tie_break_token(
                    run_id=world.run_id, player_id=player.player_id
                ),
            )
        else:
            identity = CalendarPlayerLifecycleIdentity(**fields)
        players.append(identity)
    return CalendarPlayerLifecycleState(
        run_id=world.run_id,
        branch_id=world.branch_id,
        week=opening,
        players=tuple(players),
        source_initial_world_fingerprint=world.fingerprint,
        policy=world.lifecycle_policy,
    )


def authored_player_sporting_record(
    player: PlayerPackageRuntimePlayer,
) -> PlayerSportingRecord:
    """Exact 57-value projection; no random generation, potential clamp or ageing."""
    baseline = player.definition["baseline"]
    return PlayerSportingRecord(
        player_id=player.player_id,
        attributes=tuple(tuple(pair) for pair in baseline["attributes"]),
        potential_ovr=baseline["potential_ovr"],
        potential_identity=baseline["potential_label"],
        potential_provenance=canonical_hash({
            "schema_version": "player_package_authored_potential.v1",
            "source_package_fingerprint": player.source_entity.source_package_fingerprint,
            "source_entity_id": player.source_entity.source_entity_id,
            "source_entity_fingerprint": player.source_entity.content_fingerprint,
        }),
        development_timing=baseline["development_timing"],
        current_form=baseline["current_form"],
        long_term_form_norm=baseline["long_term_form_norm"],
        match_sharpness=baseline["match_sharpness"],
        long_term_fatigue=baseline["long_term_fatigue"],
        # Health initialization is explicit in the frozen source. This sporting
        # DTO has no health owner; it must not invent an injury/history record.
        health_state="unsupported",
    )
