"""Pure canonical sporting state and provisional weekly development kernels."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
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
_pair_name = itemgetter(0)
_pair_value = itemgetter(1)
_ATTRIBUTE_ROLL_META: tuple[tuple[str, bool, bytes], ...] = tuple(
    (name, ATTRIBUTE_TO_GROUP[name] in {"Physical", "Move"}, name.encode())
    for name in CANONICAL_PLAYER_ATTRIBUTES
)


@dataclass(frozen=True)
class _DevRunParams:
    week_hasher: hashlib.blake2b
    growth_end_age: int
    physical_decline_age: int
    other_decline_age: int
    weekly_change_bp: int
    form_influence_bp: int
    timing_shifts: dict[DevelopmentTiming, int]
    player_ages: dict[str, int]


@dataclass(frozen=True)
class _RecoveryPolicy:
    form_regression_divisor: int
    inactive_sharpness_decay: int
    fatigue_recovery: int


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


def _is_exact_model(obj: object, model_type: type) -> bool:
    return type(obj) is model_type and obj.__pydantic_extra__ is None


def _week_dict(week: RankingWeek) -> dict[str, int]:
    return {"season_index": week.season_index, "week": week.week}


def _bootstrap_policy_dict(bp: PlayerSportingBootstrapPolicy) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order to match sort_keys=True.
    return {
        "default_fatigue": bp.default_fatigue,
        "default_form": bp.default_form,
        "default_form_norm": bp.default_form_norm,
        "default_match_sharpness": bp.default_match_sharpness,
        "deterministic_jitter": bp.deterministic_jitter,
        "policy_id": bp.policy_id,
        "provenance": bp.provenance,
        "scale_denominator": bp.scale_denominator,
        "scale_numerator": bp.scale_numerator,
    }


def _policy_dict(policy: PlayerDevelopmentPolicy) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order to match sort_keys=True.
    return {
        "bootstrap_policy": _bootstrap_policy_dict(policy.bootstrap_policy),
        "early_bloomer_shift_years": policy.early_bloomer_shift_years,
        "fatigue_recovery": policy.fatigue_recovery,
        "form_influence_basis_points": policy.form_influence_basis_points,
        "form_regression_divisor": policy.form_regression_divisor,
        "growth_end_age": policy.growth_end_age,
        "inactive_sharpness_decay": policy.inactive_sharpness_decay,
        "late_bloomer_shift_years": policy.late_bloomer_shift_years,
        "other_decline_age": policy.other_decline_age,
        "physical_decline_age": policy.physical_decline_age,
        "policy_id": policy.policy_id,
        "provenance": policy.provenance,
        "standard_shift_years": policy.standard_shift_years,
        "weekly_change_basis_points": policy.weekly_change_basis_points,
    }


def _record_dict(player: PlayerSportingRecord) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order to match sort_keys=True.
    return {
        "attributes": player.attributes,
        "current_form": player.current_form,
        "development_timing": player.development_timing,
        "health_state": player.health_state,
        "long_term_fatigue": player.long_term_fatigue,
        "long_term_form_norm": player.long_term_form_norm,
        "match_sharpness": player.match_sharpness,
        "player_id": player.player_id,
        "potential_identity": player.potential_identity,
        "potential_ovr": player.potential_ovr,
        "potential_provenance": player.potential_provenance,
    }


def _context_dict(ctx: CompletedWeekSportingContext) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order to match sort_keys=True.
    return {
        "branch_id": ctx.branch_id,
        "competitive_match_counts": [
            {"count": item.count, "player_id": item.player_id}
            for item in ctx.competitive_match_counts
        ],
        "completed_week": _week_dict(ctx.completed_week),
        "match_effect_fingerprints": ctx.match_effect_fingerprints,
        "provenance": ctx.provenance,
        "run_id": ctx.run_id,
        "schema_version": ctx.schema_version,
        "source_fingerprints": ctx.source_fingerprints,
        "terminal_sporting_fingerprint": ctx.terminal_sporting_fingerprint,
    }


def _week_state_dict(state: PlayerSportingWeekState) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order to match sort_keys=True.
    return {
        "applied_development_policy_fingerprint": state.applied_development_policy_fingerprint,
        "applied_development_policy_id": state.applied_development_policy_id,
        "branch_id": state.branch_id,
        "completed_context_fingerprint": state.completed_context_fingerprint,
        "effective_development_policy": _policy_dict(state.effective_development_policy),
        "players": [_record_dict(player) for player in state.players],
        "predecessor_fingerprint": state.predecessor_fingerprint,
        "run_id": state.run_id,
        "schema_version": state.schema_version,
        "source_initial_world_fingerprint": state.source_initial_world_fingerprint,
        "stage_provenance": state.stage_provenance,
        "week": _week_dict(state.week),
    }


def _sorted_fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


def _has_exact_context_models(ctx: CompletedWeekSportingContext) -> bool:
    if not _is_exact_model(ctx, CompletedWeekSportingContext):
        return False
    if not _is_exact_model(ctx.completed_week, RankingWeek):
        return False
    return all(_is_exact_model(item, CompetitiveMatchCount) for item in ctx.competitive_match_counts)


def _has_exact_state_models(state: PlayerSportingWeekState) -> bool:
    if not _is_exact_model(state, PlayerSportingWeekState):
        return False
    policy = state.effective_development_policy
    if not _is_exact_model(state.week, RankingWeek):
        return False
    if not _is_exact_model(policy, PlayerDevelopmentPolicy):
        return False
    if not _is_exact_model(policy.bootstrap_policy, PlayerSportingBootstrapPolicy):
        return False
    return all(_is_exact_model(player, PlayerSportingRecord) for player in state.players)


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
        if _has_exact_context_models(self):
            return _sorted_fingerprint(_context_dict(self))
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
        if _has_exact_state_models(self):
            return _sorted_fingerprint(_week_state_dict(self))
        return _fingerprint(self.model_dump(mode="json"))


def _fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _roll(*parts: object, modulus: int) -> int:
    value = "|".join(map(str, parts))
    return (
        int.from_bytes(hashlib.blake2b(value.encode(), digest_size=8).digest(), "big")
        % modulus
    )


def _direction_for(shifted_age: int, growth_end_age: int, decline_age: int) -> int:
    if shifted_age <= growth_end_age:
        return 1
    return -1 if shifted_age >= decline_age else 0


def _clamp_attr(value: int) -> int:
    if value < 0:
        return 0
    return min(value, 200)


def _develop_guaranteed(
    player: PlayerSportingRecord, attrs: tuple[tuple[str, int], ...], dirs: tuple[int, int]
) -> tuple[tuple[str, int], ...] | None:
    phys_dir, other_dir = dirs
    changed = False
    updated: list[tuple[str, int]] = []
    for (attr_name, old_val), (name, is_phys, _) in zip(attrs, _ATTRIBUTE_ROLL_META):
        base_val = old_val if attr_name == name else player.attribute_value(name)
        direction = phys_dir if is_phys else other_dir
        new_val = _clamp_attr(base_val + direction) if direction else base_val
        if new_val != base_val:
            changed = True
        updated.append((name, new_val))
    return tuple(updated) if changed else None


def _develop_rolled(
    player: PlayerSportingRecord,
    params: _DevRunParams,
    dirs: tuple[int, int],
    threshold: int,
) -> tuple[tuple[str, int], ...] | None:
    phys_dir, other_dir = dirs
    player_hasher = params.week_hasher.copy()
    player_hasher.update(f"{player.player_id}|".encode())
    h_copy = player_hasher.copy
    from_bytes = int.from_bytes
    changed = False
    updated: list[tuple[str, int]] = []
    for (attr_name, old_val), (name, is_phys, name_bytes) in zip(
        player.attributes, _ATTRIBUTE_ROLL_META
    ):
        base_val = old_val if attr_name == name else player.attribute_value(name)
        direction = phys_dir if is_phys else other_dir
        if direction == 0:
            updated.append((name, base_val))
            continue
        attr_h = h_copy()
        attr_h.update(name_bytes)
        new_val = (
            _clamp_attr(base_val + direction)
            if from_bytes(attr_h.digest(), "big") % 10000 < threshold
            else base_val
        )
        changed = changed or (new_val != base_val)
        updated.append((name, new_val))
    return tuple(updated) if changed else None


def _develop_noncanonical_player(
    player: PlayerSportingRecord, params: _DevRunParams, phys_dir: int, other_dir: int
) -> tuple[tuple[str, int], ...] | None:
    threshold = max(
        0,
        params.weekly_change_bp
        + (player.current_form - player.long_term_form_norm) * params.form_influence_bp,
    )
    player_hasher = None
    if threshold < 10000:
        player_hasher = params.week_hasher.copy()
        player_hasher.update(f"{player.player_id}|".encode())
    updated = []
    changed = False
    for name, is_phys, name_bytes in _ATTRIBUTE_ROLL_META:
        base_val = player.attribute_value(name)
        direction = phys_dir if is_phys else other_dir
        new_val = _noncanonical_step(base_val, direction, threshold, (player_hasher, name_bytes))
        if new_val != base_val:
            changed = True
        updated.append((name, new_val))
    return tuple(updated) if changed else None


def _noncanonical_step(
    base_val: int, direction: int, threshold: int, hash_ctx: tuple[hashlib.blake2b | None, bytes]
) -> int:
    if direction == 0:
        return base_val
    hasher, name_bytes = hash_ctx
    if hasher is not None:
        attr_h = hasher.copy()
        attr_h.update(name_bytes)
        if int.from_bytes(attr_h.digest(), "big") % 10000 >= threshold:
            return base_val
    return _clamp_attr(base_val + direction)


def _develop_player_attributes(
    player: PlayerSportingRecord, params: _DevRunParams
) -> tuple[tuple[str, int], ...] | None:
    shifted_age = params.player_ages[player.player_id] - params.timing_shifts[player.development_timing]
    phys_dir = _direction_for(shifted_age, params.growth_end_age, params.physical_decline_age)
    other_dir = _direction_for(shifted_age, params.growth_end_age, params.other_decline_age)
    threshold = max(
        0,
        params.weekly_change_bp
        + (player.current_form - player.long_term_form_norm) * params.form_influence_bp,
    )
    if threshold == 0:
        return None
    if phys_dir == 0 and other_dir == 0:
        return None
    attrs = player.attributes
    if len(attrs) != len(_ATTRIBUTE_ROLL_META):
        return _develop_noncanonical_player(player, params, phys_dir, other_dir)
    if threshold >= 10000:
        return _develop_guaranteed(player, attrs, (phys_dir, other_dir))
    return _develop_rolled(player, params, (phys_dir, other_dir), threshold)


def _validate_development_inputs(
    predecessor: PlayerSportingWeekState,
    target: RankingWeek,
    context: CompletedWeekSportingContext,
) -> None:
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


def _policy_fingerprint(policy: PlayerDevelopmentPolicy) -> str:
    if _is_exact_model(policy, PlayerDevelopmentPolicy) and _is_exact_model(
        policy.bootstrap_policy, PlayerSportingBootstrapPolicy
    ):
        return _sorted_fingerprint(_policy_dict(policy))
    return _fingerprint(policy.model_dump(mode="json"))


def _build_dev_params(
    predecessor: PlayerSportingWeekState,
    predecessor_fingerprint: str,
    context_fingerprint: str,
    player_ages: dict[str, int],
) -> _DevRunParams:
    policy = predecessor.effective_development_policy
    prefix = (
        f"{predecessor.run_id}|{predecessor.branch_id}|{predecessor_fingerprint}|"
        f"{predecessor.week.ordinal}|{policy.policy_id}|{context_fingerprint}|"
    )
    return _DevRunParams(
        week_hasher=hashlib.blake2b(prefix.encode(), digest_size=8),
        growth_end_age=policy.growth_end_age,
        physical_decline_age=policy.physical_decline_age,
        other_decline_age=policy.other_decline_age,
        weekly_change_bp=policy.weekly_change_basis_points,
        form_influence_bp=policy.form_influence_basis_points,
        timing_shifts={
            "Early Bloomer": policy.early_bloomer_shift_years,
            "Standard": policy.standard_shift_years,
            "Late Bloomer": policy.late_bloomer_shift_years,
        },
        player_ages=player_ages,
    )


def weekly_player_development_update(
    predecessor: PlayerSportingWeekState,
    *,
    target: RankingWeek,
    player_ages: dict[str, int],
    context: CompletedWeekSportingContext,
) -> PlayerSportingWeekState:
    """Develop from completed-week inputs; target-week state is intentionally absent."""
    _validate_development_inputs(predecessor, target, context)
    # These command-local inputs do not change while developing the roster.
    # Hashing the whole roster for each attribute made this step quadratic.
    predecessor_fingerprint = predecessor.fingerprint
    context_fingerprint = context.fingerprint
    policy = predecessor.effective_development_policy
    params = _build_dev_params(
        predecessor, predecessor_fingerprint, context_fingerprint, player_ages
    )
    developed = []
    for player in sorted(predecessor.players, key=lambda item: item.player_id):
        updated_attrs = _develop_player_attributes(player, params)
        if updated_attrs is None:
            developed.append(player)
        else:
            developed.append(player.model_copy(update={"attributes": updated_attrs}))
    return PlayerSportingWeekState(
        run_id=predecessor.run_id,
        branch_id=predecessor.branch_id,
        week=target,
        players=tuple(developed),
        effective_development_policy=policy,
        applied_development_policy_id=policy.policy_id,
        applied_development_policy_fingerprint=_policy_fingerprint(policy),
        completed_context_fingerprint=context_fingerprint,
        source_initial_world_fingerprint=predecessor.source_initial_world_fingerprint,
        predecessor_fingerprint=predecessor_fingerprint,
        stage_provenance="weekly_player_development_update.v1:pre-between-week",
    )


def _recover_player(
    player: PlayerSportingRecord, played: int, policy: _RecoveryPolicy
) -> PlayerSportingRecord:
    difference = player.long_term_form_norm - player.current_form
    regression = int(difference / policy.form_regression_divisor)
    if regression == 0 and difference:
        regression = 1 if difference > 0 else -1
    new_form = player.current_form + regression
    new_sharpness = player.match_sharpness
    if played == 0:
        new_sharpness = max(0, new_sharpness - policy.inactive_sharpness_decay)
    new_fatigue = max(0, player.long_term_fatigue - policy.fatigue_recovery)
    if (new_form, new_sharpness, new_fatigue) == (
        player.current_form,
        player.match_sharpness,
        player.long_term_fatigue,
    ):
        return player
    return player.model_copy(
        update={
            "current_form": new_form,
            "match_sharpness": new_sharpness,
            "long_term_fatigue": new_fatigue,
        }
    )


def between_week_state_update(
    developed: PlayerSportingWeekState,
    *,
    context: CompletedWeekSportingContext,
    target_effective_development_policy: PlayerDevelopmentPolicy,
) -> PlayerSportingWeekState:
    source_policy = developed.effective_development_policy
    recovery = _RecoveryPolicy(
        form_regression_divisor=source_policy.form_regression_divisor,
        inactive_sharpness_decay=source_policy.inactive_sharpness_decay,
        fatigue_recovery=source_policy.fatigue_recovery,
    )
    match_counts = {item.player_id: item.count for item in context.competitive_match_counts}
    players = tuple(
        _recover_player(player, match_counts.get(player.player_id, 0), recovery)
        for player in developed.players
    )
    return developed.model_copy(
        update={
            "players": players,
            "effective_development_policy": target_effective_development_policy,
            "stage_provenance": "between_week_state_update.v1:post-regression-recovery;health-unsupported",
        }
    )
