"""Explicit synthetic initial WC/RWC evidence, not an automatic policy."""

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.rankings.official import FrozenInput, RankingWeek
from beta_engine.domain.tournaments.qualification_wild_card_authority import build_qualification_wild_cards
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)

SOURCE_POLICY = "explicit-reviewed-synthetic-wc.v1"
GENERAL_SOURCE_POLICY = "explicit-reviewed-general-main-wc.v1"
FIELD_POSITION_SOURCE_POLICY = "explicit-reviewed-frozen-field-positions.v1"


class SyntheticInitialWildCards(FrozenInput):
    schema_version: Literal["synthetic_initial_wild_cards.v1"] = "synthetic_initial_wild_cards.v1"
    nominees: tuple[str, ...] = Field(min_length=1, max_length=1)
    reserve_order: tuple[str, ...] = Field(min_length=1, max_length=16)
    explicitly_available: tuple[str, ...] = Field(min_length=1, max_length=17)
    explicitly_unavailable: tuple[str, ...] = Field(default=(), max_length=16)
    operator_label: str = Field(min_length=1, max_length=128)
    audit_reason: str = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def validate_order_and_availability(self):
        participants = (*self.nominees, *self.reserve_order)
        classified = (*self.explicitly_available, *self.explicitly_unavailable)
        if (
            any(not pid or len(pid) > 128 or pid.strip() != pid for pid in (*participants, *classified))
            or len(set(participants)) != len(participants)
            or len(set(classified)) != len(classified)
            or set(participants) != set(classified)
            or self.operator_label != self.operator_label.strip() or self.audit_reason != self.audit_reason.strip()
        ):
            raise ValueError("Synthetic WC/RWC requires unique reviewed nominations, reserve order and explicit availability")
        return self


class ReviewedInitialMainWildCards(SyntheticInitialWildCards):
    """General full-field Main WC allocations, explicitly reviewed, not tournament AI."""

    schema_version: Literal["reviewed_initial_main_wild_cards.v1"] = "reviewed_initial_main_wild_cards.v1"
    nominees: tuple[str, ...] = Field(min_length=1, max_length=127)
    reserve_order: tuple[str, ...] = Field(default=(), max_length=128)
    explicitly_available: tuple[str, ...] = Field(min_length=1, max_length=255)
    explicitly_unavailable: tuple[str, ...] = Field(default=(), max_length=254)


class ReviewedInitialQualificationWildCards(ReviewedInitialMainWildCards):
    """Explicit nomination availability, not withdrawal of an ordinary application."""

    schema_version: Literal["reviewed_initial_qualification_wild_cards.v1"] = "reviewed_initial_qualification_wild_cards.v1"
    nominees: tuple[str, ...] = Field(min_length=1, max_length=128)
    explicitly_available: tuple[str, ...] = Field(min_length=1, max_length=256)
    explicitly_unavailable: tuple[str, ...] = Field(default=(), max_length=255)


class ReviewedInitialWildCardFieldPositions(FrozenInput):
    """Opt-in ordinal review on the actual frozen field, not a calibrated sporting AI.

    Main positions refer to direct Main followed by the frozen Q/below-cut pool.
    Q positions refer to the Q/below-cut pool after Main WC resolution.
    One-based positions and the entire order are explicitly configured.
    """

    schema_version: Literal["reviewed_initial_wc_field_positions.v1"] = "reviewed_initial_wc_field_positions.v1"
    nominees: tuple[StrictInt, ...] = Field(min_length=1, max_length=128)
    reserve_order: tuple[StrictInt, ...] = Field(default=(), max_length=128)
    explicitly_unavailable: tuple[StrictInt, ...] = ()
    operator_label: str = Field(min_length=1, max_length=128)
    audit_reason: str = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def check_positions(self):
        selected = self.nominees + self.reserve_order
        unavailable = self.explicitly_unavailable
        if (any(i < 1 for i in selected) or len(set(selected)) != len(selected)
                or len(set(unavailable)) != len(unavailable) or not set(unavailable) <= set(selected)
                or not self.operator_label.strip() or self.operator_label != self.operator_label.strip()
                or not self.audit_reason.strip() or self.audit_reason != self.audit_reason.strip()):
            raise ValueError("Reviewed WC field positions require unique positive ordinals and explicit audit")
        return self

    def materialize(self, pool, model):
        selected = self.nominees + self.reserve_order
        if max(selected) > len(pool) or len(set(pool)) != len(pool):
            raise ValueError("Reviewed WC field position is outside the actual frozen field")
        unavailable = set(self.explicitly_unavailable)
        return model(
            nominees=tuple(pool[i - 1] for i in self.nominees),
            reserve_order=tuple(pool[i - 1] for i in self.reserve_order),
            explicitly_available=tuple(pool[i - 1] for i in selected if i not in unavailable),
            explicitly_unavailable=tuple(pool[i - 1] for i in self.explicitly_unavailable),
            operator_label=self.operator_label,
            audit_reason=self.audit_reason,
        )


