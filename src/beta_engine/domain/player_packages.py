"""Pure Player Package payload inspection (approved contract V0.1).

This module validates source definitions only. A complete source is not proof of
resolved Run references, a supported target calendar, or runnable sporting state.
No import, identity allocation, generation, lifecycle event or persistence occurs.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)

from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES

if TYPE_CHECKING:
    from beta_engine.domain.run_packages import PackageEntity


PLAYER_ENTITY_KIND = "player.definition.v1"
PLAYER_ENTITY_SCHEMA_VERSION = 1
PLAYER_SCOPE = "players"
PLAYER_TIME_BASIS_VERSION = "player_time_basis.v1"
COUNTRY_ENTITY_KIND = "world.country.v1"
TECHNICAL_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
BEHAVIOUR_TRAIT_NAMES = (
    "professionalism", "ambition", "travel_tolerance",
    "schedule_aggression", "injury_proneness", "resilience",
)
POTENTIAL_LABELS = tuple(
    letter + suffix
    for letter in ("L", "S", "A", "B", "C", "D", "E", "F")
    for suffix in ("+", "", "-")
)


def _nonblank(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        raise ValueError("Text must contain a non-whitespace character")
    return value


def _finite_number(value: Any) -> int | float:
    if type(value) not in (int, float):
        raise ValueError("Value must be a JSON number, not a boolean or text")
    if type(value) is float and not math.isfinite(value):
        raise ValueError("Value must be finite")
    return value


def _positive_number(value: Any) -> int | float:
    value = _finite_number(value)
    if value <= 0:
        raise ValueError("Value must be greater than zero")
    return value


def _ratio(value: Any) -> int | float:
    value = _finite_number(value)
    if not 0 <= value <= 1:
        raise ValueError("Behaviour trait must be between zero and one")
    return value


NonblankText = Annotated[str, BeforeValidator(_nonblank), Field(min_length=1)]
PositiveNumber = Annotated[int | float, BeforeValidator(_positive_number)]
TraitNumber = Annotated[int | float, BeforeValidator(_ratio)]
Rating200 = Annotated[int, Field(ge=0, le=200)]
Rating100 = Annotated[int, Field(ge=0, le=100)]
SourceId = Annotated[str, Field(pattern=TECHNICAL_ID_PATTERN)]
PotentialLabel = Literal[
    "L+", "L", "L-", "S+", "S", "S-", "A+", "A", "A-",
    "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-",
    "E+", "E", "E-", "F+", "F", "F-",
]


class _DraftModel(BaseModel):
    # None is an internal missing-value marker, never an injected export default.
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class PlayerTimeBasis(_DraftModel):
    schema_version: Literal["player_time_basis.v1"] | None = None
    weeks_per_year: int | None = Field(default=None, gt=0)
    season_start_year_week: int | None = Field(default=None, gt=0)


class PlayerCountryReference(_DraftModel):
    source_package_id: SourceId | None = None
    source_entity_id: SourceId | None = None
    expected_entity_kind: Literal["world.country.v1"] | None = None
    minimum_schema_version: int | None = Field(default=None, ge=1)


class PlayerSportingRepresentation(_DraftModel):
    kind: Literal["Country", "World", "FAX Neutral"] | None = None
    country_ref: PlayerCountryReference | None = None
    # The approved contract does not invent a new reason-code vocabulary.
    reason_code: NonblankText | None = None


class PlayerBaselinePosition(_DraftModel):
    year: int | None = None
    year_week: int | None = Field(default=None, gt=0)


class PlayerBehaviourTraits(_DraftModel):
    professionalism: TraitNumber | None = None
    ambition: TraitNumber | None = None
    travel_tolerance: TraitNumber | None = None
    schedule_aggression: TraitNumber | None = None
    injury_proneness: TraitNumber | None = None
    resilience: TraitNumber | None = None


class PlayerDefinitionBaseline(_DraftModel):
    as_of: PlayerBaselinePosition | None = None
    attributes: list[tuple[str, Rating200 | None]] | None = None
    potential_label: PotentialLabel | None = None
    potential_ovr: Rating200 | None = None
    development_timing: Literal["Early Bloomer", "Standard", "Late Bloomer"] | None = None
    current_form: Rating200 | None = None
    long_term_form_norm: Rating200 | None = None
    match_sharpness: Rating100 | None = None
    long_term_fatigue: Rating100 | None = None
    lifecycle_status: Literal["prospect", "tour_player"] | None = None
    behaviour_traits: PlayerBehaviourTraits | None = None
    health_initialization: Literal["fresh_without_imported_history"] | None = None

    @field_validator("attributes", mode="before")
    @classmethod
    def accept_json_attribute_pairs(cls, value: Any) -> Any:
        if value is None:
            return value
        if type(value) is not list:
            raise ValueError("Attributes must be an array of [name, value] pairs")
        # Only the JSON pair container is adapted; values retain strict typing.
        return [tuple(pair) if type(pair) is list else pair for pair in value]


class PlayerDefinitionPayload(_DraftModel):
    time_basis: PlayerTimeBasis | None = None
    given_name: NonblankText | None = None
    family_name: NonblankText | None = None
    nickname: NonblankText | None = None
    birth_year: int | None = None
    birth_year_week: int | None = Field(default=None, gt=0)
    origin_country_ref: PlayerCountryReference | None = None
    sporting_representation: PlayerSportingRepresentation | None = None
    handedness: Literal["right", "left", "ambidextrous"] | None = None
    height_cm: PositiveNumber | None = None
    weight_kg: PositiveNumber | None = None
    play_style: NonblankText | None = None
    archetype: NonblankText | None = None
    baseline: PlayerDefinitionBaseline | None = None
    definition_provenance: dict[str, Any] | None = None

    @field_validator("definition_provenance", mode="before")
    @classmethod
    def json_metadata_only(cls, value: Any) -> Any:
        if value is None:
            return None
        if type(value) is not dict:
            raise ValueError("Definition provenance must be a JSON object")
        pending = [(value, 0)]
        while pending:
            item, depth = pending.pop()
            if depth > 64:
                raise ValueError("Definition provenance nesting exceeds 64 levels")
            if item is None or type(item) in (str, bool, int):
                continue
            if type(item) is float:
                if not math.isfinite(item):
                    raise ValueError("Definition provenance numbers must be finite")
            elif type(item) is dict:
                if any(type(key) is not str for key in item):
                    raise ValueError("Definition provenance keys must be strings")
                pending.extend((child, depth + 1) for child in item.values())
            elif type(item) is list:
                pending.extend((child, depth + 1) for child in item)
            else:
                raise ValueError("Definition provenance must contain JSON values only")
        return value


@dataclass(frozen=True, slots=True)
class PlayerDefinitionIssue:
    path: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class PlayerDefinitionInspection:
    normalized_payload: dict[str, Any] | None
    issues: tuple[PlayerDefinitionIssue, ...]
    missing_fields: tuple[str, ...]

    @property
    def ready(self) -> bool:
        """Source completeness only; Run resolution/capabilities are separate gates."""
        return self.normalized_payload is not None and not self.issues and not self.missing_fields


def _missing_fields(payload: PlayerDefinitionPayload) -> set[str]:
    missing: set[str] = set()

    def require(model: BaseModel, names: tuple[str, ...], prefix: str = "") -> None:
        for name in names:
            if getattr(model, name) is None:
                missing.add(prefix + name)

    require(payload, (
        "time_basis", "given_name", "family_name", "birth_year", "birth_year_week",
        "origin_country_ref", "sporting_representation", "handedness", "height_cm",
        "weight_kg", "play_style", "archetype", "baseline", "definition_provenance",
    ))
    if payload.time_basis is not None:
        require(payload.time_basis, (
            "schema_version", "weeks_per_year", "season_start_year_week",
        ), "time_basis.")
    if payload.origin_country_ref is not None:
        require(payload.origin_country_ref, (
            "source_package_id", "source_entity_id", "expected_entity_kind",
            "minimum_schema_version",
        ), "origin_country_ref.")
    representation = payload.sporting_representation
    if representation is not None:
        require(representation, ("kind",), "sporting_representation.")
        if representation.kind == "Country" and representation.country_ref is None:
            missing.add("sporting_representation.country_ref")
        if representation.kind in ("World", "FAX Neutral") and representation.reason_code is None:
            missing.add("sporting_representation.reason_code")
        if representation.country_ref is not None:
            require(representation.country_ref, (
                "source_package_id", "source_entity_id", "expected_entity_kind",
                "minimum_schema_version",
            ), "sporting_representation.country_ref.")
    baseline = payload.baseline
    if baseline is not None:
        require(baseline, (
            "as_of", "attributes", "potential_label", "potential_ovr",
            "development_timing", "current_form", "long_term_form_norm",
            "match_sharpness", "long_term_fatigue", "lifecycle_status",
            "behaviour_traits", "health_initialization",
        ), "baseline.")
        if baseline.as_of is not None:
            require(baseline.as_of, ("year", "year_week"), "baseline.as_of.")
        if baseline.behaviour_traits is not None:
            require(baseline.behaviour_traits, BEHAVIOUR_TRAIT_NAMES, "baseline.behaviour_traits.")
        if baseline.attributes is not None:
            supplied = dict(baseline.attributes)
            missing.update(
                "baseline.attributes." + name
                for name in CANONICAL_PLAYER_ATTRIBUTES
                if supplied.get(name) is None
            )
    return missing


def _reference_key(reference: Any) -> tuple[Any, ...]:
    return (
        reference.source_package_id, reference.source_entity_id,
        reference.expected_entity_kind, reference.minimum_schema_version,
    )


def inspect_player_entity(entity: PackageEntity) -> PlayerDefinitionInspection:
    """Inspect one source entity without trusting its client-supplied valid flag.

    Unknown fields, invalid types, contradictory dates and mismatched reference
    declarations are errors. Absent/null known fields are repairable Draft gaps.
    Source completeness never bypasses target World or runtime capability checks.
    """
    issues: list[PlayerDefinitionIssue] = []

    def issue(path: str, code: str, message: str) -> None:
        issues.append(PlayerDefinitionIssue(path, code, message))

    if entity.entity_kind != PLAYER_ENTITY_KIND:
        issue("entity_kind", "player_entity_kind", "Expected player.definition.v1")
    if type(entity.entity_schema_version) is not int or entity.entity_schema_version != 1:
        issue("entity_schema_version", "player_entity_schema", "Expected Player entity schema version 1")
    if entity.scope != PLAYER_SCOPE:
        issue("scope", "player_scope", "Player definitions belong to the players scope")
    if entity.valid is not True:
        issue("valid", "player_marked_invalid", "The source entity is marked invalid")

    try:
        payload = PlayerDefinitionPayload.model_validate(entity.payload)
    except ValidationError as exc:
        for error in exc.errors(include_url=False, include_context=False, include_input=False):
            path = ".".join(str(part) for part in error["loc"])
            issue(path or "payload", str(error["type"]), str(error["msg"]))
        return PlayerDefinitionInspection(
            None, tuple(sorted(issues, key=lambda item: (item.path, item.code, item.message))), (),
        )

    missing = _missing_fields(payload)
    basis = payload.time_basis
    baseline = payload.baseline
    width = basis.weeks_per_year if basis is not None else None
    if width is not None:
        if basis.season_start_year_week is not None and basis.season_start_year_week > width:
            issue("time_basis.season_start_year_week", "week_out_of_range", "Season start Year Week exceeds the source W")
        if payload.birth_year_week is not None and payload.birth_year_week > width:
            issue("birth_year_week", "week_out_of_range", "Birth Year Week exceeds the source W")
        if baseline is not None and baseline.as_of is not None:
            if baseline.as_of.year_week is not None and baseline.as_of.year_week > width:
                issue("baseline.as_of.year_week", "week_out_of_range", "Baseline Year Week exceeds the source W")
    if baseline is not None and baseline.as_of is not None:
        position = baseline.as_of
        if all(value is not None for value in (
            payload.birth_year, payload.birth_year_week, position.year, position.year_week,
        )) and (payload.birth_year, payload.birth_year_week) > (position.year, position.year_week):
            issue("birth_year", "birth_after_baseline", "Birth date is later than the baseline as_of date")

    representation = payload.sporting_representation
    if representation is not None and representation.kind in ("World", "FAX Neutral"):
        if representation.country_ref is not None:
            issue("sporting_representation.country_ref", "representation_country_conflict", "World and FAX Neutral cannot reference a Country as their representation")

    roles = [payload.origin_country_ref]
    if representation is not None:
        roles.append(representation.country_ref)
    expected = {_reference_key(ref) for ref in roles if ref is not None and None not in _reference_key(ref)}
    declared = [_reference_key(ref) for ref in entity.references]
    if len(declared) != len(set(declared)):
        issue("references", "duplicate_reference", "A source reference must be declared only once")
    if set(declared) != expected:
        issue("references", "reference_declarations_mismatch", "Declared references must exactly match the complete origin and representation country references")

    normalized = payload.model_dump(mode="json", exclude_unset=True)
    if baseline is not None and baseline.attributes is not None:
        values: dict[str, int | None] = {}
        for index, (name, value) in enumerate(baseline.attributes):
            if name not in CANONICAL_PLAYER_ATTRIBUTES:
                issue("baseline.attributes." + str(index), "unknown_attribute", "Unknown canonical player attribute: " + name)
            if name in values:
                issue("baseline.attributes." + name, "duplicate_attribute", "Canonical player attribute appears more than once")
            values[name] = value
        normalized["baseline"]["attributes"] = [
            [name, values[name]] for name in CANONICAL_PLAYER_ATTRIBUTES if name in values
        ]

    ordered_issues = tuple(sorted(issues, key=lambda item: (item.path, item.code, item.message)))
    return PlayerDefinitionInspection(
        None if ordered_issues else normalized,
        ordered_issues,
        tuple(sorted(missing)),
    )
