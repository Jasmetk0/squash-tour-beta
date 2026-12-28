"""Confirm a reviewed LL seat preview on one clean Saved template Draw."""
import re
from typing import Literal

from pydantic import Field, ValidationError

from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.frozen_main_seats import FrozenMainSeats, FrozenSeat
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.ordinary_replacement_window import (
    FrozenWindow, _chronological_withdrawals, _require_frozen_process,
)
from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
from beta_engine.experiment_gen2.template_seat_preview import preview_template_seats


_RECEIPT_MISMATCH = "LL_RECEIPT_MISMATCH"


class SeatCommand(FrozenInput):
    schema_version: Literal["native_template_seats.v1"]
    selection: NativeTemplatePackage
    ranking_policy_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    window: FrozenWindow
    preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


def _confirm(runtime, authority, command, intent):
    binding = authority.canonical_binding
    if (binding is None or binding.main_repair is not None
            or binding.post_draw_revision_fingerprints or authority.result_confirmed):
        raise ValueError("LL_REQUIRES_ORIGINAL_DRAW")
    preview = preview_template_seats(
        runtime, intent.selection, binding, ranking_policy_sha256=intent.ranking_policy_sha256,
        window=intent.window,
    )
    if preview.fingerprint != intent.preview_fingerprint:
        raise ValueError("LL_PREVIEW_CHANGED")
    draw = authority.draw
    seats = tuple(FrozenSeat(
        previous=draw.main.slots[row.vacancy.physical_slot_index-1],
        withdrawn=row.vacancy.withdrawn_player_id, replacement=row.candidate.player_id,
        vacancy_fingerprint=row.vacancy.fingerprint, elimination_match_id=row.candidate.elimination_match_id,
    ) for row in preview.seats)
    return FrozenMainSeats(
        schema_version="frozen_template_seats.v1", command_id=command.command_id,
        previous_command=draw.generated_by_command_id, previous_draw=draw.fingerprint,
        revision_id=runtime.head_id, preview_fingerprint=preview.fingerprint, seats=seats,
    )


def apply_seats(runtime, state, command):
    intent = SeatCommand.model_validate_json(u_text(command.data))
    if (command.edition_id is not None or state != runtime.signed or runtime.pending
            or intent.window.revision_id != runtime.head_id):
        raise ValueError("LL_STALE_REVISION")
    eid = intent.window.process.event_id
    target = next((e for e in state.editions if e.edition.edition_id == eid), None)
    if target is None:
        raise ValueError("LL_REQUIRES_ACTIVE_EDITION")
    repair = _confirm(runtime, target, command, intent)
    binding = target.canonical_binding.model_copy(update={"main_repair": repair})
    updated = target.model_copy(update={
        "draw": repair.apply(target.draw, binding.draw_input), "canonical_binding": binding,
        "draw_command_id": command.command_id,
    })
    updated.validate_sources()
    rows = tuple(updated if row is target else row for row in state.editions)
    result = {"command_id": command.command_id, "action": command.action, "manual_save_required": True,
              "template_seats": repair.model_dump(mode="json"), "effective_draw": updated.draw.fingerprint}
    return state.model_copy(update={"editions": rows}), result


def verify_receipt(binding, draw_receipt, receipt):
    from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority

    repair = binding.main_repair
    if receipt is None or receipt.request.get("explicit_confirmation") is not True:
        raise ValueError("LL_MISSING_CONFIRMATION")
    try:
        confirmation = CalendarTourCommit.model_validate(receipt.request)
    except ValidationError as exc:
        raise ValueError(_RECEIPT_MISMATCH) from exc
    # Seat changes require an existing Saved Tour. Replay verifies the
    # digests against the pre-command state available at that revision.
    tour_fingerprint = confirmation.command.expected_tour_fingerprint
    if (not re.fullmatch(r"[0-9a-f]{64}", tour_fingerprint or "")
            or not confirmation.matches_request(receipt.request)):
        raise ValueError(_RECEIPT_MISMATCH)
    original = TournamentDrawAuthority.model_validate_json(u_text(draw_receipt.result["draw"]))
    successor = repair.apply(original, binding.draw_input)
    _verify_confirmation(confirmation.command, repair, binding.draw_input.event_id, original)
    _verify_result(receipt, repair, successor)


def _verify_result(receipt, repair, successor):
    result = receipt.result
    identity = receipt.command_id, result.get("command_id"), result.get("action")
    if identity != (repair.command_id, repair.command_id, "resolve-live-entry"):
        raise ValueError(_RECEIPT_MISMATCH)
    if result.get("manual_save_required") is not True:
        raise ValueError(_RECEIPT_MISMATCH)
    # Python mapping equality aliases true, 1 and 1.0, including in the original slot.
    if (result.get("effective_draw") != successor.fingerprint
            or u_text(result.get("template_seats")) != u_text(repair.model_dump(mode="json"))):
        raise ValueError(_RECEIPT_MISMATCH)


def _confirmed_window(command, repair):
    if command.edition_id is not None:
        raise ValueError(_RECEIPT_MISMATCH)
    header = command.action, command.command_id, command.expected_saved_head
    if header != ("resolve-live-entry", repair.command_id, repair.revision_id):
        raise ValueError(_RECEIPT_MISMATCH)
    data = command.data
    if data.get("schema_version") != "native_template_seats.v1":
        raise ValueError(_RECEIPT_MISMATCH)
    if data.get("preview_fingerprint") != repair.preview_fingerprint:
        raise ValueError(_RECEIPT_MISMATCH)
    return FrozenWindow.model_validate_json(u_text(data.get("window")))


def _verify_confirmation(command, repair, event_id, original):
    # Replay owns the full selection and Q elimination order. Check the facts
    # available on this receipt without recompiling the entire season here.
    window = _confirmed_window(command, repair)
    if window.process.event_id != event_id or window.revision_id != repair.revision_id:
        raise ValueError(_RECEIPT_MISMATCH)
    _require_frozen_process(window, original)
    withdrawals = _chronological_withdrawals(window.withdrawals)
    if tuple(row.player_id for row in withdrawals) != tuple(seat.withdrawn for seat in repair.seats):
        raise ValueError(_RECEIPT_MISMATCH)
    _verify_responses(window.responses, repair, original)


def _possible_respondents(draw):
    # A sole entrant advances automatically. An opening BYE in a contested
    # section still allows a later played loss. Replay verifies the actual losses.
    possible = set()
    for bracket in draw.qualification_brackets:
        players = {slot.player_id for slot in bracket.slots if slot.player_id is not None}
        if len(players) > 1:
            possible.update(players)
    return possible


def _verify_responses(rows, repair, original):
    responses = {row.player_id: row.status for row in rows}
    if len(responses) != len(rows) or not _possible_respondents(original).issuperset(responses):
        raise ValueError(_RECEIPT_MISMATCH)
    # A withdrawn Main occupant from Q won their section. The same player
    # cannot also be a losing candidate in this frozen draw.
    for seat in repair.seats:
        if seat.withdrawn in responses or responses.get(seat.replacement) != "available":
            raise ValueError(_RECEIPT_MISMATCH)
