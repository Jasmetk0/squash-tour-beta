"""Detached proof of the first native Direct Main withdrawal after Draw Freeze.

This module never executes or writes a repair. The two immutable successors
are for future publication; the existing signed Edition and original
Qualification receipts remain the canonical inputs to historical replay.
"""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.draw_process_authority import (
    TournamentDrawProcessAuthority,
)
from beta_engine.domain.tournaments.draw_revision_authority import (
    TournamentDrawRevision,
    TournamentDrawRevisionBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserFillAuthorityBuilder,
    TournamentLuckyLoserOrderAuthority,
    TournamentLuckyLoserVacancyAuthorityBuilder,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayerReplacementCutoffAuthority,
)

Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Position = Annotated[int, Field(ge=1)]
Identity = Annotated[str, Field(min_length=1)]


class NativeRepairAnchor(FrozenInput):
    schema_version: Literal["native_post_draw_repair_anchor.v1"] = "native_post_draw_repair_anchor.v1"
    run_id: Identity
    branch_id: Identity
    edition_id: Identity
    saved_revision_id: Identity
    saved_root: Digest
    edition_authority_fingerprint: Digest
    draw_fingerprint: Digest
    requested_physical_slot: Position
    withdrawn_player_id: Identity
    qualification_receipts_fingerprint: Digest
    qualification_start_fingerprint: Digest
    order_fingerprint: Digest
    main_cutoff_fingerprint: Digest
    week_ordinal: Annotated[int, Field(ge=0)]
    saved_slot_cursor: Position

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


class NativeFreezeActivation(FrozenInput):
    """Verified persisted activation; not known in the current Portfolio."""
    anchor_fingerprint: Digest
    process_authority: TournamentDrawProcessAuthority
    window_ordinal: Position
    global_slot: Position
    signed_activation_fingerprint: Digest


class NativeAvailabilityDecision(FrozenInput):
    player_id: Identity
    status: Literal["accepted_and_available", "declined", "unavailable"]
    signed_decision_fingerprint: Digest


class NativeAvailabilityPrefix(FrozenInput):
    """Persisted decisions in order; an unknown earlier candidate cannot be skipped."""
    anchor_fingerprint: Digest
    decisions: tuple[NativeAvailabilityDecision, ...] = Field(min_length=1)


