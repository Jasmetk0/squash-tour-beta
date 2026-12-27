"""Explicit synthetic initial WC/RWC evidence, not an automatic policy."""

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.rankings.official import FrozenInput, RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.qualification_wild_card_authority import (
    build_qualification_wild_cards,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)

SOURCE_POLICY = "explicit-reviewed-synthetic-wc.v1"
GENERAL_SOURCE_POLICY = "explicit-reviewed-general-main-wc.v1"
FIELD_POSITION_SOURCE_POLICY = "explicit-reviewed-frozen-field-positions.v1"
FIELD_POSITION_SOURCE_POLICY_V2 = "explicit-reviewed-frozen-field-positions.v2"


class InsufficientDrawApplicantsError(ValueError):
    """Valid WC review cannot fill the initial Draw solely due to applicant shortage."""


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


def _validate_ordinal_review_fields(
    nominees: tuple[int, ...],
    reserve_order: tuple[int, ...],
    explicitly_unavailable: tuple[int, ...],
    operator_label: str,
    audit_reason: str,
) -> None:
    selected = nominees + reserve_order
    if (
        any(i < 1 for i in selected)
        or len(set(selected)) != len(selected)
        or len(set(explicitly_unavailable)) != len(explicitly_unavailable)
        or not set(explicitly_unavailable) <= set(selected)
        or not operator_label.strip()
        or operator_label != operator_label.strip()
        or not audit_reason.strip()
        or audit_reason != audit_reason.strip()
    ):
        raise ValueError("Reviewed WC field positions require unique positive ordinals and explicit audit")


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
        _validate_ordinal_review_fields(
            self.nominees, self.reserve_order, self.explicitly_unavailable,
            self.operator_label, self.audit_reason,
        )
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


class ReviewedInitialWildCardReserveEvidence(FrozenInput):
    """Immutable Draw-time proof of bounded v2 reserve assembly."""

    schema_version: Literal["reviewed_initial_wc_reserve_evidence.v1"] = "reviewed_initial_wc_reserve_evidence.v1"
    lane: Literal["main", "qualification"]
    policy_version: Literal["reviewed_initial_wc_field_positions.v2"] = "reviewed_initial_wc_field_positions.v2"
    pool_size: StrictInt = Field(ge=0)
    max_reserve_count: StrictInt = Field(ge=0, le=128)
    candidate_reserve_count: StrictInt = Field(ge=0, le=128)
    materialized_reserve_positions: tuple[StrictInt, ...] = ()
    materialized_reserve_player_ids: tuple[str, ...] = ()
    materialized_reserve_count: StrictInt = Field(ge=0, le=128)
    shortfall_count: StrictInt = Field(ge=0, le=128)
    authority_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def check_consistency(self):
        count = self.materialized_reserve_count
        if (
            len(self.materialized_reserve_positions) != count
            or len(self.materialized_reserve_player_ids) != count
            or count > self.max_reserve_count
            or self.max_reserve_count > self.candidate_reserve_count
            or self.shortfall_count != self.max_reserve_count - count
            or len(set(self.materialized_reserve_positions)) != count
            or len(set(self.materialized_reserve_player_ids)) != count
            or any(pos < 1 or pos > self.pool_size for pos in self.materialized_reserve_positions)
            or any(not pid or pid != pid.strip() for pid in self.materialized_reserve_player_ids)
        ):
            raise ValueError("Reviewed WC v2 reserve evidence is internally inconsistent")
        return self

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


