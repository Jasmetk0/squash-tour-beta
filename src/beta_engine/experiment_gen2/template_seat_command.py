"""Confirm a reviewed LL seat preview on one clean Saved template Draw."""
from typing import Literal

from pydantic import Field

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.frozen_main_seats import FrozenMainSeats, FrozenSeat
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.ordinary_replacement_window import FrozenWindow
from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
from beta_engine.experiment_gen2.template_seat_preview import preview_template_seats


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
    original = TournamentDrawAuthority.model_validate_json(u_text(draw_receipt.result["draw"]))
    successor = repair.apply(original, binding.draw_input)
    _verify_confirmation(receipt.request["command"], repair, binding.draw_input.event_id)
    if (receipt.result.get("effective_draw") != successor.fingerprint
            or receipt.result.get("template_seats") != repair.model_dump(mode="json")):
        raise ValueError("LL_RECEIPT_MISMATCH")


def _verify_confirmation(command, repair, event_id):
    if (command["action"] != "resolve-live-entry" or command["command_id"] != repair.command_id
            or command["expected_saved_head"] != repair.revision_id):
        raise ValueError("LL_RECEIPT_MISMATCH")
    data = command["data"]
    if (data["schema_version"] != "native_template_seats.v1"
            or data["preview_fingerprint"] != repair.preview_fingerprint
            or data["window"]["process"]["event_id"] != event_id
            or data["window"]["revision_id"] != repair.revision_id):
        raise ValueError("LL_RECEIPT_MISMATCH")