class NativePostDrawSuccessor(FrozenInput):
    schema_version: Literal["native_post_draw_successor.v1"] = "native_post_draw_successor.v1"
    anchor: NativeRepairAnchor
    freeze: NativeFreezeActivation
    availability: NativeAvailabilityPrefix
    vacancy: TournamentDrawRevision
    fill: TournamentDrawRevision

    @model_validator(mode="after")
    def validate_lineage(self):
        anchor = self.anchor
        vacancy, fill = self.vacancy, self.fill
        if (
            self.freeze.anchor_fingerprint != anchor.fingerprint
            or self.availability.anchor_fingerprint != anchor.fingerprint
            or vacancy.sequence != 1 or fill.sequence != 2
            or vacancy.predecessor_draw_fingerprint != anchor.draw_fingerprint
            or fill.predecessor_draw_fingerprint != vacancy.successor_draw.fingerprint
            or not vacancy.lucky_loser_vacancy_authority or not fill.lucky_loser_fill_authority
            or vacancy.lucky_loser_vacancy_authority.physical_slot_index != anchor.requested_physical_slot
            or fill.lucky_loser_fill_authority.physical_slot_index != anchor.requested_physical_slot
            or fill.lucky_loser_fill_authority.selected_candidate.player_id != self.availability.decisions[-1].player_id
            or any(rev.process_authority_fingerprint != self.freeze.process_authority.fingerprint
                   for rev in (vacancy, fill))
        ):
            raise ValueError("Native withdrawal successor lineage differs from the signed review anchor")
        return self

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def prepare(
    *,
    authority: CalendarEditionAuthority,
    field: TournamentEntryField,
    # The current anchor/order/cutoffs must be reconstructed from authenticated
    # Saved state (not parsed from the published read DTO). Freeze and decisions
    # must be loaded from verified persisted evidence by a future caller.
    current: NativeRepairAnchor,
    expected: NativeRepairAnchor,
    canonical_order: TournamentLuckyLoserOrderAuthority,
    withdrawn_cutoff: TournamentPlayerReplacementCutoffAuthority,
    qualification_start: TournamentPlayerReplacementCutoffAuthority,
    authenticated_freeze: NativeFreezeActivation,
    authenticated_availability: NativeAvailabilityPrefix,
    command_id: str,
) -> NativePostDrawSuccessor:
    if current != expected:
        raise ValueError("Native withdrawal successor requires the exact current Saved repair anchor")
    binding, draw = authority.canonical_binding, authority.draw
    if (
        not binding or not isinstance(binding.schedule, NativeCanonicalRoundSchedule)
        or not draw or authority.execution_fingerprint != current.edition_authority_fingerprint
        or authority.edition.week.ordinal != current.week_ordinal
    ):
        raise ValueError("Native withdrawal successor must belong to the exact Edition authority")
    scope = (current.run_id, current.branch_id, current.edition_id)
    if (draw.run_id, draw.branch_id, draw.event_id) != scope or draw.fingerprint != current.draw_fingerprint:
        raise ValueError("Native withdrawal successor requires the exact scoped predecessor Draw")
    initial_input = binding.draw_input
    if initial_input.entry_field_fingerprint != field.fingerprint:
        raise ValueError("Native withdrawal requires the exact signed Draw Entry Field")
    if initial_input.lucky_loser_placeholder_ids or initial_input.lucky_loser_player_ids:
        raise ValueError("Native withdrawal successor only supports the first vacancy")
    if len(command_id) > 112 or not command_id.strip():
        raise ValueError("Invalid native withdrawal successor command identity")

    process = authenticated_freeze.process_authority
    if (
        authenticated_freeze.anchor_fingerprint != current.fingerprint
        or (process.run_id, process.branch_id, process.event_id) != scope
        or process.draw_authority_fingerprint != current.draw_fingerprint
        or process.phase_for(draw_type="main", process_window_ordinal=authenticated_freeze.window_ordinal) != "draw_frozen"
        or not authenticated_freeze.global_slot <= current.saved_slot_cursor < min(binding.schedule.main)
    ):
        raise ValueError("Native withdrawal requires the exact activated Main Draw Freeze before first Main slot")
    if (
        (withdrawn_cutoff.run_id, withdrawn_cutoff.branch_id, withdrawn_cutoff.event_id) != scope
        or withdrawn_cutoff.fingerprint != current.main_cutoff_fingerprint
        or withdrawn_cutoff.draw_type != "main"
        or withdrawn_cutoff.player_id != current.withdrawn_player_id
        or withdrawn_cutoff.status != "replacement_open"
        or withdrawn_cutoff.played_matches
    ):
        raise ValueError("Native withdrawal successor cannot replace after the player's first real Main match")
    if (
        (canonical_order.run_id, canonical_order.branch_id, canonical_order.event_id) != scope
        or canonical_order.draw_authority_fingerprint != current.draw_fingerprint
        or canonical_order.fingerprint != current.order_fingerprint
        or qualification_start.draw_type != "qualification"
        or qualification_start.fingerprint != current.qualification_start_fingerprint
    ):
        raise ValueError("Native withdrawal successor requires the exact frozen Qualification order/start evidence")

    if authenticated_availability.anchor_fingerprint != current.fingerprint:
        raise ValueError("Availability belongs to another Saved withdrawal anchor")
    decisions = authenticated_availability.decisions
    if (
        tuple(row.player_id for row in decisions) != canonical_order.ordered_player_ids[:len(decisions)]
        or decisions[-1].status != "accepted_and_available"
        or any(row.status == "accepted_and_available" for row in decisions[:-1])
        or len({row.signed_decision_fingerprint for row in decisions}) != len(decisions)
    ):
        raise ValueError("Native withdrawal requires explicit availability for the first selectable LL and all earlier candidates")

    vacancy_command, fill_command = command_id + ":vacancy", command_id + ":fill"
    vacancy = TournamentLuckyLoserVacancyAuthorityBuilder.build(
        predecessor=draw, predecessor_draw_input=initial_input, command_id=vacancy_command,
        withdrawn_player_id=current.withdrawn_player_id, lucky_loser_ordinal=1,
        withdrawn_player_cutoff_authority=withdrawn_cutoff, qualification_start_authority=qualification_start,
        qualification_origin_player_ids=initial_input.qualification_player_ids,
    )
    if vacancy.physical_slot_index != current.requested_physical_slot or (
        current.withdrawn_player_id not in initial_input.direct_main_player_ids
    ):
        raise ValueError("Native withdrawal requires the exact Direct Main physical slot")
    vacancy_input = TournamentDrawInputAuthorityBuilder.build_lucky_loser_vacancy(
        previous=initial_input, command_id=vacancy_command, withdrawn_player_id=current.withdrawn_player_id,
        placeholder_id=vacancy.placeholder_id, vacated_main_seed_number=vacancy.vacated_main_seed_number,
    )
    first = TournamentDrawRevisionBuilder.build_frozen_lucky_loser_vacancy(
        predecessor=draw, successor_field=field, successor_draw_input=vacancy_input, process_authority=process,
        main_process_window_ordinal=authenticated_freeze.window_ordinal, sequence=1, command_id=vacancy_command,
        lucky_loser_vacancy_authority=vacancy,
    )
    fill = TournamentLuckyLoserFillAuthorityBuilder.build(
        predecessor=first.successor_draw, predecessor_draw_input=vacancy_input, command_id=fill_command,
        order_authority=canonical_order, unavailable_player_ids=tuple(row.player_id for row in decisions[:-1]),
    )
    if fill.selected_candidate.player_id != decisions[-1].player_id:
        raise ValueError("Native withdrawal selection differs from the verified acceptance")
    fill_input = TournamentDrawInputAuthorityBuilder.build_lucky_loser_fill(
        previous=vacancy_input, command_id=fill_command, placeholder_id=fill.placeholder_id,
        player_id=fill.selected_candidate.player_id,
    )
    last = TournamentDrawRevisionBuilder.build_frozen_lucky_loser_fill(
        predecessor=first.successor_draw, successor_field=field, successor_draw_input=fill_input,
        process_authority=process, main_process_window_ordinal=authenticated_freeze.window_ordinal,
        sequence=2, command_id=fill_command, lucky_loser_fill_authority=fill,
    )
    return NativePostDrawSuccessor(
        anchor=current, freeze=authenticated_freeze, availability=authenticated_availability, vacancy=first, fill=last,
    )
