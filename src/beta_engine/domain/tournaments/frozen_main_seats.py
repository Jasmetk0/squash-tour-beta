"""Reversible, physically bound changes to a frozen Main bracket after Q."""
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.matches import MatchTerminationReason
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.draw_authority import TournamentDrawBracket, TournamentDrawSlot
from beta_engine.domain.tournaments.draw_input_authority import TEMPLATE_DRAW


class FrozenSeat(FrozenInput):
    previous: TournamentDrawSlot
    withdrawn: str = Field(min_length=1)
    replacement: str = Field(min_length=1)
    elimination_match_id: str = Field(min_length=1)
    vacancy_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    def check_entrants(self, qualification):
        # A frozen BYE belongs to the bracket. Only an occupied position
        # can become vacant, even when its first opponent is a BYE.
        if self.previous.entrant_kind not in {"player", "qualifier_placeholder"}:
            raise ValueError("LL_REQUIRES_OCCUPIED_MAIN_SLOT")
        if self.replacement not in qualification:
            raise ValueError("LL_NOT_QUALIFICATION_PLAYER")
        if self.previous.entrant_kind == "qualifier_placeholder":
            if self.withdrawn not in qualification:
                raise ValueError("LL_INVALID_QUALIFIER")
            return
        if self.previous.entry_status is not None or self.previous.player_id != self.withdrawn:
            raise ValueError("LL_NOT_DIRECT_MAIN")

    def check_results(self, records, terminals, q_ids):
        loss = records.get(self.elimination_match_id)
        if self.elimination_match_id not in q_ids or loss is None:
            raise ValueError("LL_PLAYED_LOSS_REQUIRED")
        if loss.loser_player_id != self.replacement or loss.termination_reason != MatchTerminationReason.COMPLETED:
            raise ValueError("LL_PLAYED_LOSS_REQUIRED")
        if self.previous.entrant_kind != "qualifier_placeholder":
            return
        winner = records.get(terminals.get(self.previous.placeholder_id))
        if winner is None or winner.winner_player_id != self.withdrawn:
            raise ValueError("LL_WRONG_QUALIFICATION_WINNER")

    def filled(self, ordinal):
        return TournamentDrawSlot(
            slot_index=self.previous.slot_index, idealized_slot_number=self.previous.idealized_slot_number,
            entrant_kind="player", player_id=self.replacement, entry_status="lucky_loser",
            lucky_loser_placeholder_id=f"LL{ordinal}",
        )


def _bracket(original, slots):
    return TournamentDrawBracket(
        draw_type="main", section_id=original.section_id, bracket_size=original.bracket_size,
        slots=tuple(slots), nodes=original.nodes, bye_slot_indexes=original.bye_slot_indexes,
        seed_positions=tuple(sorted((s.seed_number, s.slot_index) for s in slots if s.seed_number is not None)),
        qualifier_placeholder_slots=tuple((s.placeholder_id, s.slot_index) for s in slots
                                          if s.entrant_kind == "qualifier_placeholder"),
    )


class FrozenMainSeats(FrozenInput):
    """The signed command owns the complete answers. Keep only the slot delta here."""

    schema_version: Literal["frozen_template_seats.v1"]
    command_id: str = Field(min_length=1, max_length=128)
    previous_command: str = Field(min_length=1)
    revision_id: str = Field(min_length=1)
    previous_draw: str = Field(pattern=r"^[0-9a-f]{64}$")
    preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    seats: tuple[FrozenSeat, ...] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def unique(self):
        people = {pid for seat in self.seats for pid in (seat.withdrawn, seat.replacement)}
        if len(people) != 2 * len(self.seats) or len({s.previous.slot_index for s in self.seats}) != len(self.seats):
            raise ValueError("LL_DUPLICATE_MAIN_SEAT")
        return self

    def _check_withdrawals(self, draw, inputs):
        # A Q winner can only release their own section's Main placeholder.
        # The played terminal still has to prove the win in verify_played.
        qualification = set(inputs.qualification_player_ids)
        sections = {b.section_id or f"Q{i}": b.slots for i, b in enumerate(draw.qualification_brackets, 1)}
        for seat in self.seats:
            seat.check_entrants(qualification)
            if seat.previous.entrant_kind != "qualifier_placeholder":
                continue
            slots = sections.get(seat.previous.placeholder_id, ())
            if not any(slot.player_id == seat.withdrawn for slot in slots):
                raise ValueError("LL_WRONG_QUALIFICATION_SECTION")

    def _project(self, draw, *, reverse):
        slots = list(draw.main.slots)
        for number, item in enumerate(self.seats, 1):
            old, new = item.previous, item.filled(number)
            i = old.slot_index - 1
            if not 0 <= i < len(slots) or slots[i] != (new if reverse else old):
                raise ValueError("LL_PHYSICAL_SLOT_CHANGED")
            slots[i] = old if reverse else new
        return draw.model_copy(update={
            "main": _bracket(draw.main, slots),
            "generated_by_command_id": self.previous_command if reverse else self.command_id,
        })

    def original(self, draw):
        if draw.generated_by_command_id != self.command_id:
            raise ValueError("LL_WRONG_SUCCESSOR")
        original = self._project(draw, reverse=True)
        if original.fingerprint != self.previous_draw:
            raise ValueError("LL_ORIGINAL_DRAW_CHANGED")
        return original

    def apply(self, draw, inputs):
        if (inputs.schema_version != TEMPLATE_DRAW or draw.fingerprint != self.previous_draw
                or draw.generated_by_command_id != self.previous_command):
            raise ValueError("LL_WRONG_PREDECESSOR")
        self._check_withdrawals(draw, inputs)
        return self._project(draw, reverse=False)

    def verify_played(self, draw, matches):
        records = {m.match_id: m.result for m in matches}
        terminals = {
            b.section_id or f"Q{number}": max(b.nodes, key=lambda n: n.round_number).node_id
            for number, b in enumerate(draw.qualification_brackets, 1)
        }
        q_ids = {n.node_id for b in draw.qualification_brackets for n in b.nodes}
        for item in self.seats:
            item.check_results(records, terminals, q_ids)
