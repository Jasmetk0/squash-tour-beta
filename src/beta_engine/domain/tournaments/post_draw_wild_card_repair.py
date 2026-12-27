"""Canonical post-draw Reserve Wild Card replacement authority."""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayerReplacementCutoffAuthority,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
)


class TournamentPostDrawWildCardRepairAuthority(FrozenInput):
    schema_version: Literal[
        "tournament_post_draw_wild_card_repair.v1",
        "tournament_post_draw_wild_card_repair.v2",
        "tournament_post_draw_wild_card_repair.v3",
        "tournament_post_draw_wild_card_repair.v4",
    ] = "tournament_post_draw_wild_card_repair.v1"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    command_id: str = Field(min_length=1, max_length=128)
    base_wild_card_authority_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    predecessor_draw_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    predecessor_draw_input_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    wildcard_index: int = Field(ge=1)
    physical_slot_index: int = Field(ge=1)
    withdrawn_player_id: str = Field(min_length=1)
    replacement_player_id: str = Field(min_length=1)
    reserve_ordinal: int = Field(ge=1)
    replacement_source: Literal["external_reserve", "qualification"] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    qualification_section_id: str | None = Field(
        default=None,
        min_length=1,
        exclude_if=lambda value: value is None,
    )
    qualification_physical_slot_index: int | None = Field(
        default=None,
        ge=1,
        exclude_if=lambda value: value is None,
    )
    qualification_backfill_player_id: str | None = Field(
        default=None,
        min_length=1,
        exclude_if=lambda value: value is None,
    )
    qualification_backfill_ordinal: int | None = Field(
        default=None,
        ge=1,
        exclude_if=lambda value: value is None,
    )
    vacated_main_seed_number: int | None = Field(
        default=None,
        ge=1,
        exclude_if=lambda value: value is None,
    )
    vacated_qualification_seed_number: int | None = Field(
        default=None,
        ge=1,
        exclude_if=lambda value: value is None,
    )
    unavailable_player_ids: tuple[str, ...] = ()
    replacement_cutoff_authority: TournamentPlayerReplacementCutoffAuthority

    def _validate_v1_fields(self) -> None:
        if any(
            value is not None
            for value in (
                self.replacement_source,
                self.qualification_section_id,
                self.qualification_physical_slot_index,
                self.qualification_backfill_player_id,
                self.qualification_backfill_ordinal,
                self.vacated_main_seed_number,
                self.vacated_qualification_seed_number,
            )
        ):
            raise ValueError("Historical RWC v1 cannot carry later repair evidence")

    def _validate_v4_fields(self) -> None:
        if (
            self.replacement_source != "qualification"
            or self.qualification_physical_slot_index is None
            or self.qualification_backfill_player_id is not None
            or self.qualification_backfill_ordinal is not None
        ):
            raise ValueError(
                "RWC v4 requires Qualification promotion with exhausted below-cut backfill (Q-BYE)"
            )

    def _validate_v2_v3_fields(self) -> None:
        if self.replacement_source is None:
            raise ValueError("RWC v2/v3 requires replacement-source evidence")
        q_values = (
            self.qualification_physical_slot_index,
            self.qualification_backfill_player_id,
            self.qualification_backfill_ordinal,
        )
        if self.replacement_source == "qualification":
            if any(value is None for value in q_values):
                raise ValueError(
                    "Qualification RWC promotion requires exact Q slot and backfill evidence"
                )
            if self.qualification_backfill_player_id in {
                self.withdrawn_player_id,
                self.replacement_player_id,
            }:
                raise ValueError("Qualification RWC backfill identity is invalid")
        elif any(value is not None for value in q_values) or self.qualification_section_id is not None:
            raise ValueError("External RWC repair cannot carry Qualification backfill evidence")
        if self.schema_version == "tournament_post_draw_wild_card_repair.v2":
            if (
                self.vacated_main_seed_number is not None
                or self.vacated_qualification_seed_number is not None
            ):
                raise ValueError("RWC v2 cannot carry frozen seed vacancies")
        elif (
            self.vacated_main_seed_number is None
            and self.vacated_qualification_seed_number is None
        ):
            raise ValueError("RWC v3 requires at least one frozen seed vacancy")

    @model_validator(mode="after")
    def validate_repair(self):
        if self.withdrawn_player_id == self.replacement_player_id:
            raise ValueError("RWC repair cannot replace a player with itself")
        if tuple(sorted(set(self.unavailable_player_ids))) != self.unavailable_player_ids:
            raise ValueError("RWC unavailable identities must be sorted and unique")
        if self.schema_version == "tournament_post_draw_wild_card_repair.v1":
            self._validate_v1_fields()
        elif self.schema_version == "tournament_post_draw_wild_card_repair.v4":
            self._validate_v4_fields()
        else:
            self._validate_v2_v3_fields()
        cutoff = self.replacement_cutoff_authority
        if (
            cutoff.run_id,
            cutoff.branch_id,
            cutoff.event_id,
            cutoff.player_id,
        ) != (
            self.run_id,
            self.branch_id,
            self.event_id,
            self.withdrawn_player_id,
        ):
            raise ValueError("RWC replacement cutoff scope mismatch")
        if cutoff.status != "replacement_open":
            raise ValueError("RWC repair requires replacement-open cutoff authority")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(
            json.dumps(
                self.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()


_Q_WC_REPAIR_SCHEMAS = frozenset(
    {
        "tournament_draw_input_authority.v13",
        "tournament_draw_input_authority.q_wc_repair.v1",
    }
)


def _validate_q_wc_repair_binding(
    predecessor_draw_input: TournamentDrawInputAuthority,
    scope: tuple[str, str, str],
    qualification_wild_card_authority,
) -> bool:
    is_q_wc = predecessor_draw_input.schema_version in _Q_WC_REPAIR_SCHEMAS
    if not is_q_wc:
        if qualification_wild_card_authority is not None:
            raise ValueError(
                "Non-Q-WC post-draw RWC repair cannot carry Qualification WC authority"
            )
        return False
    if qualification_wild_card_authority is None:
        raise ValueError(
            "Post-draw RWC repair on Q-WC Draw Input requires matching Qualification WC authority"
        )
    q_scope = (
        qualification_wild_card_authority.run_id,
        qualification_wild_card_authority.branch_id,
        qualification_wild_card_authority.event_id,
    )
    if (
        q_scope != scope
        or qualification_wild_card_authority.fingerprint
        != predecessor_draw_input.qualification_wild_card_authority_fingerprint
    ):
        raise ValueError(
            "Post-draw RWC repair on Q-WC Draw Input requires matching Qualification WC authority"
        )
    return True


def _resolve_active_wc_ordinal(
    predecessor_draw_input: TournamentDrawInputAuthority,
    withdrawn_player_id: str,
) -> int:
    wc_players = predecessor_draw_input.wild_card_player_ids
    if wc_players.count(withdrawn_player_id) != 1:
        raise ValueError("RWC repair withdrawal is not an active WC holder")
    compact_index = wc_players.index(withdrawn_player_id)
    if not predecessor_draw_input.released_wild_card_slot_ordinals:
        return compact_index + 1
    released = set(predecessor_draw_input.released_wild_card_slot_ordinals)
    active_ordinals = tuple(
        ordinal
        for ordinal in range(1, predecessor_draw_input.capacity.wild_card_slots + 1)
        if ordinal not in released
    )
    if len(active_ordinals) != len(wc_players):
        raise ValueError("Active WC identities do not map to WC-slot ordinals")
    return active_ordinals[compact_index]


class TournamentPostDrawWildCardRepairAuthorityBuilder:
    @staticmethod
    def build(
        *,
        predecessor: TournamentDrawAuthority,
        predecessor_draw_input: TournamentDrawInputAuthority,
        base_wild_card_authority: TournamentWildCardAuthority,
        command_id: str,
        withdrawn_player_id: str,
        unavailable_player_ids: tuple[str, ...],
        replacement_cutoff_authority: TournamentPlayerReplacementCutoffAuthority,
        qualification_wild_card_authority=None,
    ) -> TournamentPostDrawWildCardRepairAuthority:
        scope = (predecessor.run_id, predecessor.branch_id, predecessor.event_id)
        if (
            predecessor_draw_input.run_id,
            predecessor_draw_input.branch_id,
            predecessor_draw_input.event_id,
        ) != scope:
            raise ValueError("RWC predecessor Draw Input scope mismatch")
        if (
            base_wild_card_authority.run_id,
            base_wild_card_authority.branch_id,
            base_wild_card_authority.event_id,
        ) != scope:
            raise ValueError("RWC base Wild Card authority scope mismatch")
        if (
            predecessor.draw_input_fingerprint
            != predecessor_draw_input.fingerprint
        ):
            raise ValueError("RWC predecessor Draw/Input binding mismatch")
        if (
            predecessor_draw_input.wild_card_authority_fingerprint
            != base_wild_card_authority.fingerprint
        ):
            raise ValueError("RWC repair references a different base Wild Card authority")
        if predecessor_draw_input.schema_version not in {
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
            raise ValueError("Post-draw RWC repair requires canonical WC Draw Input")
        _validate_q_wc_repair_binding(
            predecessor_draw_input, scope, qualification_wild_card_authority
        )
        wildcard_index = _resolve_active_wc_ordinal(
            predecessor_draw_input, withdrawn_player_id
        )

        matching_slots = [
            slot
            for slot in predecessor.main.slots
            if slot.player_id == withdrawn_player_id
        ]
        if len(matching_slots) != 1:
            raise ValueError("RWC repair cannot resolve the withdrawn physical slot")
        slot = matching_slots[0]
        if slot.entry_status != "wild_card":
            raise ValueError("RWC repair target physical slot is not a WC slot")
        vacated_main_seed_number = slot.seed_number

        unavailable = set(base_wild_card_authority.unavailable_player_ids)
        unavailable.update(unavailable_player_ids)
        unavailable.update(predecessor_draw_input.withdrawn_player_ids)
        unavailable.add(withdrawn_player_id)

        main_players = {
            item.player_id
            for item in predecessor.main.slots
            if item.player_id is not None
        }
        qualification_players = {
            item.player_id
            for bracket in predecessor.qualification_brackets
            for item in bracket.slots
            if item.player_id is not None
        }

        replacement_player_id = None
        reserve_ordinal = None
        replacement_source = None
        qualification_section_id = None
        qualification_physical_slot_index = None
        qualification_backfill_player_id = None
        qualification_backfill_ordinal = None
        vacated_qualification_seed_number = None

        for ordinal, reserve in enumerate(
            base_wild_card_authority.reserve_wild_card_player_ids,
            start=1,
        ):
            if reserve in unavailable:
                continue
            if reserve in main_players:
                # Direct/Main or already-used WC players do not need another WC.
                continue
            replacement_player_id = reserve
            reserve_ordinal = ordinal
            replacement_source = (
                "qualification" if reserve in qualification_players else "external_reserve"
            )
            break

        if replacement_player_id is None or reserve_ordinal is None:
            raise ValueError(
                "No external RWC is available; ordinary replacement fallback is required"
            )

        schema_version = "tournament_post_draw_wild_card_repair.v1"
        if replacement_source == "qualification":
            schema_version = "tournament_post_draw_wild_card_repair.v2"
            matches = [
                (bracket.section_id, item)
                for bracket in predecessor.qualification_brackets
                for item in bracket.slots
                if item.player_id == replacement_player_id
            ]
            if len(matches) != 1:
                raise ValueError(
                    "Qualification RWC promotion cannot resolve one physical Q slot"
                )
            qualification_section_id, qualification_slot = matches[0]
            qualification_physical_slot_index = qualification_slot.slot_index
            vacated_qualification_seed_number = qualification_slot.seed_number

            active_players = main_players | qualification_players
            below_cut_pool = (
                qualification_wild_card_authority.below_cut_player_ids
                if qualification_wild_card_authority is not None
                else base_wild_card_authority.adjusted_below_qualification_cut_player_ids
            )
            for ordinal, candidate in enumerate(below_cut_pool, start=1):
                if candidate in unavailable or candidate in active_players:
                    continue
                qualification_backfill_player_id = candidate
                qualification_backfill_ordinal = ordinal
                break
            if qualification_backfill_player_id is None:
                schema_version = "tournament_post_draw_wild_card_repair.v4"

        if (
            schema_version != "tournament_post_draw_wild_card_repair.v4"
            and (
                vacated_main_seed_number is not None
                or vacated_qualification_seed_number is not None
            )
        ):
            schema_version = "tournament_post_draw_wild_card_repair.v3"

        return TournamentPostDrawWildCardRepairAuthority(
            schema_version=schema_version,
            run_id=scope[0],
            branch_id=scope[1],
            event_id=scope[2],
            command_id=command_id,
            base_wild_card_authority_fingerprint=base_wild_card_authority.fingerprint,
            predecessor_draw_fingerprint=predecessor.fingerprint,
            predecessor_draw_input_fingerprint=predecessor_draw_input.fingerprint,
            wildcard_index=wildcard_index,
            physical_slot_index=slot.slot_index,
            withdrawn_player_id=withdrawn_player_id,
            replacement_player_id=replacement_player_id,
            reserve_ordinal=reserve_ordinal,
            replacement_source=(
                replacement_source
                if schema_version != "tournament_post_draw_wild_card_repair.v1"
                else None
            ),
            qualification_section_id=qualification_section_id,
            qualification_physical_slot_index=qualification_physical_slot_index,
            qualification_backfill_player_id=qualification_backfill_player_id,
            qualification_backfill_ordinal=qualification_backfill_ordinal,
            vacated_main_seed_number=vacated_main_seed_number,
            vacated_qualification_seed_number=vacated_qualification_seed_number,
            unavailable_player_ids=tuple(sorted(set(unavailable_player_ids))),
            replacement_cutoff_authority=replacement_cutoff_authority,
        )
