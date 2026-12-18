"""Pure canonical sporting state and provisional weekly development kernels."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
from operator import itemgetter
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.players.attribute_catalog import (
    ATTRIBUTE_TO_GROUP,
    CANONICAL_PLAYER_ATTRIBUTES,
)
from beta_engine.domain.rankings.official import FrozenInput, RankingWeek

DevelopmentTiming = Literal["Early Bloomer", "Standard", "Late Bloomer"]

_SPORTING_ATTRIBUTE_COPY_MEMO_KEY = object()
_COLD_ATTRIBUTE_PAIRS = ContextVar("_cold_attribute_pairs", default=None)
_pair_name = itemgetter(0)
_pair_value = itemgetter(1)


@contextmanager
def validated_checkpoint_attribute_pairs():
    """Share immutable pair values only during one strict JSON checkpoint decode."""
    token = _COLD_ATTRIBUTE_PAIRS.set({})
    try:
        yield
    finally:
        _COLD_ATTRIBUTE_PAIRS.reset(token)


def _immutable_copy_attributes(attributes, memo):
    """A tuple proven to contain only exact immutable scalars stays immutable.

    Retain the tuple itself with its identity: object-ID reuse cannot certify
    another value. This is solely a defensive-copy optimization, never sporting
    or source authority. Replaced/bypassed mutable inputs still take deepcopy.
    """
    if type(attributes) is not tuple:
        return False
    known = memo.get(_SPORTING_ATTRIBUTE_COPY_MEMO_KEY, {}) if memo is not None else {}
    if known.get(id(attributes)) is attributes:
        return True
    if not all(type(pair) is tuple and len(pair) == 2
        and type(pair[0]) is str and type(pair[1]) is int for pair in attributes):
        return False
    if memo is not None:
        memo.setdefault(_SPORTING_ATTRIBUTE_COPY_MEMO_KEY, {})[id(attributes)] = attributes
    return True


class PlayerSportingBootstrapPolicy(FrozenInput):
    policy_id: str = "legacy-7x99-to-canonical-57x200.v1"
    scale_numerator: int = 200
    scale_denominator: int = 99
    deterministic_jitter: int = Field(default=3, ge=0, le=20)
    default_form: int = Field(default=100, ge=0, le=200)
    default_form_norm: int = Field(default=100, ge=0, le=200)
    default_match_sharpness: int = Field(default=100, ge=0, le=100)
    default_fatigue: int = Field(default=0, ge=0, le=100)
    provenance: str = "Provisional calibration adapter from the owned legacy initial pool; not product canon"


class PlayerDevelopmentPolicy(FrozenInput):
    policy_id: str = "weekly-player-development.provisional.v1"
    bootstrap_policy: PlayerSportingBootstrapPolicy = PlayerSportingBootstrapPolicy()
    early_bloomer_shift_years: int = -3
    standard_shift_years: int = 0
    late_bloomer_shift_years: int = 3
    physical_decline_age: int = 30
    other_decline_age: int = 34
    growth_end_age: int = 27
    weekly_change_basis_points: int = Field(default=18, ge=0, le=10000)
    form_influence_basis_points: int = Field(default=4, ge=0, le=10000)
    form_regression_divisor: int = Field(default=8, ge=1)
    inactive_sharpness_decay: int = Field(default=2, ge=0, le=100)
    fatigue_recovery: int = Field(default=8, ge=0, le=100)
    provenance: str = "Provisional deterministic pre-alpha calibration; all numeric values are tuneable"

    def timing_shift(self, timing: DevelopmentTiming) -> int:
        return {
            "Early Bloomer": self.early_bloomer_shift_years,
            "Standard": self.standard_shift_years,
            "Late Bloomer": self.late_bloomer_shift_years,
        }[timing]


class CompetitiveMatchCount(FrozenInput):
    player_id: str = Field(min_length=1)
    count: int = Field(ge=0)


class CompletedWeekSportingContext(FrozenInput):
    schema_version: Literal[
        "completed_week_sporting_context.v1", "completed_week_sporting_context.v2"
    ] = (
        "completed_week_sporting_context.v1"
    )
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    completed_week: RankingWeek
    competitive_match_counts: tuple[CompetitiveMatchCount, ...]
    source_fingerprints: tuple[str, ...]
    terminal_sporting_fingerprint: str | None = None
    match_effect_fingerprints: tuple[str, ...] = ()
    provenance: str = Field(min_length=1)

    @model_validator(mode="after")
    def non_negative_counts(self):
        ids = [item.player_id for item in self.competitive_match_counts]
        if ids != sorted(set(ids)):
            raise ValueError(
                "Competitive match counts require canonical player identities"
            )
        if tuple(sorted(set(self.source_fingerprints))) != self.source_fingerprints:
            raise ValueError(
                "Completed sporting sources require canonical fingerprints"
            )
        if tuple(sorted(set(self.match_effect_fingerprints))) != self.match_effect_fingerprints:
            raise ValueError("Match-effect evidence requires canonical fingerprints")
        if self.schema_version == "completed_week_sporting_context.v2" and (
            not self.terminal_sporting_fingerprint
            or not self.match_effect_fingerprints
        ):
            raise ValueError("v2 completed context requires terminal match-effect evidence")
        return self

    def match_count(self, player_id: str) -> int:
        return next(
            (
                item.count
                for item in self.competitive_match_counts
                if item.player_id == player_id
            ),
            0,
        )

    @property
    def fingerprint(self) -> str:
        return _fingerprint(self.model_dump(mode="json"))


class PlayerSportingRecord(FrozenInput):
    player_id: str = Field(min_length=1)
    attributes: tuple[tuple[str, int], ...]
    potential_ovr: int = Field(ge=0, le=200)
    potential_identity: str = Field(min_length=1)
    potential_provenance: str = Field(min_length=1)
    development_timing: DevelopmentTiming
    current_form: int = Field(ge=0, le=200)
    long_term_form_norm: int = Field(ge=0, le=200)
    match_sharpness: int = Field(ge=0, le=100)
    long_term_fatigue: int = Field(ge=0, le=100)
    health_state: Literal["unsupported"] = "unsupported"

    def __deepcopy__(self, memo=None):
        # This record's large 57-attribute catalog is a tuple of immutable
        # (str, int) tuples. Isolate the model, its field dictionary and field
        # set while sharing only those deeply immutable tuple values. Fall back
        # for subclasses or noncanonical model_copy/model_construct inputs.
        attributes = self.__dict__.get('attributes')
        if (
            type(self) is PlayerSportingRecord
            and self.__pydantic_extra__ is None
            and getattr(self, '__pydantic_private__', None) is None
            and all(type(value) in (str, int) for key, value in self.__dict__.items() if key != 'attributes')
            and _immutable_copy_attributes(attributes, memo)
        ):
            result = self.__copy__()
            if memo is not None:
                memo[id(self)] = result
            return result
        return super().__deepcopy__(memo)

    @model_validator(mode="after")
    def exact_catalog(self):
        # Runs once per decoded player record (tens of thousands per Saved
        # checkpoint decode); the checks are the original ones, evaluated by
        # C-level iteration instead of a Python generator per attribute.
        attributes = self.attributes
        if tuple(map(_pair_name, attributes)) != CANONICAL_PLAYER_ATTRIBUTES:
            raise ValueError(
                "Sporting state requires exactly the canonical 57 attributes"
            )
        # The names matched the non-empty canonical catalog, so ``values`` is
        # non-empty: every value must be an exact int (bool excluded) in 0..200.
        values = tuple(map(_pair_value, attributes))
        if set(map(type, values)) != {int} or min(values) < 0 or max(values) > 200:
            raise ValueError("Canonical attributes must be integers from 0 through 200")
        pairs = _COLD_ATTRIBUTE_PAIRS.get()
        if (pairs is not None and type(self) is PlayerSportingRecord
                and "attributes" in self.model_fields_set and type(attributes) is tuple
                and all(type(item) is tuple and len(item) == 2 and type(item[0]) is str
                        for item in attributes)):
            # Full strict validation has already run. Bound the pool by the exact
            # canonical catalog and the validated integer interval (57 * 201).
            # Do not mutate an admitted model, or share models/outer tuples.
            shared = tuple(pairs.setdefault((index, value), (CANONICAL_PLAYER_ATTRIBUTES[index], value))
                           for index, value in enumerate(values))
            return self.model_copy(update={"attributes": shared})
        return self

    @property
    def ovr(self) -> int:
        # Provisional display calculation, deliberately separate from stored attributes.
        return round(sum(value for _, value in self.attributes) / len(self.attributes))

    def attribute_value(self, name: str) -> int:
        return next(value for candidate, value in self.attributes if candidate == name)


class PlayerSportingWeekState(FrozenInput):
    schema_version: Literal["player_sporting_week_state.v1"] = (
        "player_sporting_week_state.v1"
    )
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    week: RankingWeek
    players: tuple[PlayerSportingRecord, ...]
    effective_development_policy: PlayerDevelopmentPolicy = PlayerDevelopmentPolicy()
    applied_development_policy_id: str | None = None
    applied_development_policy_fingerprint: str | None = None
    completed_context_fingerprint: str = Field(min_length=1)
    source_initial_world_fingerprint: str = Field(min_length=1)
    predecessor_fingerprint: str | None = None
    stage_provenance: str = Field(min_length=1)

    @model_validator(mode="after")
    def canonical_players(self):
        ids = [player.player_id for player in self.players]
        if ids != sorted(set(ids)):
            raise ValueError("Sporting players require canonical unique identities")
        return self

    @property
    def fingerprint(self) -> str:
        return _fingerprint(self.model_dump(mode="json"))


def _fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _roll(*parts: object, modulus: int) -> int:
    value = "|".join(str(part) for part in parts)
    return (
        int.from_bytes(hashlib.blake2b(value.encode(), digest_size=8).digest(), "big")
        % modulus
    )


def weekly_player_development_update(
    predecessor: PlayerSportingWeekState,
    *,
    target: RankingWeek,
    player_ages: dict[str, int],
    context: CompletedWeekSportingContext,
) -> PlayerSportingWeekState:
    """Develop from completed-week inputs; target-week state is intentionally absent."""
    if target.ordinal != predecessor.week.ordinal + 1:
        raise ValueError("Sporting development requires consecutive weeks")
    if (context.run_id, context.branch_id, context.completed_week) != (
        predecessor.run_id,
        predecessor.branch_id,
        predecessor.week,
    ):
        raise ValueError("Completed sporting context scope or week differs")
    context_ids = {item.player_id for item in context.competitive_match_counts}
    player_ids = {player.player_id for player in predecessor.players}
    if context_ids != player_ids:
        raise ValueError(
            "Completed-week context must contain exactly the predecessor sporting roster"
        )
    # These command-local inputs do not change while developing the roster.
    # Hashing the whole roster for each attribute made this step quadratic.
    predecessor_fingerprint = predecessor.fingerprint
    context_fingerprint = context.fingerprint
    developed = []
    for player in sorted(predecessor.players, key=lambda item: item.player_id):
        age = player_ages[player.player_id]
        shifted_age = age - predecessor.effective_development_policy.timing_shift(
            player.development_timing
        )
        values = {}
        for attribute in CANONICAL_PLAYER_ATTRIBUTES:
            group = ATTRIBUTE_TO_GROUP[attribute]
            decline_age = (
                predecessor.effective_development_policy.physical_decline_age
                if group in {"Physical", "Move"}
                else predecessor.effective_development_policy.other_decline_age
            )
            direction = (
                1
                if shifted_age
                <= predecessor.effective_development_policy.growth_end_age
                else (-1 if shifted_age >= decline_age else 0)
            )
            form_adjustment = (
                player.current_form - player.long_term_form_norm
            ) * predecessor.effective_development_policy.form_influence_basis_points
            threshold = max(
                0,
                predecessor.effective_development_policy.weekly_change_basis_points
                + form_adjustment,
            )
            roll = _roll(
                predecessor.run_id,
                predecessor.branch_id,
                predecessor_fingerprint,
                predecessor.week.ordinal,
                predecessor.effective_development_policy.policy_id,
                context_fingerprint,
                player.player_id,
                attribute,
                modulus=10000,
            )
            delta = direction if roll < threshold else 0
            values[attribute] = min(
                200, max(0, player.attribute_value(attribute) + delta)
            )
        developed.append(
            player.model_copy(update={"attributes": tuple(values.items())})
        )
    return PlayerSportingWeekState(
        run_id=predecessor.run_id,
        branch_id=predecessor.branch_id,
        week=target,
        players=tuple(developed),
        effective_development_policy=predecessor.effective_development_policy,
        applied_development_policy_id=predecessor.effective_development_policy.policy_id,
        applied_development_policy_fingerprint=_fingerprint(
            predecessor.effective_development_policy.model_dump(mode="json")
        ),
        completed_context_fingerprint=context_fingerprint,
        source_initial_world_fingerprint=predecessor.source_initial_world_fingerprint,
        predecessor_fingerprint=predecessor_fingerprint,
        stage_provenance="weekly_player_development_update.v1:pre-between-week",
    )


def between_week_state_update(
    developed: PlayerSportingWeekState,
    *,
    context: CompletedWeekSportingContext,
    target_effective_development_policy: PlayerDevelopmentPolicy,
) -> PlayerSportingWeekState:
    players = []
    for player in developed.players:
        difference = player.long_term_form_norm - player.current_form
        regression = int(
            difference / developed.effective_development_policy.form_regression_divisor
        )
        if regression == 0 and difference:
            regression = 1 if difference > 0 else -1
        played = context.match_count(player.player_id)
        sharpness = player.match_sharpness
        if played == 0:
            sharpness = max(
                0,
                sharpness
                - developed.effective_development_policy.inactive_sharpness_decay,
            )
        players.append(
            player.model_copy(
                update={
                    "current_form": player.current_form + regression,
                    "match_sharpness": sharpness,
                    "long_term_fatigue": max(
                        0,
                        player.long_term_fatigue
                        - developed.effective_development_policy.fatigue_recovery,
                    ),
                }
            )
        )
    return developed.model_copy(
        update={
            "players": tuple(players),
            "effective_development_policy": target_effective_development_policy,
            "stage_provenance": "between_week_state_update.v1:post-regression-recovery;health-unsupported",
        }
    )
