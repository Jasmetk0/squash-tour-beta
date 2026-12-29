"""Immutable initial Qualification Wild Card cut from frozen eligible applications.

No new eligibility decisions, ordinary fallback, repair or Saved adoption here.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import Field

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
    TournamentWildCardAuthorityBuilder,
    TournamentWildCardSlotResolution,
)


class QualificationWildCardAuthority(FrozenInput):
    schema_version: Literal["qualification_wild_card_authority.v1"] = "qualification_wild_card_authority.v1"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    resolved_by_command_id: str = Field(min_length=1, max_length=128)
    entry_field_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    main_wild_card_authority_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    field_sequence: int = Field(ge=1)
    slot_count: int = Field(gt=0)
    original_player_ids: tuple[str | None, ...]
    reserve_player_ids: tuple[str, ...]
    unavailable_nominee_ids: tuple[str, ...]
    slots: tuple[TournamentWildCardSlotResolution, ...]
    direct_qualification_player_ids: tuple[str, ...]
    qualification_player_ids: tuple[str, ...]
    below_cut_player_ids: tuple[str, ...]

    @property
    def active_player_ids(self) -> tuple[str, ...]:
        return tuple(slot.active_player_id for slot in self.slots if slot.active_player_id is not None)

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(
            self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode()).hexdigest()

    def verify_sources(
        self, *, field: TournamentEntryField,
        main_wild_cards: TournamentWildCardAuthority | None, field_sequence: int,
    ) -> None:
        replay = build_qualification_wild_cards(
            field=field, main_wild_cards=main_wild_cards, field_sequence=field_sequence,
            command_id=self.resolved_by_command_id, slot_count=self.slot_count,
            original_player_ids=self.original_player_ids, reserve_player_ids=self.reserve_player_ids,
            unavailable_nominee_ids=self.unavailable_nominee_ids,
        )
        if replay != self:
            raise ValueError("Qualification WC authority differs from canonical source replay")


def require_resolved_main(field: TournamentEntryField, field_sequence: int, wc: TournamentWildCardAuthority):
    """Validate all slot identities and the adjusted pool against this exact admission cut."""
    replay = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=field_sequence, command_id=wc.resolved_by_command_id,
        original_wild_card_player_ids=wc.original_wild_card_player_ids,
        reserve_wild_card_player_ids=wc.reserve_wild_card_player_ids,
        unavailable_player_ids=wc.unavailable_player_ids,
        decision_week=wc.decision_week, decision_slot_ordinal=wc.decision_slot_ordinal,
        selection_policy_id=wc.selection_policy_id, operator_label=wc.operator_label,
        audit_reason=wc.audit_reason,
    )
    if wc != replay or len(wc.active_wild_card_player_ids) != field.capacity.wild_card_slots:
        raise ValueError("Qualification WC requires authentic fully resolved Main WC")


def build_qualification_wild_cards(
    *, field: TournamentEntryField, main_wild_cards: TournamentWildCardAuthority | None,
    field_sequence: int, command_id: str, slot_count: int,
    original_player_ids: tuple[str | None, ...],
    reserve_player_ids: tuple[str, ...] = (),
    unavailable_nominee_ids: tuple[str, ...] = (),
) -> QualificationWildCardAuthority:
    """Reserve QWC before cutting ordinary Q places; preserve frozen ranking order.

    All nominees must have an active frozen application or already occupy a Main WC
    place. Unavailable nomination evidence does not withdraw an ordinary application.
    An unresolved slot is visible but cannot be committed to an initial Draw.
    """
    cap = field.capacity
    if field.mode != "initial" or field.source_kind != "ranking_applications" or cap.geometry_kind != "classic_bracket":
        raise ValueError("Qualification WC requires an initial classic ranking field")
    if not 0 < slot_count <= cap.qualification_draw_size or len(original_player_ids) != slot_count:
        raise ValueError("Qualification WC nomination count differs from reserved capacity")
    if len(field.direct_main_player_ids) != cap.direct_main_slots:
        raise ValueError("Qualification WC requires a fully resolved direct Main cut")
    main = set(field.direct_main_player_ids)
    main_fp = None
    pool = (*field.qualification_player_ids, *field.below_qualification_cut_player_ids)
    if cap.wild_card_slots:
        if main_wild_cards is None:
            raise ValueError("Qualification WC requires resolved Main WC authority")
        wc = main_wild_cards
        require_resolved_main(field, field_sequence, wc)
        main.update(wc.active_wild_card_player_ids)
        main_fp = wc.fingerprint
        pool = (*wc.adjusted_qualification_player_ids, *wc.adjusted_below_qualification_cut_player_ids)
    elif main_wild_cards is not None:
        raise ValueError("Unexpected Main WC authority")
    originals = tuple(p for p in original_player_ids if p is not None)
    for ids in (originals, reserve_player_ids, unavailable_nominee_ids):
        if len(set(ids)) != len(ids) or any(not p for p in ids):
            raise ValueError("Qualification WC identity list contains duplicate or empty players")
    nominees = set(originals) | set(reserve_player_ids)
    if not nominees <= (set(pool) | main) or not set(unavailable_nominee_ids) <= nominees:
        raise ValueError("Qualification WC nominee lacks frozen eligible field evidence")
    if set(pool) & main or len(set(pool)) != len(pool):
        raise ValueError("Qualification WC pool overlaps Main field or contains duplicates")
    direct_count = cap.qualification_draw_size - slot_count
    if len(pool) < direct_count:
        raise ValueError("Qualification WC requires a fully resolved direct Qualification cut")
    direct = pool[:direct_count]
    occupied = main | set(direct)
    eligible = set(pool) - occupied - set(unavailable_nominee_ids)
    # Reserve valid originals globally before filling released slots from ordered reserves.
    protected = set(originals) & eligible
    used = set(protected)
    reserve_cursor = 0
    slots = []
    for index, original in enumerate(original_player_ids, 1):
        active = original if original in protected else None
        source = "original_wc" if active is not None else "unfilled"
        ordinal = None
        if active is None:
            while reserve_cursor < len(reserve_player_ids):
                candidate = reserve_player_ids[reserve_cursor]
                reserve_cursor += 1
                if candidate in eligible and candidate not in used:
                    active = candidate
                    used.add(candidate)
                    source = "reserve_wc"
                    ordinal = reserve_cursor
                    break
        slots.append(TournamentWildCardSlotResolution(
            wildcard_index=index, original_player_id=original, active_player_id=active,
            source=source, reserve_ordinal=ordinal,
            released_because_direct_acceptance=original in (set(field.direct_main_player_ids) | set(direct)),
        ))
    selected = set(direct) | used
    return QualificationWildCardAuthority(
        run_id=field.run_id, branch_id=field.branch_id, event_id=field.event_id,
        resolved_by_command_id=command_id, entry_field_fingerprint=field.fingerprint,
        main_wild_card_authority_fingerprint=main_fp, field_sequence=field_sequence,
        slot_count=slot_count, original_player_ids=original_player_ids,
        reserve_player_ids=reserve_player_ids, unavailable_nominee_ids=unavailable_nominee_ids,
        slots=tuple(slots), direct_qualification_player_ids=direct,
        qualification_player_ids=tuple(p for p in pool if p in selected),
        below_cut_player_ids=tuple(p for p in pool if p not in selected),
    )