class ReviewedInitialWildCardFieldPositionsV2(FrozenInput):
    """Opt-in v2 ordinal review: strict mandatory nominees, bounded draw-time reserves.

    Historical ``reviewed_initial_wc_field_positions.v1`` remains strictly unchanged.
    In v2, every nominee position must exist in the actual frozen pool and all WC
    slots must resolve to fill the whole Draw, while candidate reserve positions are
    materialized in declared order up to ``max_reserve_count`` and frozen at Draw time.
    """

    schema_version: Literal["reviewed_initial_wc_field_positions.v2"] = "reviewed_initial_wc_field_positions.v2"
    nominees: tuple[StrictInt, ...] = Field(min_length=1, max_length=128)
    reserve_order: tuple[StrictInt, ...] = Field(default=(), max_length=128)
    max_reserve_count: StrictInt = Field(ge=0, le=128)
    explicitly_unavailable: tuple[StrictInt, ...] = ()
    operator_label: str = Field(min_length=1, max_length=128)
    audit_reason: str = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def check_positions_v2(self):
        _validate_ordinal_review_fields(
            self.nominees, self.reserve_order, self.explicitly_unavailable,
            self.operator_label, self.audit_reason,
        )
        if self.max_reserve_count == 0 and self.reserve_order:
            raise ValueError("Reviewed WC v2 with max_reserve_count=0 cannot declare candidate reserve positions")
        if self.max_reserve_count > len(self.reserve_order):
            raise ValueError("Reviewed WC v2 max_reserve_count cannot exceed declared candidate reserve positions")
        return self

    def materialize_positions(self, pool) -> tuple[tuple[int, ...], tuple[int, ...]]:
        if len(set(pool)) != len(pool):
            raise ValueError("Reviewed WC frozen field contains duplicate player identities")
        if max(self.nominees) > len(pool):
            raise ValueError("Reviewed WC nominee field position is outside the actual frozen field")
        reserves = tuple(i for i in self.reserve_order if i <= len(pool))[: self.max_reserve_count]
        return reserves, self.nominees + reserves

    def materialize(self, pool, model):
        reserves, selected = self.materialize_positions(pool)
        selected_set = set(selected)
        unavailable_positions = tuple(i for i in self.explicitly_unavailable if i in selected_set)
        unavailable = set(unavailable_positions)
        return model(
            nominees=tuple(pool[i - 1] for i in self.nominees),
            reserve_order=tuple(pool[i - 1] for i in reserves),
            explicitly_available=tuple(pool[i - 1] for i in selected if i not in unavailable),
            explicitly_unavailable=tuple(pool[i - 1] for i in unavailable_positions),
            operator_label=self.operator_label,
            audit_reason=self.audit_reason,
        )

    def build_reserve_evidence(
        self,
        pool,
        *,
        lane: Literal["main", "qualification"],
        authority_fingerprint: str,
    ) -> ReviewedInitialWildCardReserveEvidence:
        reserves, _ = self.materialize_positions(pool)
        reserve_ids = tuple(pool[i - 1] for i in reserves)
        return ReviewedInitialWildCardReserveEvidence(
            lane=lane,
            pool_size=len(pool),
            max_reserve_count=self.max_reserve_count,
            candidate_reserve_count=len(self.reserve_order),
            materialized_reserve_positions=reserves,
            materialized_reserve_player_ids=reserve_ids,
            materialized_reserve_count=len(reserve_ids),
            shortfall_count=self.max_reserve_count - len(reserve_ids),
            authority_fingerprint=authority_fingerprint,
        )


PositionalWildCardReview = ReviewedInitialWildCardFieldPositions | ReviewedInitialWildCardFieldPositionsV2


def main_wc_pool(field) -> tuple[str, ...]:
    return (
        *field.direct_main_player_ids,
        *field.qualification_player_ids,
        *field.below_qualification_cut_player_ids,
    )


def qualification_wc_pool(field, main_wild_cards) -> tuple[str, ...]:
    if main_wild_cards is not None:
        return (
            *main_wild_cards.adjusted_qualification_player_ids,
            *main_wild_cards.adjusted_below_qualification_cut_player_ids,
        )
    return (*field.qualification_player_ids, *field.below_qualification_cut_player_ids)


def initial_qualification_wild_cards(spec, field, command_id, main_wild_cards, *, eligible=None, owned=None):
    """Bind the existing Q WC authority to the exact reviewed native Edition."""
    config = spec.initial_qualification_wild_cards
    if config is None:
        return None
    if isinstance(config, (ReviewedInitialWildCardFieldPositions, ReviewedInitialWildCardFieldPositionsV2)):
        pool = qualification_wc_pool(field, main_wild_cards)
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
    if len(authority.active_player_ids) != len(config.nominees):
        raise ValueError("Reviewed Qualification WC cannot fill the whole initial Draw; no fallback is inferred")
    if len(authority.qualification_player_ids) != spec.shape.qualification_entrants:
        raise InsufficientDrawApplicantsError(
            "Reviewed Qualification WC cannot fill the whole initial Draw; no fallback is inferred"
        )
    return authority


def initial_wild_cards(spec, field, command_id, *, eligible=None, owned=None):
    """Reuse the sole canonical resolver; eligibility must be provided on live Draw."""
    config = spec.initial_main_wild_cards
    if config is None:
        return None
    positional_v1 = isinstance(config, ReviewedInitialWildCardFieldPositions)
    positional_v2 = isinstance(config, ReviewedInitialWildCardFieldPositionsV2)
    if positional_v1 or positional_v2:
        if config.explicitly_unavailable:
            raise ValueError("Main WC ordinal review cannot withdraw a player from the already frozen field")
        pool = main_wc_pool(field)
        min_pool = (
            field.capacity.direct_main_slots
            + field.capacity.wild_card_slots
            + spec.shape.qualification_entrants
        )
        if positional_v2 and max(config.nominees) > len(pool) and len(pool) < min_pool:
            raise InsufficientDrawApplicantsError(
                "Reviewed WC nominee field position is outside the actual frozen field"
            )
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
    policy_id = (
        FIELD_POSITION_SOURCE_POLICY_V2 if positional_v2 else
        FIELD_POSITION_SOURCE_POLICY if positional_v1 else
        GENERAL_SOURCE_POLICY if isinstance(config, ReviewedInitialMainWildCards) else
        SOURCE_POLICY
    )
    authority = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=1, command_id=command_id,
        original_wild_card_player_ids=config.nominees, reserve_wild_card_player_ids=config.reserve_order,
        unavailable_player_ids=config.explicitly_unavailable,
        decision_week=week if isinstance(week, PrestartWeek) else RankingWeek(
            season_index=week.season_index, week=week.week,
        ),
        decision_slot_ordinal=1,
        selection_policy_id=policy_id,
        operator_label=config.operator_label, audit_reason=config.audit_reason,
    )
    if len(authority.active_wild_card_player_ids) != field.capacity.wild_card_slots:
        raise ValueError("Synthetic WC/RWC cannot fill the whole initial Draw; no fallback is inferred")
    if len(authority.adjusted_qualification_player_ids) != spec.shape.qualification_entrants:
        raise InsufficientDrawApplicantsError(
            "Synthetic WC/RWC cannot fill the whole initial Draw; no fallback is inferred"
        )
    return authority