def initial_qualification_wild_cards(spec, field, command_id, main_wild_cards, *, eligible=None, owned=None):
    """Bind the existing Q WC authority to the exact reviewed native Edition."""
    config = spec.initial_qualification_wild_cards
    if config is None:
        return None
    if isinstance(config, ReviewedInitialWildCardFieldPositions):
        pool = ((*main_wild_cards.adjusted_qualification_player_ids, *main_wild_cards.adjusted_below_qualification_cut_player_ids)
                if main_wild_cards is not None else
                (*field.qualification_player_ids, *field.below_qualification_cut_player_ids))
        config = config.materialize(pool, ReviewedInitialQualificationWildCards)
    participants = set(config.nominees + config.reserve_order)
    if owned is not None and not participants <= owned:
        raise ValueError("Qualification WC review names someone outside the owned Run")
    if eligible is not None and not set(config.explicitly_available) <= eligible:
        raise ValueError("Qualification WC availability disagrees with the eligible professional roster")
    authority = build_qualification_wild_cards(
        field=field, main_wild_cards=main_wild_cards, field_sequence=1, command_id=command_id,
        slot_count=len(config.nominees), original_player_ids=config.nominees,
        reserve_player_ids=config.reserve_order, unavailable_nominee_ids=config.explicitly_unavailable,
    )
    if (len(authority.active_player_ids) != len(config.nominees)
            or len(authority.qualification_player_ids) != spec.shape.qualification_entrants):
        raise ValueError("Reviewed Qualification WC cannot fill the whole initial Draw; no fallback is inferred")
    return authority


def initial_wild_cards(spec, field, command_id, *, eligible=None, owned=None):
    """Reuse the sole canonical resolver; eligibility must be provided on live Draw."""
    config = spec.initial_main_wild_cards
    if config is None:
        return None
    positional = isinstance(config, ReviewedInitialWildCardFieldPositions)
    if positional:
        if config.explicitly_unavailable:
            raise ValueError("Main WC ordinal review cannot withdraw a player from the already frozen field")
        pool = (*field.direct_main_player_ids, *field.qualification_player_ids, *field.below_qualification_cut_player_ids)
        config = config.materialize(pool, ReviewedInitialMainWildCards)
    participants = set(config.nominees + config.reserve_order)
    if owned is not None and not participants <= owned:
        raise ValueError("Synthetic WC/RWC review names someone outside the owned Run")
    if eligible is not None and not set(config.explicitly_available) <= eligible:
        raise ValueError("Synthetic WC/RWC availability claim disagrees with the eligible professional roster")
    frozen_field = set(field.direct_main_player_ids) | set(field.qualification_player_ids) | set(
        field.below_qualification_cut_player_ids
    )
    if frozen_field.intersection(config.explicitly_unavailable):
        raise ValueError("Synthetic initial field still contains explicitly unavailable WC/RWC candidates")
    week = spec.draw_week
    authority = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=1, command_id=command_id,
        original_wild_card_player_ids=config.nominees, reserve_wild_card_player_ids=config.reserve_order,
        unavailable_player_ids=config.explicitly_unavailable,
        decision_week=week if isinstance(week, PrestartWeek) else RankingWeek(
            season_index=week.season_index, week=week.week,
        ),
        decision_slot_ordinal=1,
        selection_policy_id=(FIELD_POSITION_SOURCE_POLICY if positional else
                             GENERAL_SOURCE_POLICY if isinstance(config, ReviewedInitialMainWildCards) else SOURCE_POLICY),
        operator_label=config.operator_label, audit_reason=config.audit_reason,
    )
    if (
        len(authority.active_wild_card_player_ids) != field.capacity.wild_card_slots
        or len(authority.adjusted_qualification_player_ids) != spec.shape.qualification_entrants
    ):
        raise ValueError("Synthetic WC/RWC cannot fill the whole initial Draw; no fallback is inferred")
    return authority


def remaining_reviewed_reserves(field, authority):
    """Exact initial availability view, not a later scheduling promise."""
    if field.fingerprint != authority.entry_field_fingerprint:
        raise ValueError("Initial reserve availability refers to another Entry Field")
    occupied = set(field.direct_main_player_ids) | set(authority.active_wild_card_player_ids)
    excluded = occupied | set(authority.unavailable_player_ids)
    return [candidate for candidate in authority.reserve_wild_card_player_ids if candidate not in excluded]
