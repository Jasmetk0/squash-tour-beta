"""Run/Branch-owned immutable inputs for canonical tournament draw generation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Literal

if TYPE_CHECKING:
    from beta_engine.domain.tournaments.phase_rankings import DrawPublications
    from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority

from pydantic import Field, model_validator

from beta_engine.domain.canonical_records import ascii_model_hash
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryField,
    TournamentEntryFieldCapacity,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
)


from beta_engine.domain.tournaments.qualification_wild_card_authority import (
    QualificationWildCardAuthority, require_resolved_main,
)


DrawInputSchemaVersion = Literal[
    "tournament_draw_input_authority.v1",
    "tournament_draw_input_authority.v2",
    "tournament_draw_input_authority.v3",
    "tournament_draw_input_authority.v4",
    "tournament_draw_input_authority.v5",
    "tournament_draw_input_authority.v6",
    "tournament_draw_input_authority.v7",
    "tournament_draw_input_authority.v8",
    "tournament_draw_input_authority.v9",
    "tournament_draw_input_authority.v10",
    "tournament_draw_input_authority.v11",
    "tournament_draw_input_authority.v12",
    "tournament_draw_input_authority.v13",
    "tournament_draw_input_authority.v14",
    "tournament_draw_input_authority.q_wc_repair.v1",
]

Q_WC_REPAIR_DRAW_INPUT_SCHEMA: Final[str] = "tournament_draw_input_authority.q_wc_repair.v1"

Q_WC_DRAW_INPUT_SCHEMAS = frozenset(
    {
        "tournament_draw_input_authority.v13",
        Q_WC_REPAIR_DRAW_INPUT_SCHEMA,
    }
)


def _q_wc_carry_fields(
    previous: "TournamentDrawInputAuthority",
    *,
    removed_from_q: str | None = None,
) -> dict[str, object]:
    if previous.schema_version not in Q_WC_DRAW_INPUT_SCHEMAS:
        return {}
    q_wc_players = (
        tuple(p for p in previous.qualification_wild_card_player_ids if p != removed_from_q)
        if removed_from_q is not None
        else previous.qualification_wild_card_player_ids
    )
    return {
        "qualification_wild_card_authority_fingerprint": (
            previous.qualification_wild_card_authority_fingerprint
        ),
        "qualification_wild_card_player_ids": q_wc_players,
        "qualification_wild_card_slot_count": previous.qualification_wild_card_slot_count,
    }


def _validate_q_wc_repair_draw_input(model: "TournamentDrawInputAuthority") -> None:
    """Validate post-draw repaired Qualification-WC Draw Input q_wc_repair.v1 strictly."""
    qualification_section_capacity(model.capacity)
    q_wc = model.qualification_wild_card_player_ids
    if (
        model.source_kind != "ranking_snapshot"
        or model.qualification_wild_card_authority_fingerprint is None
        or not 0 < model.qualification_wild_card_slot_count <= model.capacity.qualification_draw_size
        or len(q_wc) > model.qualification_wild_card_slot_count
        or len(set(q_wc)) != len(q_wc)
        or not set(q_wc) <= set(model.qualification_player_ids)
        or len(model.qualification_player_ids) > model.capacity.qualification_draw_size
    ):
        raise ValueError("Draw Input q_wc_repair.v1 requires valid Qualification WC repair evidence")
    if not (
        model.post_draw_wild_card_repair_fingerprints
        or model.lucky_loser_placeholder_ids
        or model.replacement_source_authority_fingerprints
    ):
        raise ValueError("Draw Input q_wc_repair.v1 requires post-draw repair lineage")
    if model.post_draw_wild_card_repair_fingerprints and model.wild_card_authority_fingerprint is None:
        raise ValueError("Draw Input q_wc_repair.v1 post-draw WC repair requires base WC authority")
    if len(set(model.replacement_source_authority_fingerprints)) != len(
        model.replacement_source_authority_fingerprints
    ):
        raise ValueError("Replacement-source authority lineage cannot contain duplicates")
    if model.released_wild_card_slot_ordinals:
        if not model.replacement_source_authority_fingerprints:
            raise ValueError("Draw Input q_wc_repair.v1 released WC slots require source authority lineage")
        if tuple(sorted(set(model.released_wild_card_slot_ordinals))) != model.released_wild_card_slot_ordinals:
            raise ValueError("Released WC-slot ordinals must be sorted and unique")
        if any(
            ordinal < 1 or ordinal > model.capacity.wild_card_slots
            for ordinal in model.released_wild_card_slot_ordinals
        ):
            raise ValueError("Released WC-slot ordinal is outside reserved WC capacity")
    if len(set(model.released_qualifier_placeholder_ids)) != len(model.released_qualifier_placeholder_ids):
        raise ValueError("Released Q-placeholder identities must be unique")
    if not set(model.released_qualifier_placeholder_ids).issubset(set(model.qualifier_placeholder_ids)):
        raise ValueError("Released Q-placeholder identity is outside frozen Q links")
    expected_main_occupants = (
        len(model.direct_main_player_ids)
        + len(model.wild_card_player_ids)
        + len(model.qualifier_placeholder_ids)
        - len(model.released_qualifier_placeholder_ids)
        + len(model.lucky_loser_placeholder_ids)
        + model.late_bye_count
        + model.capacity.bye_slots
    )
    if expected_main_occupants != model.capacity.main_draw_size:
        raise ValueError("Draw Input q_wc_repair.v1 must preserve full Main physical occupancy")


def canonical_classic_seed_count(*, bracket_capacity: int, actual_player_count: int) -> int:
    """Master §15.2 seed-count rule for one classic elimination bracket."""

    if bracket_capacity < 2 or bracket_capacity & (bracket_capacity - 1):
        raise ValueError("Classic tournament bracket capacity must be a power of two")
    if actual_player_count < 0 or actual_player_count > bracket_capacity:
        raise ValueError("Actual player count must fit inside bracket capacity")
    return min(actual_player_count, max(1, bracket_capacity // 4))


def qualification_section_capacity(
    capacity: TournamentEntryFieldCapacity, *, pad_sections: bool = False,
) -> int:
    """Physical Q section capacity; v12 keeps admission size separate from BYEs.

    Historical versions require already-binary sections. Padding is explicit so
    old Saved inputs and their deterministic seeds never change interpretation.
    """
    if capacity.qualifier_spots < 1:
        raise ValueError("Qualification draw requires at least one qualifier section")
    if capacity.qualification_draw_size % capacity.qualifier_spots:
        raise ValueError("Qualification capacity must divide evenly across qualifier sections")
    size = capacity.qualification_draw_size // capacity.qualifier_spots
    if size < 2:
        raise ValueError("Qualification section requires at least two entrant places")
    if pad_sections:
        size = 1 << (size - 1).bit_length()
        if size > 128:
            raise ValueError("Padded Qualification section exceeds supported bracket capacity")
    elif size & (size - 1):
        raise ValueError("Each classic Qualification section must have power-of-two capacity")
    return size


def requires_padded_qualification_sections(capacity: TournamentEntryFieldCapacity) -> bool:
    """Select the new contract only for evenly split non-binary Q sections."""
    if not capacity.qualifier_spots or not capacity.qualification_draw_size:
        return False
    if capacity.qualification_draw_size % capacity.qualifier_spots:
        return False
    size = capacity.qualification_draw_size // capacity.qualifier_spots
    return size >= 2 and bool(size & (size - 1))


def canonical_qualification_seed_count(
    *, capacity: TournamentEntryFieldCapacity, actual_player_count: int,
    pad_sections: bool = False,
) -> int:
    """Total global seed pool across equal Master §15.6 Qualification sections."""
    if capacity.qualification_draw_size == 0:
        if capacity.qualifier_spots != 0:
            raise ValueError("Qualification qualifier spots require Qualification draw capacity")
        return 0
    if actual_player_count < capacity.qualifier_spots:
        raise ValueError("Qualification requires at least one real player per Q section")
    if pad_sections and actual_player_count > capacity.qualification_draw_size:
        raise ValueError("Qualification player count exceeds the source admission capacity")
    section_capacity = qualification_section_capacity(capacity, pad_sections=pad_sections)
    maximum_seed_pool = capacity.qualifier_spots * max(1, section_capacity // 4)
    return min(actual_player_count, maximum_seed_pool)


TEMPLATE_DRAW = "tournament_draw_input_authority.v14"


class MainSeedBinding(FrozenInput):
    """Edition-scoped witness for an opt-in reduction of the Main seed tiers."""

    policy: Literal["template-count.v1"]
    edition_id: str = Field(min_length=1, max_length=160)
    format_json: str = Field(min_length=1, max_length=16384)

    def checked_count(self, rule, *, entrants, wild_cards):
        from beta_engine.domain.tournaments.ordinary_knockout_template import OrdinaryKnockoutTemplate

        fmt = OrdinaryKnockoutTemplate.model_validate_json(self.format_json)
        if (self.policy != "template-count.v1" or fmt.main_seed_policy != self.policy
                or self.edition_id != rule.edition_id or fmt.fingerprint != rule.format_fingerprint
                or (fmt.template_id, fmt.revision) != (rule.template_id, rule.revision)):
            raise ValueError("MAIN_SEED_SELECTION_MISMATCH")
        if (fmt.main_entrants != entrants or fmt.main_wild_cards != wild_cards
                or fmt.qualification_seed_policy != rule.policy
                or fmt.qualification_seeds != rule.seed_count or fmt.qualification_wild_cards != rule.wild_cards):
            raise ValueError("MAIN_SEED_GEOMETRY_MISMATCH")
        return fmt.main_seeds


QualificationFillPolicy = Literal["initial-byes.v1"]


class QualificationSeedRule(FrozenInput):
    """Exact seed selection for equal binary sections. Full occupancy by default."""

    policy: Literal["template-count.v2"]
    edition_id: str = Field(min_length=1, max_length=160)
    template_id: str = Field(min_length=1, max_length=160)
    revision: int = Field(ge=1, strict=True)
    format_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    seed_count: int = Field(ge=1, strict=True)
    wild_cards: int = Field(ge=0, strict=True)

    main_binding: MainSeedBinding | None = Field(default=None, exclude_if=lambda value: value is None)

    qualification_fill_policy: QualificationFillPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )

    def accepts_field(self, actual: int, capacity: int) -> bool:
        # Keep at least one played first-round match and all protected seed layers.
        return actual == capacity or (
            self.qualification_fill_policy == "initial-byes.v1"
            and not self.wild_cards and capacity // 2 < actual < capacity
            and actual >= self.seed_count
        )

    def main_count(self, default, *, entrants, wild_cards):
        if self.main_binding is None:
            return default
        return self.main_binding.checked_count(self, entrants=entrants, wild_cards=wild_cards)

    def check_geometry(self, *, event_id, sections, players, wild_cards):
        if self.edition_id != event_id or self.wild_cards != wild_cards:
            raise ValueError("Q_SEED_SOURCE_MISMATCH")
        if not 2 <= sections <= 128 or players % sections or self.seed_count % sections:
            raise ValueError("Q_SEED_COMPLETE_LAYERS_REQUIRED")
        size = players // sections
        if self.qualification_fill_policy and (wild_cards or size < 4):
            raise ValueError("Q_BYES_UNSUPPORTED_GEOMETRY")
        if self.main_binding is not None:
            from beta_engine.domain.tournaments.ordinary_knockout_template import OrdinaryKnockoutTemplate

            fmt = OrdinaryKnockoutTemplate.model_validate_json(self.main_binding.format_json)
            if fmt.qualification_sections != (size,) * sections:
                raise ValueError("MAIN_SEED_SECTIONS_MISMATCH")
        if not 2 <= size <= 128 or size & (size - 1) or self.seed_count > players // 2:
            raise ValueError("Q_SEED_BINARY_PROTECTED_LAYERS_REQUIRED")


class TournamentDrawInputAuthority(FrozenInput):
    """Frozen canonical field/source inputs at the pre-draw commitment boundary.

    The source is either the ordinary Tournament Ranking Snapshot authority or the
    dedicated Finals participant/Race authority. This object deliberately does not
    invent bracket placement, Wild Card selection, Lucky Loser, Final Commitment or
    Week Tournament Lock policy. It freezes only inputs already resolved by earlier
    authoritative stages so a later bracket generator cannot fall back to mutable
    legacy Entry/Draw files.
    """

    schema_version: DrawInputSchemaVersion = "tournament_draw_input_authority.v1"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    committed_by_command_id: str = Field(min_length=1, max_length=128)
    draw_seed: int
    main_seed_count: int = Field(ge=0)
    qualification_seed_count: int = Field(ge=0)
    qualification_seed_rule: QualificationSeedRule | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    qualification_initial_byes: int | None = Field(
        default=None, ge=0, strict=True, exclude_if=lambda value: value is None,
    )
    field_sequence: int = Field(ge=1)
    capacity: TournamentEntryFieldCapacity
    source_kind: Literal[
        "ranking_snapshot",
        "finals_participant_selection",
        "finals_effective_participant_state",
    ] = Field(
        default="ranking_snapshot",
        exclude_if=lambda value: value == "ranking_snapshot",
    )
    tournament_ranking_authority_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    ranking_snapshot_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    finals_participant_selection_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    finals_effective_participant_state_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    finals_race_snapshot_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    tournament_format_authority_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    finals_target_season_index: int | None = Field(
        default=None,
        ge=0,
        le=49,
        exclude_if=lambda value: value is None,
    )
    entry_field_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    wild_card_authority_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    post_draw_wild_card_repair_fingerprints: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    direct_main_player_ids: tuple[str, ...]
    wild_card_player_ids: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    qualification_player_ids: tuple[str, ...]
    qualification_wild_card_authority_fingerprint: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$", exclude_if=lambda value: value is None,
    )
    qualification_wild_card_player_ids: tuple[str, ...] = Field(
        default=(), exclude_if=lambda value: not value,
    )
    qualification_wild_card_slot_count: int = Field(
        default=0, ge=0, exclude_if=lambda value: value == 0,
    )
    qualifier_placeholder_ids: tuple[str, ...]
    lucky_loser_placeholder_ids: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    lucky_loser_player_ids: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    replacement_source_authority_fingerprints: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    late_bye_count: int = Field(
        default=0,
        ge=0,
        exclude_if=lambda value: value == 0,
    )
    released_wild_card_slot_ordinals: tuple[int, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    released_qualifier_placeholder_ids: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    withdrawn_player_ids: tuple[str, ...]
    main_seed_player_ids: tuple[str, ...]
    qualification_seed_player_ids: tuple[str, ...]
    main_seed_vacancy_numbers: tuple[int, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    qualification_seed_vacancy_numbers: tuple[int, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )

    def expected_main_seeds(self, default: int) -> int:
        rule = self.qualification_seed_rule
        if rule is None:
            return default
        return rule.main_count(default, entrants=self.capacity.main_draw_size - self.capacity.bye_slots,
                               wild_cards=len(self.wild_card_player_ids))

    def check_qualification_seed_rule(self) -> None:
        rule = self.qualification_seed_rule
        fill = rule.qualification_fill_policy if rule else None
        if not fill and self.qualification_initial_byes is not None:
            raise ValueError("Q_BYES_POLICY_REQUIRED")
        if self.schema_version != TEMPLATE_DRAW:
            if rule is not None:
                raise ValueError("Historical Draw Input cannot carry a template seed rule")
            return
        if rule is None:
            raise ValueError("Q_SEED_RULE_REQUIRED")
        rule.check_geometry(
            event_id=self.event_id, sections=self.capacity.qualifier_spots,
            players=self.capacity.qualification_draw_size, wild_cards=self.qualification_wild_card_slot_count,
        )
        if (self.source_kind != "ranking_snapshot"
                or not rule.accepts_field(len(self.qualification_player_ids), self.capacity.qualification_draw_size)
                or self.qualification_seed_count != rule.seed_count
                or self.qualification_seed_player_ids != self.qualification_player_ids[:rule.seed_count]):
            raise ValueError("Q_SEED_FULL_RANKED_FIELD_REQUIRED")
        if fill and self.capacity.wild_card_slots:
            raise ValueError("Q_BYES_REQUIRE_LIVE_DIRECT_FIELD")
        missing = self.capacity.qualification_draw_size - len(self.qualification_player_ids)
        if fill and self.qualification_initial_byes != missing:
            raise ValueError("Q_BYES_FROZEN_COUNT_MISMATCH")

    @model_validator(mode="after")
    def validate_structure(self) -> "TournamentDrawInputAuthority":
        self.check_qualification_seed_rule()
        if self.schema_version == "tournament_draw_input_authority.v13" or (
            self.schema_version == TEMPLATE_DRAW and self.qualification_wild_card_slot_count
        ):
            qualification_section_capacity(self.capacity)
            q_wc = self.qualification_wild_card_player_ids
            if (
                self.source_kind != "ranking_snapshot"
                or self.qualification_wild_card_authority_fingerprint is None
                or not 0 < self.qualification_wild_card_slot_count <= self.capacity.qualification_draw_size
                or len(q_wc) != self.qualification_wild_card_slot_count
                or len(set(q_wc)) != len(q_wc)
                or not set(q_wc) <= set(self.qualification_player_ids)
                or len(self.qualification_player_ids) != self.capacity.qualification_draw_size
                or self.qualification_seed_player_ids != self.qualification_player_ids[:self.qualification_seed_count]
            ):
                raise ValueError("Draw Input v13 requires fully resolved canonical Qualification WC evidence")
        elif self.schema_version == Q_WC_REPAIR_DRAW_INPUT_SCHEMA:
            _validate_q_wc_repair_draw_input(self)
        elif (
            self.qualification_wild_card_authority_fingerprint is not None
            or self.qualification_wild_card_player_ids
            or self.qualification_wild_card_slot_count
        ):
            raise ValueError("Historical Draw Input cannot carry Qualification WC evidence")
        if self.schema_version == "tournament_draw_input_authority.v12":
            if self.source_kind != "ranking_snapshot" or not requires_padded_qualification_sections(
                self.capacity
            ):
                raise ValueError("Draw Input v12 requires ranking-sourced non-binary Qualification sections")
        if self.source_kind == "ranking_snapshot":
            if (
                self.tournament_ranking_authority_fingerprint is None
                or self.ranking_snapshot_fingerprint is None
            ):
                raise ValueError(
                    "Ranking-sourced Draw Input requires frozen ranking authority"
                )
            if self.schema_version in {
                "tournament_draw_input_authority.v10",
                "tournament_draw_input_authority.v11",
            }:
                raise ValueError("Finals Draw Input schema requires Finals source authority")
            if (
                self.finals_participant_selection_fingerprint is not None
                or self.finals_effective_participant_state_fingerprint is not None
                or self.finals_race_snapshot_fingerprint is not None
                or self.tournament_format_authority_fingerprint is not None
                or self.finals_target_season_index is not None
            ):
                raise ValueError(
                    "Ranking-sourced Draw Input cannot carry Finals source authority"
                )
        else:
            if self.source_kind == "finals_participant_selection":
                if self.schema_version != "tournament_draw_input_authority.v10":
                    raise ValueError(
                        "Initial Finals Draw Input requires tournament_draw_input_authority.v10"
                    )
                if self.finals_effective_participant_state_fingerprint is not None:
                    raise ValueError(
                        "Initial Finals Draw Input cannot carry effective-state authority"
                    )
            else:
                if self.schema_version != "tournament_draw_input_authority.v11":
                    raise ValueError(
                        "Effective Finals Draw Input requires tournament_draw_input_authority.v11"
                    )
                if self.finals_effective_participant_state_fingerprint is None:
                    raise ValueError(
                        "Effective Finals Draw Input requires effective participant-state authority"
                    )
            if (
                self.tournament_ranking_authority_fingerprint is not None
                or self.ranking_snapshot_fingerprint is not None
            ):
                raise ValueError(
                    "Finals Draw Input cannot fabricate Official Ranking authority"
                )
            if (
                self.finals_participant_selection_fingerprint is None
                or self.finals_race_snapshot_fingerprint is None
                or self.tournament_format_authority_fingerprint is None
                or self.finals_target_season_index is None
            ):
                raise ValueError(
                    "Finals Draw Input requires participant, Race and Format provenance"
                )
            if self.capacity.geometry_kind != "classic_bracket":
                raise ValueError(
                    "Finals knockout Draw Input requires classic bracket geometry"
                )
            if (
                self.capacity.qualification_draw_size
                or self.capacity.qualifier_spots
                or self.capacity.wild_card_slots
                or self.qualification_player_ids
                or self.qualifier_placeholder_ids
                or self.wild_card_player_ids
            ):
                raise ValueError(
                    "World Tour Finals has no separate Qualification or Wild Card draw"
                )
            if (
                len(self.direct_main_player_ids) + self.capacity.bye_slots
                != self.capacity.main_draw_size
            ):
                raise ValueError(
                    "Finals knockout Draw Input must fill bracket capacity with participants and BYEs"
                )

        if len(set(self.direct_main_player_ids)) != len(self.direct_main_player_ids):
            raise ValueError("Canonical Main field contains duplicate players")
        if len(set(self.qualification_player_ids)) != len(
            self.qualification_player_ids
        ):
            raise ValueError("Canonical Qualification field contains duplicate players")
        if len(set(self.wild_card_player_ids)) != len(self.wild_card_player_ids):
            raise ValueError("Canonical WC field contains duplicate players")
        if len(set(self.lucky_loser_player_ids)) != len(self.lucky_loser_player_ids):
            raise ValueError("Canonical LL field contains duplicate players")
        ordinary_main = set(self.direct_main_player_ids) | set(self.wild_card_player_ids)
        if len(ordinary_main) != len(self.direct_main_player_ids) + len(self.wild_card_player_ids):
            raise ValueError("Player appears in both Direct Main and WC field")
        if ordinary_main & set(self.qualification_player_ids):
            raise ValueError("Ordinary Main player also remains in Qualification field")
        if ordinary_main & set(self.lucky_loser_player_ids):
            raise ValueError("Lucky Loser player already exists in ordinary Main field")
        if not set(self.lucky_loser_player_ids).issubset(
            set(self.qualification_player_ids)
        ):
            raise ValueError("Lucky Loser player must originate from Qualification field")
        main_players = ordinary_main | set(self.lucky_loser_player_ids)
        active = main_players | set(self.qualification_player_ids)
        if active & set(self.withdrawn_player_ids):
            raise ValueError("Withdrawn player remains in committed draw input")
        if self.schema_version in {
            "tournament_draw_input_authority.v5",
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            if (
                len(self.main_seed_player_ids)
                + len(self.main_seed_vacancy_numbers)
                != self.main_seed_count
            ):
                raise ValueError(
                    "Main active seeds plus frozen vacancies must match seed count"
                )
            if (
                len(self.qualification_seed_player_ids)
                + len(self.qualification_seed_vacancy_numbers)
                != self.qualification_seed_count
            ):
                raise ValueError(
                    "Qualification active seeds plus frozen vacancies must match seed count"
                )
            if tuple(sorted(set(self.main_seed_vacancy_numbers))) != (
                self.main_seed_vacancy_numbers
            ):
                raise ValueError("Main frozen seed vacancies must be sorted and unique")
            if tuple(sorted(set(self.qualification_seed_vacancy_numbers))) != (
                self.qualification_seed_vacancy_numbers
            ):
                raise ValueError(
                    "Qualification frozen seed vacancies must be sorted and unique"
                )
            if any(
                number < 1 or number > self.main_seed_count
                for number in self.main_seed_vacancy_numbers
            ):
                raise ValueError("Main frozen seed vacancy number is outside seed pool")
            if any(
                number < 1 or number > self.qualification_seed_count
                for number in self.qualification_seed_vacancy_numbers
            ):
                raise ValueError(
                    "Qualification frozen seed vacancy number is outside seed pool"
                )
            if (
                self.schema_version == "tournament_draw_input_authority.v5"
                and not (
                    self.main_seed_vacancy_numbers
                    or self.qualification_seed_vacancy_numbers
                )
            ):
                raise ValueError("Draw Input v5 requires frozen seed-vacancy evidence")
        else:
            if len(self.main_seed_player_ids) != self.main_seed_count:
                raise ValueError("Main seed payload does not match requested seed count")
            if len(self.qualification_seed_player_ids) != self.qualification_seed_count:
                raise ValueError(
                    "Qualification seed payload does not match requested seed count"
                )
            if (
                self.main_seed_vacancy_numbers
                or self.qualification_seed_vacancy_numbers
            ):
                raise ValueError(
                    "Historical Draw Input cannot carry frozen seed vacancies"
                )
        if not set(self.main_seed_player_ids).issubset(
            set(self.direct_main_player_ids) | set(self.wild_card_player_ids)
        ):
            raise ValueError("Main seed is outside canonical Main field")
        if not set(self.qualification_seed_player_ids).issubset(
            set(self.qualification_player_ids)
        ):
            raise ValueError("Qualification seed is outside canonical Q field")
        expected_placeholders = tuple(
            f"Q{index}" for index in range(1, self.capacity.qualifier_spots + 1)
        )
        if self.qualifier_placeholder_ids != expected_placeholders:
            raise ValueError(
                "Qualifier placeholder identities/count differ from field capacity"
            )
        expected_ll = tuple(
            f"LL{index}"
            for index in range(1, len(self.lucky_loser_placeholder_ids) + 1)
        )
        if self.lucky_loser_placeholder_ids != expected_ll:
            raise ValueError(
                "Lucky Loser placeholders must be chronological LL1..LLn"
            )
        if self.schema_version in {
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            if len(self.lucky_loser_player_ids) > len(
                self.lucky_loser_placeholder_ids
            ):
                raise ValueError("More Lucky Loser players than LL vacancies")
            if self.schema_version in {
                "tournament_draw_input_authority.v6",
                "tournament_draw_input_authority.v7",
            } and not self.lucky_loser_placeholder_ids:
                raise ValueError("Lucky Loser Draw Input requires vacancy lineage")
            if (
                self.schema_version == "tournament_draw_input_authority.v7"
                and not self.lucky_loser_player_ids
            ):
                raise ValueError("Draw Input v7 requires at least one filled LL slot")
            if (
                self.schema_version == "tournament_draw_input_authority.v6"
                and self.lucky_loser_player_ids
            ):
                raise ValueError("Draw Input v6 cannot carry filled LL players")
            if (
                self.lucky_loser_player_ids
                and not self.lucky_loser_placeholder_ids
            ):
                raise ValueError("Filled Lucky Losers require LL vacancy lineage")
        elif self.lucky_loser_placeholder_ids or self.lucky_loser_player_ids:
            raise ValueError(
                "Historical Draw Input cannot carry Lucky Loser lineage"
            )

        if self.schema_version in {
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
        }:
            if not self.replacement_source_authority_fingerprints:
                raise ValueError(
                    "Replacement fallback Draw Input requires source authority lineage"
                )
            if len(set(self.replacement_source_authority_fingerprints)) != len(
                self.replacement_source_authority_fingerprints
            ):
                raise ValueError(
                    "Replacement-source authority lineage cannot contain duplicates"
                )
            if (
                self.schema_version == "tournament_draw_input_authority.v8"
                and self.released_wild_card_slot_ordinals
            ):
                raise ValueError("Draw Input v8 cannot carry released WC slots")
            if (
                self.schema_version == "tournament_draw_input_authority.v9"
                and not self.released_wild_card_slot_ordinals
            ):
                raise ValueError("Draw Input v9 requires released WC-slot lineage")
            if self.schema_version == "tournament_draw_input_authority.v9":
                if tuple(
                    sorted(set(self.released_wild_card_slot_ordinals))
                ) != self.released_wild_card_slot_ordinals:
                    raise ValueError(
                        "Released WC-slot ordinals must be sorted and unique"
                    )
                if any(
                    ordinal < 1 or ordinal > self.capacity.wild_card_slots
                    for ordinal in self.released_wild_card_slot_ordinals
                ):
                    raise ValueError(
                        "Released WC-slot ordinal is outside reserved WC capacity"
                    )
            if len(set(self.released_qualifier_placeholder_ids)) != len(
                self.released_qualifier_placeholder_ids
            ):
                raise ValueError(
                    "Released Q-placeholder identities must be unique"
                )
            if not set(self.released_qualifier_placeholder_ids).issubset(
                set(self.qualifier_placeholder_ids)
            ):
                raise ValueError(
                    "Released Q-placeholder identity is outside frozen Q links"
                )
            expected_main_occupants = (
                len(self.direct_main_player_ids)
                + len(self.wild_card_player_ids)
                + len(self.qualifier_placeholder_ids)
                - len(self.released_qualifier_placeholder_ids)
                + len(self.lucky_loser_placeholder_ids)
                + self.late_bye_count
                + self.capacity.bye_slots
            )
            if expected_main_occupants != self.capacity.main_draw_size:
                raise ValueError(
                    "Replacement fallback Draw Input must preserve full Main physical occupancy"
                )
        elif self.schema_version != "tournament_draw_input_authority.q_wc_repair.v1" and (
            self.replacement_source_authority_fingerprints
            or self.late_bye_count
            or self.released_wild_card_slot_ordinals
            or self.released_qualifier_placeholder_ids
        ):
            raise ValueError(
                "Historical Draw Input cannot carry replacement-source fallback lineage"
            )
        if self.schema_version in {
            "tournament_draw_input_authority.v2",
            "tournament_draw_input_authority.v3",
            "tournament_draw_input_authority.v4",
            "tournament_draw_input_authority.v5",
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.v10",
            "tournament_draw_input_authority.v12",
            "tournament_draw_input_authority.v13",
            "tournament_draw_input_authority.v14",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            expected_main_seeds = canonical_classic_seed_count(
                bracket_capacity=self.capacity.main_draw_size,
                actual_player_count=(
                    len(self.direct_main_player_ids)
                    + len(self.wild_card_player_ids)
                    + len(self.lucky_loser_placeholder_ids)
                    + self.late_bye_count
                ),
            )
            if self.main_seed_count != self.expected_main_seeds(expected_main_seeds):
                raise ValueError(
                    "Canonical v2 Main seed count differs from Master §15.2"
                )
            expected_q_seeds = canonical_qualification_seed_count(
                capacity=self.capacity,
                actual_player_count=len(self.qualification_player_ids),
                pad_sections=self.schema_version == "tournament_draw_input_authority.v12",
            )
            if self.qualification_seed_rule is not None:
                expected_q_seeds = self.qualification_seed_rule.seed_count
            if self.qualification_seed_count != expected_q_seeds:
                raise ValueError(
                    "Canonical v2/v3 Qualification seed count differs from Master §15.2/15.6"
                )
        if self.schema_version in {
            "tournament_draw_input_authority.v3",
            "tournament_draw_input_authority.v12",
            "tournament_draw_input_authority.v13",
            "tournament_draw_input_authority.v14",
            "tournament_draw_input_authority.q_wc_repair.v1",
            "tournament_draw_input_authority.v4",
            "tournament_draw_input_authority.v5",
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
        }:
            if self.schema_version in {
                "tournament_draw_input_authority.v9",
                "tournament_draw_input_authority.q_wc_repair.v1",
            }:
                if (
                    len(self.wild_card_player_ids)
                    + len(self.released_wild_card_slot_ordinals)
                    != self.capacity.wild_card_slots
                ):
                    raise ValueError(
                        "Released WC slots plus active WC players must preserve WC capacity"
                    )
            elif self.capacity.wild_card_slots != len(self.wild_card_player_ids):
                raise ValueError(
                    "Canonical WC Draw Input requires every WC slot to be resolved"
                )
            if self.capacity.wild_card_slots and self.wild_card_authority_fingerprint is None:
                raise ValueError("Canonical WC field lacks WC authority fingerprint")
            if self.schema_version in {
                "tournament_draw_input_authority.v4",
                "tournament_draw_input_authority.v5",
            }:
                if not self.post_draw_wild_card_repair_fingerprints:
                    raise ValueError(
                        "Post-draw WC Draw Input requires repair evidence"
                    )
            elif (
                self.schema_version in {
                    "tournament_draw_input_authority.v3",
                    "tournament_draw_input_authority.v12",
                    "tournament_draw_input_authority.v13",
                    "tournament_draw_input_authority.v14",
                }
                and self.post_draw_wild_card_repair_fingerprints
            ):
                raise ValueError(
                    "Pre-repair WC Draw Input cannot carry post-draw repair evidence"
                )
        elif (
            self.wild_card_player_ids
            or self.wild_card_authority_fingerprint is not None
            or self.post_draw_wild_card_repair_fingerprints
            or self.released_wild_card_slot_ordinals
        ):
            raise ValueError("Historical Draw Input cannot carry canonical WC authority")
        return self

    @property
    def source_authority_fingerprint(self) -> str:
        if self.source_kind == "finals_effective_participant_state":
            assert self.finals_effective_participant_state_fingerprint is not None
            return self.finals_effective_participant_state_fingerprint
        if self.source_kind == "finals_participant_selection":
            assert self.finals_participant_selection_fingerprint is not None
            return self.finals_participant_selection_fingerprint
        assert self.tournament_ranking_authority_fingerprint is not None
        return self.tournament_ranking_authority_fingerprint

    @property
    def fingerprint(self) -> str:
        return ascii_model_hash(self)


class TournamentDrawInputAuthorityBuilder:
    """Build draw commitment inputs only from already-owned tournament authority."""

    @staticmethod
    def build_frozen_ordinary_fallback(
        *,
        previous: TournamentDrawInputAuthority,
        command_id: str,
        withdrawn_player_id: str,
        replacement_source_authority_fingerprint: str,
        replacement_player_id: str | None,
        vacated_main_seed_number: int | None,
        create_bye: bool,
        vacated_qualifier_placeholder_id: str | None = None,
    ) -> TournamentDrawInputAuthority:
        if previous.schema_version not in {
            "tournament_draw_input_authority.v2",
            "tournament_draw_input_authority.v3",
            "tournament_draw_input_authority.v4",
            "tournament_draw_input_authority.v5",
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.v13",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            raise ValueError("Frozen ordinary fallback requires canonical Draw Input")
        direct_count = previous.direct_main_player_ids.count(withdrawn_player_id)
        wild_card_count = previous.wild_card_player_ids.count(withdrawn_player_id)
        q_winner_vacancy = vacated_qualifier_placeholder_id is not None
        if q_winner_vacancy:
            if direct_count or wild_card_count:
                raise ValueError(
                    "Q-winner fallback cannot also be Direct Main or WC"
                )
            if withdrawn_player_id not in set(previous.qualification_player_ids):
                raise ValueError("Q-winner fallback player is outside frozen Q field")
            if vacated_qualifier_placeholder_id not in set(
                previous.qualifier_placeholder_ids
            ):
                raise ValueError("Q-winner fallback references unknown Q placeholder")
            if vacated_main_seed_number is not None:
                raise ValueError("Q-winner fallback cannot vacate a Main seed")
        elif direct_count + wild_card_count != 1:
            raise ValueError(
                "Frozen ordinary fallback requires one active Direct Main or WC withdrawal"
            )
        if create_bye == (replacement_player_id is not None):
            raise ValueError(
                "Frozen ordinary fallback must choose exactly replacement player or BYE"
            )
        if replacement_player_id is not None:
            active = (
                set(previous.direct_main_player_ids)
                | set(previous.wild_card_player_ids)
                | set(previous.qualification_player_ids)
                | set(previous.lucky_loser_player_ids)
            )
            if replacement_player_id in active:
                raise ValueError("Fallback replacement player is already active")

        direct = list(previous.direct_main_player_ids)
        wild_cards = list(previous.wild_card_player_ids)
        released_wild_card_slot = wild_card_count == 1
        released_wild_card_slot_ordinals = list(
            previous.released_wild_card_slot_ordinals
        )
        released_qualifier_placeholder_ids = list(
            previous.released_qualifier_placeholder_ids
        )
        if q_winner_vacancy:
            if vacated_qualifier_placeholder_id in released_qualifier_placeholder_ids:
                raise ValueError("Q placeholder was already released from active Main")
            released_qualifier_placeholder_ids.append(
                vacated_qualifier_placeholder_id
            )
        if released_wild_card_slot:
            compact_index = wild_cards.index(withdrawn_player_id)
            already_released = set(released_wild_card_slot_ordinals)
            active_wc_ordinals = tuple(
                ordinal
                for ordinal in range(1, previous.capacity.wild_card_slots + 1)
                if ordinal not in already_released
            )
            if len(active_wc_ordinals) != len(wild_cards):
                raise ValueError("Active WC identities do not map to WC-slot ordinals")
            released_wild_card_slot_ordinals.append(
                active_wc_ordinals[compact_index]
            )
            released_wild_card_slot_ordinals.sort()
            wild_cards.remove(withdrawn_player_id)
        else:
            if not q_winner_vacancy:
                direct.remove(withdrawn_player_id)
        if replacement_player_id is not None:
            # Once RWC priority is exhausted, an ordinary replacement entering a
            # former WC slot no longer carries WC status.
            direct.append(replacement_player_id)

        main_seed_players = list(previous.main_seed_player_ids)
        main_seed_vacancies = set(previous.main_seed_vacancy_numbers)
        withdrawn_was_seeded = withdrawn_player_id in main_seed_players
        if q_winner_vacancy:
            if withdrawn_was_seeded:
                raise ValueError("Q winner cannot own Direct Main seed identity")
        else:
            if withdrawn_was_seeded != (vacated_main_seed_number is not None):
                raise ValueError("Fallback Main seed-vacancy evidence mismatch")
            if withdrawn_was_seeded:
                main_seed_players.remove(withdrawn_player_id)
                main_seed_vacancies.add(vacated_main_seed_number)

        lineage = (
            *previous.replacement_source_authority_fingerprints,
            replacement_source_authority_fingerprint,
        )
        released_wild_card_slot_ordinals = tuple(
            released_wild_card_slot_ordinals
        )
        return TournamentDrawInputAuthority(
            schema_version=(
                "tournament_draw_input_authority.q_wc_repair.v1"
                if previous.schema_version in Q_WC_DRAW_INPUT_SCHEMAS
                else (
                    "tournament_draw_input_authority.v9"
                    if released_wild_card_slot_ordinals
                    else "tournament_draw_input_authority.v8"
                )
            ),
            run_id=previous.run_id,
            branch_id=previous.branch_id,
            event_id=previous.event_id,
            committed_by_command_id=command_id,
            draw_seed=previous.draw_seed,
            main_seed_count=previous.main_seed_count,
            qualification_seed_count=previous.qualification_seed_count,
            field_sequence=previous.field_sequence,
            capacity=previous.capacity,
            tournament_ranking_authority_fingerprint=(
                previous.tournament_ranking_authority_fingerprint
            ),
            ranking_snapshot_fingerprint=previous.ranking_snapshot_fingerprint,
            entry_field_fingerprint=previous.entry_field_fingerprint,
            wild_card_authority_fingerprint=previous.wild_card_authority_fingerprint,
            post_draw_wild_card_repair_fingerprints=(
                previous.post_draw_wild_card_repair_fingerprints
            ),
            direct_main_player_ids=tuple(direct),
            wild_card_player_ids=tuple(wild_cards),
            qualification_player_ids=previous.qualification_player_ids,
            **_q_wc_carry_fields(previous),
            qualifier_placeholder_ids=previous.qualifier_placeholder_ids,
            lucky_loser_placeholder_ids=previous.lucky_loser_placeholder_ids,
            lucky_loser_player_ids=previous.lucky_loser_player_ids,
            replacement_source_authority_fingerprints=lineage,
            late_bye_count=previous.late_bye_count + (1 if create_bye else 0),
            released_wild_card_slot_ordinals=released_wild_card_slot_ordinals,
            released_qualifier_placeholder_ids=tuple(
                released_qualifier_placeholder_ids
            ),
            withdrawn_player_ids=(
                previous.withdrawn_player_ids
                if q_winner_vacancy
                else tuple(
                    sorted(set((*previous.withdrawn_player_ids, withdrawn_player_id)))
                )
            ),
            main_seed_player_ids=tuple(main_seed_players),
            qualification_seed_player_ids=previous.qualification_seed_player_ids,
            main_seed_vacancy_numbers=tuple(sorted(main_seed_vacancies)),
            qualification_seed_vacancy_numbers=(
                previous.qualification_seed_vacancy_numbers
            ),
        )

    @staticmethod
    def build_source_bound_pre_q_promotion(
        *,
        previous: TournamentDrawInputAuthority,
        command_id: str,
        withdrawn_player_id: str,
        promoted_player_id: str,
        replacement_source_authority_fingerprint: str,
        qualification_backfill_player_id: str | None,
        main_vacated_seed_number: int | None,
        qualification_vacated_seed_number: int | None,
        qualification_full_redraw_reseed: bool,
    ) -> TournamentDrawInputAuthority:
        if previous.schema_version not in {
            "tournament_draw_input_authority.v2",
            "tournament_draw_input_authority.v3",
            "tournament_draw_input_authority.v4",
            "tournament_draw_input_authority.v5",
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.v13",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            raise ValueError(
                "Source-bound pre-Q promotion requires canonical Draw Input"
            )
        direct_count = previous.direct_main_player_ids.count(withdrawn_player_id)
        wild_card_count = previous.wild_card_player_ids.count(withdrawn_player_id)
        if direct_count + wild_card_count != 1:
            raise ValueError(
                "Pre-Q promotion requires one active Direct Main or WC withdrawal"
            )

        active_main = (
            set(previous.direct_main_player_ids)
            | set(previous.wild_card_player_ids)
            | set(previous.lucky_loser_player_ids)
        )
        if promoted_player_id in active_main:
            raise ValueError("Pre-Q promoted player is already active in Main")

        promoted_from_q = promoted_player_id in set(
            previous.qualification_player_ids
        )
        if not promoted_from_q and qualification_backfill_player_id is not None:
            raise ValueError(
                "External pre-Q Main promotion cannot carry Q backfill identity"
            )
        if promoted_from_q and qualification_backfill_player_id == promoted_player_id:
            raise ValueError("Pre-Q promotion cannot backfill Q with promoted player")

        direct = list(previous.direct_main_player_ids)
        wild_cards = list(previous.wild_card_player_ids)
        released_ordinals = list(previous.released_wild_card_slot_ordinals)
        if wild_card_count:
            compact_index = wild_cards.index(withdrawn_player_id)
            already_released = set(released_ordinals)
            active_wc_ordinals = tuple(
                ordinal
                for ordinal in range(1, previous.capacity.wild_card_slots + 1)
                if ordinal not in already_released
            )
            if len(active_wc_ordinals) != len(wild_cards):
                raise ValueError(
                    "Active WC identities do not map to WC-slot ordinals"
                )
            released_ordinals.append(active_wc_ordinals[compact_index])
            released_ordinals.sort()
            wild_cards.remove(withdrawn_player_id)
        else:
            direct.remove(withdrawn_player_id)
        direct.append(promoted_player_id)

        main_seed_players = list(previous.main_seed_player_ids)
        main_seed_vacancies = set(previous.main_seed_vacancy_numbers)
        withdrawn_was_seeded = withdrawn_player_id in main_seed_players
        if withdrawn_was_seeded != (main_vacated_seed_number is not None):
            raise ValueError("Pre-Q Main seed-vacancy evidence mismatch")
        if withdrawn_was_seeded:
            main_seed_players.remove(withdrawn_player_id)
            main_seed_vacancies.add(main_vacated_seed_number)

        qualification_players = list(previous.qualification_player_ids)
        qualification_seed_players = list(previous.qualification_seed_player_ids)
        qualification_seed_vacancies = set(
            previous.qualification_seed_vacancy_numbers
        )
        if promoted_from_q:
            promoted_was_seeded = (
                promoted_player_id in previous.qualification_seed_player_ids
            )
            if promoted_was_seeded != (
                qualification_vacated_seed_number is not None
            ):
                raise ValueError(
                    "Pre-Q Qualification seed-vacancy evidence mismatch"
                )
            qualification_players.remove(promoted_player_id)
            if qualification_backfill_player_id is not None:
                active = (
                    active_main
                    | set(previous.qualification_player_ids)
                )
                if qualification_backfill_player_id in active:
                    raise ValueError(
                        "Pre-Q Qualification backfill player is already active"
                    )
                qualification_players.append(qualification_backfill_player_id)

            if qualification_full_redraw_reseed:
                if previous.qualification_seed_vacancy_numbers:
                    raise ValueError(
                        "Q full redraw cannot start from frozen Q seed vacancies"
                    )
                qualification_seed_players = list(
                    qualification_players[: previous.qualification_seed_count]
                )
                qualification_seed_vacancies.clear()
            elif promoted_was_seeded:
                qualification_seed_players.remove(promoted_player_id)
                qualification_seed_vacancies.add(
                    qualification_vacated_seed_number
                )
        elif qualification_vacated_seed_number is not None:
            raise ValueError(
                "External pre-Q Main promotion cannot vacate Q seed"
            )
        elif qualification_full_redraw_reseed:
            raise ValueError(
                "Q full redraw reseed requires promotion from Qualification"
            )

        lineage = (
            *previous.replacement_source_authority_fingerprints,
            replacement_source_authority_fingerprint,
        )
        released_ordinals = tuple(released_ordinals)
        return TournamentDrawInputAuthority(
            schema_version=(
                "tournament_draw_input_authority.q_wc_repair.v1"
                if previous.schema_version in Q_WC_DRAW_INPUT_SCHEMAS
                else (
                    "tournament_draw_input_authority.v9"
                    if released_ordinals
                    else "tournament_draw_input_authority.v8"
                )
            ),
            run_id=previous.run_id,
            branch_id=previous.branch_id,
            event_id=previous.event_id,
            committed_by_command_id=command_id,
            draw_seed=previous.draw_seed,
            main_seed_count=previous.main_seed_count,
            qualification_seed_count=previous.qualification_seed_count,
            field_sequence=previous.field_sequence,
            capacity=previous.capacity,
            tournament_ranking_authority_fingerprint=(
                previous.tournament_ranking_authority_fingerprint
            ),
            ranking_snapshot_fingerprint=previous.ranking_snapshot_fingerprint,
            entry_field_fingerprint=previous.entry_field_fingerprint,
            wild_card_authority_fingerprint=previous.wild_card_authority_fingerprint,
            post_draw_wild_card_repair_fingerprints=(
                previous.post_draw_wild_card_repair_fingerprints
            ),
            direct_main_player_ids=tuple(direct),
            wild_card_player_ids=tuple(wild_cards),
            qualification_player_ids=tuple(qualification_players),
            **_q_wc_carry_fields(
                previous,
                removed_from_q=promoted_player_id if promoted_from_q else None,
            ),
            qualifier_placeholder_ids=previous.qualifier_placeholder_ids,
            lucky_loser_placeholder_ids=previous.lucky_loser_placeholder_ids,
            lucky_loser_player_ids=previous.lucky_loser_player_ids,
            replacement_source_authority_fingerprints=lineage,
            late_bye_count=previous.late_bye_count,
            released_wild_card_slot_ordinals=released_ordinals,
            released_qualifier_placeholder_ids=(
                previous.released_qualifier_placeholder_ids
            ),
            withdrawn_player_ids=tuple(
                sorted(set((*previous.withdrawn_player_ids, withdrawn_player_id)))
            ),
            main_seed_player_ids=tuple(main_seed_players),
            qualification_seed_player_ids=tuple(qualification_seed_players),
            main_seed_vacancy_numbers=tuple(sorted(main_seed_vacancies)),
            qualification_seed_vacancy_numbers=tuple(
                sorted(qualification_seed_vacancies)
            ),
        )

    @staticmethod
    def build_lucky_loser_vacancy(
        *,
        previous: TournamentDrawInputAuthority,
        predecessor_draw: TournamentDrawAuthority | None = None,
        command_id: str,
        withdrawn_player_id: str,
        placeholder_id: str,
        vacated_main_seed_number: int | None,
        replacement_source_authority_fingerprint: str | None = None,
        vacated_qualifier_placeholder_id: str | None = None,
    ) -> TournamentDrawInputAuthority:
        if previous.schema_version not in {
            "tournament_draw_input_authority.v2",
            "tournament_draw_input_authority.v3",
            "tournament_draw_input_authority.v4",
            "tournament_draw_input_authority.v5",
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.v13",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            raise ValueError("Lucky Loser vacancy requires canonical Draw Input")
        direct_count = previous.direct_main_player_ids.count(
            withdrawn_player_id
        )
        wild_card_count = previous.wild_card_player_ids.count(
            withdrawn_player_id
        )
        q_winner_vacancy = vacated_qualifier_placeholder_id is not None
        if q_winner_vacancy:
            if direct_count or wild_card_count:
                raise ValueError(
                    "Qualification-winner LL vacancy cannot also be Direct Main or WC"
                )
            if withdrawn_player_id not in set(previous.qualification_player_ids):
                raise ValueError(
                    "Qualification-winner LL vacancy player is outside frozen Q field"
                )
            if vacated_qualifier_placeholder_id not in set(
                previous.qualifier_placeholder_ids
            ):
                raise ValueError(
                    "Qualification-winner LL vacancy references unknown Q placeholder"
                )
            if vacated_main_seed_number is not None:
                raise ValueError("Qualification Q slot cannot vacate a Main seed")
            if replacement_source_authority_fingerprint is not None:
                raise ValueError(
                    "Qualification-winner LL vacancy cannot release WC source lineage"
                )
        elif direct_count + wild_card_count != 1:
            raise ValueError(
                "Lucky Loser vacancy requires one active Direct Main or WC withdrawal"
            )
        expected_placeholder = f"LL{len(previous.lucky_loser_placeholder_ids) + 1}"
        if placeholder_id != expected_placeholder:
            raise ValueError("Lucky Loser vacancy is not the next chronological LL slot")

        direct = list(previous.direct_main_player_ids)
        wild_cards = list(previous.wild_card_player_ids)
        released_ordinals = list(previous.released_wild_card_slot_ordinals)
        source_lineage = list(previous.replacement_source_authority_fingerprints)
        if wild_card_count:
            if replacement_source_authority_fingerprint is None:
                raise ValueError(
                    "WC Lucky Loser fallback requires replacement-source lineage"
                )
            compact_index = wild_cards.index(withdrawn_player_id)
            already_released = set(released_ordinals)
            active_wc_ordinals = tuple(
                ordinal
                for ordinal in range(1, previous.capacity.wild_card_slots + 1)
                if ordinal not in already_released
            )
            if len(active_wc_ordinals) != len(wild_cards):
                raise ValueError(
                    "Active WC identities do not map to WC-slot ordinals"
                )
            released_ordinals.append(active_wc_ordinals[compact_index])
            released_ordinals.sort()
            wild_cards.remove(withdrawn_player_id)
            source_lineage.append(replacement_source_authority_fingerprint)
        else:
            if replacement_source_authority_fingerprint is not None:
                raise ValueError(
                    "Direct Main Lucky Loser vacancy cannot add WC release lineage"
                )
            if not q_winner_vacancy:
                direct.remove(withdrawn_player_id)

        main_seed_players = list(previous.main_seed_player_ids)
        main_seed_vacancies = set(previous.main_seed_vacancy_numbers)
        withdrawn_was_seeded = withdrawn_player_id in main_seed_players
        if q_winner_vacancy:
            if withdrawn_was_seeded:
                raise ValueError("Qualification winner cannot own Direct Main seed identity")
        else:
            if withdrawn_was_seeded != (vacated_main_seed_number is not None):
                raise ValueError("Lucky Loser seed-vacancy evidence mismatch")
            if withdrawn_was_seeded:
                main_seed_players.remove(withdrawn_player_id)
                main_seed_vacancies.add(vacated_main_seed_number)

        released_ordinals = tuple(released_ordinals)
        return TournamentDrawInputAuthority(
            schema_version=(
                "tournament_draw_input_authority.q_wc_repair.v1"
                if previous.schema_version in Q_WC_DRAW_INPUT_SCHEMAS
                else (
                    "tournament_draw_input_authority.v9"
                    if released_ordinals
                    else (
                        "tournament_draw_input_authority.v8"
                        if previous.schema_version == "tournament_draw_input_authority.v8"
                        else (
                            "tournament_draw_input_authority.v7"
                            if previous.lucky_loser_player_ids
                            else "tournament_draw_input_authority.v6"
                        )
                    )
                )
            ),
            run_id=previous.run_id,
            branch_id=previous.branch_id,
            event_id=previous.event_id,
            committed_by_command_id=command_id,
            draw_seed=previous.draw_seed,
            main_seed_count=previous.main_seed_count,
            qualification_seed_count=previous.qualification_seed_count,
            field_sequence=previous.field_sequence,
            capacity=previous.capacity,
            tournament_ranking_authority_fingerprint=(
                previous.tournament_ranking_authority_fingerprint
            ),
            ranking_snapshot_fingerprint=previous.ranking_snapshot_fingerprint,
            entry_field_fingerprint=previous.entry_field_fingerprint,
            wild_card_authority_fingerprint=previous.wild_card_authority_fingerprint,
            post_draw_wild_card_repair_fingerprints=(
                previous.post_draw_wild_card_repair_fingerprints
            ),
            direct_main_player_ids=tuple(direct),
            wild_card_player_ids=tuple(wild_cards),
            qualification_player_ids=previous.qualification_player_ids,
            **_q_wc_carry_fields(previous),
            qualifier_placeholder_ids=previous.qualifier_placeholder_ids,
            lucky_loser_placeholder_ids=(
                *previous.lucky_loser_placeholder_ids,
                placeholder_id,
            ),
            lucky_loser_player_ids=previous.lucky_loser_player_ids,
            replacement_source_authority_fingerprints=tuple(source_lineage),
            late_bye_count=previous.late_bye_count,
            released_wild_card_slot_ordinals=released_ordinals,
            released_qualifier_placeholder_ids=_released_qualifiers_for_ll(
                previous, predecessor_draw, vacated_qualifier_placeholder_id, bool(released_ordinals),
            ),
            withdrawn_player_ids=(
                previous.withdrawn_player_ids
                if q_winner_vacancy
                else tuple(
                    sorted(set((*previous.withdrawn_player_ids, withdrawn_player_id)))
                )
            ),
            main_seed_player_ids=tuple(main_seed_players),
            qualification_seed_player_ids=previous.qualification_seed_player_ids,
            main_seed_vacancy_numbers=tuple(sorted(main_seed_vacancies)),
            qualification_seed_vacancy_numbers=(
                previous.qualification_seed_vacancy_numbers
            ),
        )

    @staticmethod
    def build_lucky_loser_fill(
        *,
        previous: TournamentDrawInputAuthority,
        command_id: str,
        placeholder_id: str,
        player_id: str,
    ) -> TournamentDrawInputAuthority:
        if previous.schema_version not in {
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            raise ValueError("Lucky Loser fill requires LL Draw Input")
        filled = previous.lucky_loser_player_ids
        if len(filled) >= len(previous.lucky_loser_placeholder_ids):
            raise ValueError("No unresolved Lucky Loser placeholder remains")
        expected_placeholder = previous.lucky_loser_placeholder_ids[len(filled)]
        if placeholder_id != expected_placeholder:
            raise ValueError("Lucky Loser fills must follow LL vacancy chronology")
        if player_id not in set(previous.qualification_player_ids):
            raise ValueError("Lucky Loser fill player is outside Qualification field")
        if player_id in (
            set(previous.direct_main_player_ids)
            | set(previous.wild_card_player_ids)
            | set(filled)
        ):
            raise ValueError("Lucky Loser fill player is already active in Main")

        return TournamentDrawInputAuthority(
            schema_version=(
                "tournament_draw_input_authority.q_wc_repair.v1"
                if previous.schema_version in Q_WC_DRAW_INPUT_SCHEMAS
                else (
                    "tournament_draw_input_authority.v9"
                    if previous.schema_version == "tournament_draw_input_authority.v9"
                    else (
                        "tournament_draw_input_authority.v8"
                        if previous.schema_version == "tournament_draw_input_authority.v8"
                        else "tournament_draw_input_authority.v7"
                    )
                )
            ),
            run_id=previous.run_id,
            branch_id=previous.branch_id,
            event_id=previous.event_id,
            committed_by_command_id=command_id,
            draw_seed=previous.draw_seed,
            main_seed_count=previous.main_seed_count,
            qualification_seed_count=previous.qualification_seed_count,
            field_sequence=previous.field_sequence,
            capacity=previous.capacity,
            tournament_ranking_authority_fingerprint=(
                previous.tournament_ranking_authority_fingerprint
            ),
            ranking_snapshot_fingerprint=previous.ranking_snapshot_fingerprint,
            entry_field_fingerprint=previous.entry_field_fingerprint,
            wild_card_authority_fingerprint=previous.wild_card_authority_fingerprint,
            post_draw_wild_card_repair_fingerprints=(
                previous.post_draw_wild_card_repair_fingerprints
            ),
            direct_main_player_ids=previous.direct_main_player_ids,
            wild_card_player_ids=previous.wild_card_player_ids,
            qualification_player_ids=previous.qualification_player_ids,
            **_q_wc_carry_fields(previous),
            qualifier_placeholder_ids=previous.qualifier_placeholder_ids,
            lucky_loser_placeholder_ids=previous.lucky_loser_placeholder_ids,
            lucky_loser_player_ids=(*filled, player_id),
            replacement_source_authority_fingerprints=(
                previous.replacement_source_authority_fingerprints
            ),
            late_bye_count=previous.late_bye_count,
            released_wild_card_slot_ordinals=previous.released_wild_card_slot_ordinals,
            released_qualifier_placeholder_ids=(
                previous.released_qualifier_placeholder_ids
            ),
            withdrawn_player_ids=previous.withdrawn_player_ids,
            main_seed_player_ids=previous.main_seed_player_ids,
            qualification_seed_player_ids=previous.qualification_seed_player_ids,
            main_seed_vacancy_numbers=previous.main_seed_vacancy_numbers,
            qualification_seed_vacancy_numbers=(
                previous.qualification_seed_vacancy_numbers
            ),
        )

    @staticmethod
    def build_post_draw_wild_card_repair(
        *,
        previous: TournamentDrawInputAuthority,
        command_id: str,
        withdrawn_player_id: str,
        replacement_player_id: str,
        repair_authority_fingerprint: str,
        qualification_replacement_player_id: str | None = None,
        qualification_backfill_player_id: str | None = None,
        main_vacated_seed_number: int | None = None,
        qualification_vacated_seed_number: int | None = None,
        qualification_full_redraw_reseed: bool = False,
    ) -> TournamentDrawInputAuthority:
        if previous.schema_version not in {
            "tournament_draw_input_authority.v3",
            "tournament_draw_input_authority.v4",
            "tournament_draw_input_authority.v5",
            "tournament_draw_input_authority.v6",
            "tournament_draw_input_authority.v7",
            "tournament_draw_input_authority.v8",
            "tournament_draw_input_authority.v9",
            "tournament_draw_input_authority.v13",
            "tournament_draw_input_authority.q_wc_repair.v1",
        }:
            raise ValueError("Post-draw WC repair requires canonical WC Draw Input")
        if previous.wild_card_player_ids.count(withdrawn_player_id) != 1:
            raise ValueError("Post-draw WC repair withdrawal is not active in WC field")
        withdrawn_was_seeded = withdrawn_player_id in previous.main_seed_player_ids
        if withdrawn_was_seeded != (main_vacated_seed_number is not None):
            raise ValueError(
                "Main frozen seed-vacancy evidence does not match withdrawn WC seed status"
            )
        active_main = (
            set(previous.direct_main_player_ids)
            | set(previous.wild_card_player_ids)
        )
        replacement_in_q = replacement_player_id in set(
            previous.qualification_player_ids
        )
        if replacement_player_id in active_main:
            raise ValueError("Post-draw WC replacement player is already active in Main")
        if replacement_in_q:
            if qualification_replacement_player_id != replacement_player_id:
                raise ValueError(
                    "Qualification RWC promotion requires matching Q replacement identity"
                )
            q_replacement_was_seeded = (
                replacement_player_id in previous.qualification_seed_player_ids
            )
            if q_replacement_was_seeded != (
                qualification_vacated_seed_number is not None
            ):
                raise ValueError(
                    "Qualification frozen seed-vacancy evidence does not match RWC seed status"
                )
        elif (
            qualification_replacement_player_id is not None
            or qualification_backfill_player_id is not None
        ):
            raise ValueError(
                "External RWC repair cannot carry Qualification replacement evidence"
            )

        main_seed_players = list(previous.main_seed_player_ids)
        qualification_seed_players = list(previous.qualification_seed_player_ids)
        main_seed_vacancies = set(previous.main_seed_vacancy_numbers)
        qualification_seed_vacancies = set(
            previous.qualification_seed_vacancy_numbers
        )
        if withdrawn_was_seeded:
            main_seed_players.remove(withdrawn_player_id)
            main_seed_vacancies.add(main_vacated_seed_number)

        qualification_players = list(previous.qualification_player_ids)
        qualification_seed_count = previous.qualification_seed_count
        if replacement_in_q:
            qualification_players.remove(replacement_player_id)
            if qualification_backfill_player_id is not None:
                if qualification_backfill_player_id in (
                    active_main
                    | set(previous.wild_card_player_ids)
                    | set(previous.qualification_player_ids)
                ):
                    raise ValueError("Qualification RWC backfill player is already active")
                qualification_players.append(qualification_backfill_player_id)
            if qualification_vacated_seed_number is not None:
                if qualification_full_redraw_reseed:
                    if previous.qualification_seed_vacancy_numbers:
                        raise ValueError(
                            "Q full redraw cannot start from frozen Q seed vacancies"
                        )
                    qualification_seed_count = canonical_qualification_seed_count(
                        capacity=previous.capacity,
                        actual_player_count=len(qualification_players),
                        pad_sections=previous.schema_version == "tournament_draw_input_authority.v12",
                    )
                    qualification_seed_players = list(
                        qualification_players[:qualification_seed_count]
                    )
                    qualification_seed_vacancies.clear()
                else:
                    qualification_seed_players.remove(replacement_player_id)
                    qualification_seed_vacancies.add(
                        qualification_vacated_seed_number
                    )
            elif qualification_full_redraw_reseed:
                qualification_seed_count = canonical_qualification_seed_count(
                    capacity=previous.capacity,
                    actual_player_count=len(qualification_players),
                    pad_sections=previous.schema_version == "tournament_draw_input_authority.v12",
                )
                qualification_seed_players = list(
                    qualification_players[:qualification_seed_count]
                )
                qualification_seed_vacancies.clear()
        elif qualification_full_redraw_reseed:
            raise ValueError(
                "Q full-redraw reseed requires Qualification RWC promotion"
            )

        wc_players = list(previous.wild_card_player_ids)
        wc_players[wc_players.index(withdrawn_player_id)] = replacement_player_id
        repairs = (
            *previous.post_draw_wild_card_repair_fingerprints,
            repair_authority_fingerprint,
        )
        withdrawn = tuple(
            sorted(set((*previous.withdrawn_player_ids, withdrawn_player_id)))
        )
        has_seed_vacancy = bool(
            main_seed_vacancies or qualification_seed_vacancies
        )
        return TournamentDrawInputAuthority(
            schema_version=(
                "tournament_draw_input_authority.q_wc_repair.v1"
                if previous.schema_version in Q_WC_DRAW_INPUT_SCHEMAS
                else (
                    previous.schema_version
                    if previous.schema_version in {
                        "tournament_draw_input_authority.v6",
                        "tournament_draw_input_authority.v7",
                        "tournament_draw_input_authority.v8",
                        "tournament_draw_input_authority.v9",
                    }
                    else (
                        "tournament_draw_input_authority.v5"
                        if has_seed_vacancy
                        else "tournament_draw_input_authority.v4"
                    )
                )
            ),
            run_id=previous.run_id,
            branch_id=previous.branch_id,
            event_id=previous.event_id,
            committed_by_command_id=command_id,
            draw_seed=previous.draw_seed,
            main_seed_count=previous.main_seed_count,
            qualification_seed_count=qualification_seed_count,
            field_sequence=previous.field_sequence,
            capacity=previous.capacity,
            tournament_ranking_authority_fingerprint=(
                previous.tournament_ranking_authority_fingerprint
            ),
            ranking_snapshot_fingerprint=previous.ranking_snapshot_fingerprint,
            entry_field_fingerprint=previous.entry_field_fingerprint,
            wild_card_authority_fingerprint=previous.wild_card_authority_fingerprint,
            post_draw_wild_card_repair_fingerprints=repairs,
            direct_main_player_ids=previous.direct_main_player_ids,
            wild_card_player_ids=tuple(wc_players),
            qualification_player_ids=tuple(qualification_players),
            **_q_wc_carry_fields(
                previous,
                removed_from_q=replacement_player_id if replacement_in_q else None,
            ),
            qualifier_placeholder_ids=previous.qualifier_placeholder_ids,
            lucky_loser_placeholder_ids=previous.lucky_loser_placeholder_ids,
            lucky_loser_player_ids=previous.lucky_loser_player_ids,
            replacement_source_authority_fingerprints=(
                previous.replacement_source_authority_fingerprints
            ),
            late_bye_count=previous.late_bye_count,
            released_wild_card_slot_ordinals=previous.released_wild_card_slot_ordinals,
            released_qualifier_placeholder_ids=(
                previous.released_qualifier_placeholder_ids
            ),
            withdrawn_player_ids=withdrawn,
            main_seed_player_ids=tuple(main_seed_players),
            qualification_seed_player_ids=tuple(qualification_seed_players),
            main_seed_vacancy_numbers=tuple(sorted(main_seed_vacancies)),
            qualification_seed_vacancy_numbers=tuple(
                sorted(qualification_seed_vacancies)
            ),
        )

    @staticmethod
    def build_finals_knockout(
        *,
        selection,
        field: TournamentEntryField,
        field_sequence: int,
        format_authority,
        command_id: str,
        draw_seed: int,
        effective_state=None,
    ) -> TournamentDrawInputAuthority:
        """Adapt frozen Finals Race seeding into the ordinary classic Draw contract."""

        if field.source_kind not in {
            "finals_participant_selection",
            "finals_effective_participant_state",
        }:
            raise ValueError("Finals knockout Draw Input requires Finals Entry Field")
        if (
            selection.run_id,
            selection.branch_id,
            selection.finals_event_id,
        ) != (field.run_id, field.branch_id, field.event_id):
            raise ValueError("Finals participant selection scope differs from Entry Field")
        if (
            field.finals_participant_selection_fingerprint != selection.fingerprint
            or field.finals_race_snapshot_fingerprint
            != selection.race_snapshot_fingerprint
            or field.finals_target_season_index != selection.target_season_index
        ):
            raise ValueError(
                "Finals Entry Field is not bound to supplied participant/Race authority"
            )
        if field.source_kind == "finals_effective_participant_state":
            if effective_state is None:
                raise ValueError(
                    "Effective Finals Draw Input requires effective participant state"
                )
            if (
                effective_state.fingerprint
                != field.finals_effective_participant_state_fingerprint
                or effective_state.initial_selection_fingerprint
                != selection.fingerprint
                or effective_state.race_snapshot_fingerprint
                != selection.race_snapshot_fingerprint
                or (
                    effective_state.run_id,
                    effective_state.branch_id,
                    effective_state.finals_event_id,
                    effective_state.target_season_index,
                )
                != (
                    selection.run_id,
                    selection.branch_id,
                    selection.finals_event_id,
                    selection.target_season_index,
                )
            ):
                raise ValueError(
                    "Effective Finals Draw Input source provenance is stale"
                )
            source_participants = effective_state.participants
        else:
            if effective_state is not None:
                raise ValueError(
                    "Initial Finals Draw Input cannot use effective participant state"
                )
            source_participants = selection.participants

        race_order = tuple(player.player_id for player in source_participants)
        if (
            field.seed_order_player_ids != race_order
            or field.direct_main_player_ids != race_order
        ):
            raise ValueError(
                "Finals Entry Field no longer preserves frozen Race seed order"
            )
        if (
            format_authority.run_id,
            format_authority.branch_id,
            format_authority.event_id,
            format_authority.target_season_index,
        ) != (
            field.run_id,
            field.branch_id,
            field.event_id,
            selection.target_season_index,
        ):
            raise ValueError("Finals Tournament Format authority scope is stale")
        if (
            field.source_kind == "finals_participant_selection"
            and format_authority.entry_field_fingerprint != field.fingerprint
        ):
            raise ValueError(
                "Initial Finals Tournament Format authority is stale for Entry Field"
            )
        if format_authority.format_kind != "knockout":
            raise ValueError(
                "Finals classic Draw Input requires pure knockout Tournament Format"
            )

        capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=len(race_order)
        )
        main_seed_count = canonical_classic_seed_count(
            bracket_capacity=capacity.main_draw_size,
            actual_player_count=len(race_order),
        )
        return TournamentDrawInputAuthority(
            schema_version=(
                "tournament_draw_input_authority.v11"
                if effective_state is not None
                else "tournament_draw_input_authority.v10"
            ),
            run_id=field.run_id,
            branch_id=field.branch_id,
            event_id=field.event_id,
            committed_by_command_id=command_id,
            draw_seed=draw_seed,
            main_seed_count=main_seed_count,
            qualification_seed_count=0,
            field_sequence=field_sequence,
            capacity=capacity,
            source_kind=(
                "finals_effective_participant_state"
                if effective_state is not None
                else "finals_participant_selection"
            ),
            finals_participant_selection_fingerprint=selection.fingerprint,
            finals_effective_participant_state_fingerprint=(
                effective_state.fingerprint if effective_state is not None else None
            ),
            finals_race_snapshot_fingerprint=selection.race_snapshot_fingerprint,
            tournament_format_authority_fingerprint=format_authority.fingerprint,
            finals_target_season_index=selection.target_season_index,
            entry_field_fingerprint=field.fingerprint,
            direct_main_player_ids=race_order,
            qualification_player_ids=(),
            qualifier_placeholder_ids=(),
            withdrawn_player_ids=(
                effective_state.withdrawn_player_ids
                if effective_state is not None
                else ()
            ),
            main_seed_player_ids=race_order[:main_seed_count],
            qualification_seed_player_ids=(),
        )

    @staticmethod
    def build_finals_replacement_revision(
        *,
        previous: TournamentDrawInputAuthority,
        selection,
        effective_state,
        field: TournamentEntryField,
        format_authority,
        command_id: str,
        draw_seed: int,
    ) -> TournamentDrawInputAuthority:
        """Build a successor Finals Draw Input for an append-only Draw revision.

        Tournament Format is immutable and remains bound to the original pre-draw
        Entry Field.  A replacement revision therefore preserves that frozen Format
        fingerprint while binding the successor Draw Input to the latest effective
        Finals participant state and successor Entry Field.
        """

        if previous.source_kind not in {
            "finals_participant_selection",
            "finals_effective_participant_state",
        }:
            raise ValueError(
                "Finals replacement Draw Input requires a Finals predecessor"
            )
        if field.source_kind != "finals_effective_participant_state":
            raise ValueError(
                "Finals replacement Draw Input requires effective Finals Entry Field"
            )
        scope = (
            selection.run_id,
            selection.branch_id,
            selection.finals_event_id,
            selection.target_season_index,
        )
        if (
            previous.run_id,
            previous.branch_id,
            previous.event_id,
            previous.finals_target_season_index,
        ) != scope:
            raise ValueError("Finals replacement predecessor scope mismatch")
        if (
            field.run_id,
            field.branch_id,
            field.event_id,
            field.finals_target_season_index,
        ) != scope:
            raise ValueError("Finals replacement Entry Field scope mismatch")
        if (
            effective_state.run_id,
            effective_state.branch_id,
            effective_state.finals_event_id,
            effective_state.target_season_index,
        ) != scope:
            raise ValueError("Finals replacement effective-state scope mismatch")
        if (
            previous.finals_participant_selection_fingerprint
            != selection.fingerprint
            or field.finals_participant_selection_fingerprint
            != selection.fingerprint
            or effective_state.initial_selection_fingerprint
            != selection.fingerprint
        ):
            raise ValueError(
                "Finals replacement Draw Input participant-selection binding is stale"
            )
        if (
            previous.finals_race_snapshot_fingerprint
            != selection.race_snapshot_fingerprint
            or field.finals_race_snapshot_fingerprint
            != selection.race_snapshot_fingerprint
            or effective_state.race_snapshot_fingerprint
            != selection.race_snapshot_fingerprint
        ):
            raise ValueError(
                "Finals replacement Draw Input frozen Race binding is stale"
            )
        if (
            field.finals_effective_participant_state_fingerprint
            != effective_state.fingerprint
        ):
            raise ValueError(
                "Finals replacement Entry Field does not bind effective state"
            )
        if (
            format_authority.run_id,
            format_authority.branch_id,
            format_authority.event_id,
            format_authority.target_season_index,
            format_authority.fingerprint,
        ) != (
            selection.run_id,
            selection.branch_id,
            selection.finals_event_id,
            selection.target_season_index,
            previous.tournament_format_authority_fingerprint,
        ):
            raise ValueError(
                "Finals replacement Draw Input Format authority is stale"
            )
        if format_authority.format_kind != "knockout":
            raise ValueError(
                "Finals replacement Draw revision currently supports pure knockout only"
            )

        race_order = tuple(player.player_id for player in effective_state.participants)
        if (
            field.seed_order_player_ids != race_order
            or field.direct_main_player_ids != race_order
        ):
            raise ValueError(
                "Finals replacement Entry Field no longer preserves frozen Race order"
            )
        if (
            field.capacity.geometry_kind != "fixed_participant_field"
            or field.capacity.main_draw_size != effective_state.participant_capacity
        ):
            raise ValueError(
                "Finals replacement Entry Field capacity differs from effective state"
            )

        capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=len(race_order)
        )
        if capacity != previous.capacity:
            raise ValueError(
                "Finals replacement cannot change frozen knockout bracket capacity"
            )
        main_seed_count = canonical_classic_seed_count(
            bracket_capacity=capacity.main_draw_size,
            actual_player_count=len(race_order),
        )
        return TournamentDrawInputAuthority(
            schema_version="tournament_draw_input_authority.v11",
            run_id=field.run_id,
            branch_id=field.branch_id,
            event_id=field.event_id,
            committed_by_command_id=command_id,
            draw_seed=draw_seed,
            main_seed_count=main_seed_count,
            qualification_seed_count=0,
            field_sequence=previous.field_sequence + 1,
            capacity=capacity,
            source_kind="finals_effective_participant_state",
            finals_participant_selection_fingerprint=selection.fingerprint,
            finals_effective_participant_state_fingerprint=effective_state.fingerprint,
            finals_race_snapshot_fingerprint=selection.race_snapshot_fingerprint,
            tournament_format_authority_fingerprint=format_authority.fingerprint,
            finals_target_season_index=selection.target_season_index,
            entry_field_fingerprint=field.fingerprint,
            direct_main_player_ids=race_order,
            qualification_player_ids=(),
            qualifier_placeholder_ids=(),
            withdrawn_player_ids=effective_state.withdrawn_player_ids,
            main_seed_player_ids=race_order[:main_seed_count],
            qualification_seed_player_ids=(),
        )

    @staticmethod
    def build(
        *,
        authority: TournamentRankingSnapshotAuthority | DrawPublications,
        field: TournamentEntryField,
        field_sequence: int,
        command_id: str,
        draw_seed: int,
        main_seed_count: int | None,
        qualification_seed_count: int | None,
        schema_version: DrawInputSchemaVersion = "tournament_draw_input_authority.v1",
        wild_card_authority: TournamentWildCardAuthority | None = None,
        qualification_wild_card_authority: QualificationWildCardAuthority | None = None,
        qualification_seed_rule: QualificationSeedRule | None = None,
    ) -> TournamentDrawInputAuthority:
        from beta_engine.domain.tournaments.phase_rankings import DrawPublications

        publications = None
        if isinstance(authority, DrawPublications):
            publications = DrawPublications.model_validate_json(authority.model_dump_json())
            reservations = (wild_card_authority, qualification_wild_card_authority)
            reserved = any(row is not None for row in reservations)
            if (reserved != publications.entry.policy.requires_reviewed_places
                    or (reserved and schema_version != TEMPLATE_DRAW)
                    or any(row is not None and row.resolved_by_command_id != command_id for row in reservations)
                    or schema_version == "tournament_draw_input_authority.v1"):
                raise ValueError("PHASE_RANKING_DRAW_SCOPE")
            if wild_card_authority is not None and qualification_wild_card_authority is None:
                # The Q authority replays Main itself when both are supplied.
                require_resolved_main(field, field_sequence, wild_card_authority)
            authority = publications.entry
        if (field.run_id, field.branch_id, field.event_id) != (
            authority.run_id,
            authority.branch_id,
            authority.event_id,
        ):
            raise ValueError(
                "Tournament Entry Field scope differs from ranking authority"
            )
        if (
            field.tournament_ranking_authority_fingerprint != authority.fingerprint
            or field.ranking_snapshot_fingerprint
            != authority.ranking_snapshot_fingerprint
        ):
            raise ValueError(
                "Tournament Entry Field is not bound to the supplied ranking authority"
            )
        wc_players, qualification_players = _committed_players(field, field_sequence, wild_card_authority)

        q_wc = qualification_wild_card_authority
        if (schema_version == TEMPLATE_DRAW) != (qualification_seed_rule is not None):
            raise ValueError("Q_SEED_RULE_SCHEMA_MISMATCH")
        qualification_players = _qualification_players(
            schema_version, field, field_sequence, wild_card_authority, q_wc, qualification_players,
        )

        if schema_version in {
            "tournament_draw_input_authority.v2",
            "tournament_draw_input_authority.v3",
            "tournament_draw_input_authority.v12",
            "tournament_draw_input_authority.v13",
            "tournament_draw_input_authority.v14",
        }:
            canonical_main = canonical_classic_seed_count(
                bracket_capacity=field.capacity.main_draw_size,
                actual_player_count=len(field.direct_main_player_ids) + len(wc_players),
            )
            canonical_qualification = canonical_qualification_seed_count(
                capacity=field.capacity,
                actual_player_count=len(qualification_players),
                pad_sections=schema_version == "tournament_draw_input_authority.v12",
            )
            if qualification_seed_rule is not None:
                canonical_qualification = qualification_seed_rule.seed_count
                canonical_main = qualification_seed_rule.main_count(
                    canonical_main, entrants=field.capacity.main_draw_size - field.capacity.bye_slots,
                    wild_cards=len(wc_players),
                )
            if main_seed_count is not None and main_seed_count != canonical_main:
                raise ValueError(
                    "Requested Main seed count differs from Master §15.2"
                )
            if (
                qualification_seed_count is not None
                and qualification_seed_count != canonical_qualification
            ):
                raise ValueError(
                    "Requested Qualification seed count differs from Master §15.2/15.6"
                )
            main_seed_count = canonical_main
            qualification_seed_count = canonical_qualification
        else:
            if main_seed_count is None or qualification_seed_count is None:
                raise ValueError(
                    "Historical Draw Input v1 requires explicit seed counts"
                )

        if main_seed_count > len(field.direct_main_player_ids) + len(wc_players):
            raise ValueError("Main seed count exceeds canonical Main field")
        if qualification_seed_count > len(qualification_players):
            raise ValueError(
                "Qualification seed count exceeds canonical Qualification field"
            )

        # The later seed lists can only reorder already admitted players.
        if publications is not None:
            qualification_players = publications.ordered_qualification(qualification_players)
        seed_source = publications.main_seed if publications is not None else authority
        commitment = publications if publications is not None else authority
        rank_by_player = {
            row.player_id: row.rank for row in seed_source.ranking_snapshot.rows
        }
        main_players = tuple(
            sorted(
                (*field.direct_main_player_ids, *wc_players),
                key=lambda player_id: (
                    rank_by_player.get(player_id) is None,
                    rank_by_player.get(player_id) or 10**9,
                    player_id,
                ),
            )
        )
        main_seed_player_ids = main_players[:main_seed_count]
        qualification_seed_player_ids = qualification_players[
            :qualification_seed_count
        ]
        qualifier_placeholder_ids = tuple(
            f"Q{index}"
            for index in range(1, field.capacity.qualifier_spots + 1)
        )
        return TournamentDrawInputAuthority(
            schema_version=schema_version,
            qualification_seed_rule=qualification_seed_rule,
            qualification_initial_byes=(
                field.capacity.qualification_draw_size - len(qualification_players)
                if qualification_seed_rule and qualification_seed_rule.qualification_fill_policy else None
            ),
            run_id=authority.run_id,
            branch_id=authority.branch_id,
            event_id=authority.event_id,
            committed_by_command_id=command_id,
            draw_seed=draw_seed,
            main_seed_count=main_seed_count,
            qualification_seed_count=qualification_seed_count,
            field_sequence=field_sequence,
            capacity=field.capacity,
            tournament_ranking_authority_fingerprint=commitment.fingerprint,
            ranking_snapshot_fingerprint=commitment.ranking_snapshot_fingerprint,
            entry_field_fingerprint=field.fingerprint,
            wild_card_authority_fingerprint=(
                wild_card_authority.fingerprint
                if wild_card_authority is not None
                else None
            ),
            direct_main_player_ids=field.direct_main_player_ids,
            wild_card_player_ids=wc_players,
            qualification_player_ids=qualification_players,
            qualification_wild_card_authority_fingerprint=q_wc.fingerprint if q_wc else None,
            qualification_wild_card_player_ids=q_wc.active_player_ids if q_wc else (),
            qualification_wild_card_slot_count=q_wc.slot_count if q_wc else 0,
            qualifier_placeholder_ids=qualifier_placeholder_ids,
            withdrawn_player_ids=field.withdrawn_player_ids,
            main_seed_player_ids=main_seed_player_ids,
            qualification_seed_player_ids=qualification_seed_player_ids,
        )


def _released_qualifiers_for_ll(previous, draw, vacated, has_released_wc):
    """Only v6/v7 leave a vacated Q place implicit in the physical Draw."""
    if (not has_released_wc and previous.schema_version != "tournament_draw_input_authority.v8"
            and previous.schema_version not in Q_WC_DRAW_INPUT_SCHEMAS):
        return previous.released_qualifier_placeholder_ids
    released = previous.released_qualifier_placeholder_ids
    if draw is not None:
        if draw.draw_input_fingerprint != previous.fingerprint:
            raise ValueError("LL predecessor Draw/Input binding mismatch")
        active = {slot.placeholder_id for slot in draw.main.slots if slot.entrant_kind == "qualifier_placeholder"}
        missing = tuple(q for q in previous.qualifier_placeholder_ids if q not in active)
        if previous.schema_version in {"tournament_draw_input_authority.v6", "tournament_draw_input_authority.v7"}:
            released = missing
        elif set(released) != set(missing):
            raise ValueError("LL predecessor released Q links differ from physical Draw")
    return (*released, vacated) if vacated is not None else released


def _committed_players(field, field_sequence, wild_card_authority):
    if not field.capacity.wild_card_slots:
        if wild_card_authority is not None:
            raise ValueError("Wild Card authority supplied for event without WC capacity")
        return (), field.qualification_player_ids
    if wild_card_authority is None:
        raise ValueError(
            "Canonical draw input commitment requires resolved Wild Card authority"
        )
    if (
        wild_card_authority.run_id,
        wild_card_authority.branch_id,
        wild_card_authority.event_id,
        wild_card_authority.entry_field_fingerprint,
        wild_card_authority.field_sequence,
    ) != (
        field.run_id,
        field.branch_id,
        field.event_id,
        field.fingerprint,
        field_sequence,
    ):
        raise ValueError("Wild Card authority is stale for committed Entry Field")
    if len(wild_card_authority.active_wild_card_player_ids) != field.capacity.wild_card_slots:
        raise ValueError("All reserved Wild Card slots must be resolved before Draw Input")
    return wild_card_authority.active_wild_card_player_ids, wild_card_authority.adjusted_qualification_player_ids


def _qualification_players(schema_version, field, field_sequence, main, q_wc, players):
    if q_wc is None:
        if schema_version == "tournament_draw_input_authority.v13":
            raise ValueError("Draw Input v13 requires Qualification WC authority")
        return players
    if schema_version not in {"tournament_draw_input_authority.v13", TEMPLATE_DRAW}:
        raise ValueError("Qualification WC requires Draw Input v13")
    q_wc.verify_sources(field=field, main_wild_cards=main, field_sequence=field_sequence)
    if len(q_wc.active_player_ids) != q_wc.slot_count:
        raise ValueError("All reserved Qualification WC slots must be resolved before Draw Input")
    return q_wc.qualification_player_ids