def initial_main_wc_reserve_evidence(spec, field, wild_cards) -> ReviewedInitialWildCardReserveEvidence | None:
    """Authenticate bounded v2 Main WC reserve assembly; returns None for v1/explicit IDs."""
    config = spec.initial_main_wild_cards
    if wild_cards is None or not isinstance(config, ReviewedInitialWildCardFieldPositionsV2):
        return None
    return config.build_reserve_evidence(
        main_wc_pool(field), lane="main", authority_fingerprint=wild_cards.fingerprint,
    )


def initial_qualification_wc_reserve_evidence(
    spec, field, main_wild_cards, q_wc,
) -> ReviewedInitialWildCardReserveEvidence | None:
    """Authenticate bounded v2 Qualification WC reserve assembly; returns None for v1/explicit IDs."""
    config = spec.initial_qualification_wild_cards
    if q_wc is None or not isinstance(config, ReviewedInitialWildCardFieldPositionsV2):
        return None
    return config.build_reserve_evidence(
        qualification_wc_pool(field, main_wild_cards),
        lane="qualification",
        authority_fingerprint=q_wc.fingerprint,
    )


def attach_wc_reserve_evidence(detail: dict, spec, field, wild_cards, q_wc) -> None:
    """Attach canonical v2 reserve assembly proofs to Draw result; leaves v1 byte-identical."""
    main_evidence = initial_main_wc_reserve_evidence(spec, field, wild_cards)
    if main_evidence is not None:
        detail["initial_main_wc_reserve_evidence"] = main_evidence.model_dump(mode="json")
        detail["initial_main_wc_reserve_evidence_fingerprint"] = main_evidence.fingerprint
    q_evidence = initial_qualification_wc_reserve_evidence(spec, field, wild_cards, q_wc)
    if q_evidence is not None:
        detail["initial_qualification_wc_reserve_evidence"] = q_evidence.model_dump(mode="json")
        detail["initial_qualification_wc_reserve_evidence_fingerprint"] = q_evidence.fingerprint


def _verify_one_reserve_evidence(
    receipt_result: dict,
    evidence: ReviewedInitialWildCardReserveEvidence | None,
    *,
    payload_key: str,
    fingerprint_key: str,
) -> None:
    if evidence is None:
        if payload_key in receipt_result or fingerprint_key in receipt_result:
            raise ValueError(f"Unexpected v2 reserve evidence key: {payload_key}")
        return
    if (
        receipt_result.get(payload_key) != evidence.model_dump(mode="json")
        or receipt_result.get(fingerprint_key) != evidence.fingerprint
    ):
        raise ValueError(f"WC v2 reserve evidence differs from canonical frozen field: {payload_key}")


def verify_wc_reserve_evidence(receipt_result: dict, spec, field, wild_cards, q_wc) -> None:
    """Verify v2 reserve assembly proofs on reopen/audit/replay and reject spurious v2 keys on v1."""
    _verify_one_reserve_evidence(
        receipt_result,
        initial_main_wc_reserve_evidence(spec, field, wild_cards),
        payload_key="initial_main_wc_reserve_evidence",
        fingerprint_key="initial_main_wc_reserve_evidence_fingerprint",
    )
    _verify_one_reserve_evidence(
        receipt_result,
        initial_qualification_wc_reserve_evidence(spec, field, wild_cards, q_wc),
        payload_key="initial_qualification_wc_reserve_evidence",
        fingerprint_key="initial_qualification_wc_reserve_evidence_fingerprint",
    )


def remaining_reviewed_reserves(field, authority):
    """Exact initial availability view, not a later scheduling promise."""
    if field.fingerprint != authority.entry_field_fingerprint:
        raise ValueError("Initial reserve availability refers to another Entry Field")
    occupied = set(field.direct_main_player_ids) | set(authority.active_wild_card_player_ids)
    excluded = occupied | set(authority.unavailable_player_ids)
    return [candidate for candidate in authority.reserve_wild_card_player_ids if candidate not in excluded]


