"""One explicit withdrawal batch against a frozen, still unplayed Entry field."""

from typing import Literal

from pydantic import Field, field_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryField,
    TournamentEntryFieldResolver,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

STAGE = "pre-draw-withdrawal"


class Withdrawal(FrozenInput):
    player_id: str = Field(min_length=1, max_length=128)
    reason_category: Literal["injury", "illness", "personal", "travel", "ineligible", "other"]


class PreDrawWithdrawal(FrozenInput):
    schema_version: Literal["native_qmain_auto_entry.v1"]
    stage: Literal["pre-draw-withdrawal"]
    edition_id: str
    withdrawals: tuple[Withdrawal, ...] = Field(min_length=1, max_length=64)

    @field_validator("withdrawals")
    @classmethod
    def canonical(cls, rows):
        if len({row.player_id for row in rows}) != len(rows):
            raise ValueError("Duplicate pre-draw withdrawal")
        return tuple(sorted(rows, key=lambda row: row.player_id))


def intent(data):
    return PreDrawWithdrawal.model_validate_json(u_text(data))


def record(command, spec, initial, repaired):
    request = intent(command.data)
    return {
        "schema_version": "native_pre_draw_withdrawal.v1",
        "source": spec.fingerprint,
        "edition_id": spec.edition_id,
        "week": spec.draw_week.model_dump(mode="json"),
        "source_saved_head": command.expected_saved_head,
        "operator_label": command.operator_label,
        "audit_reason": command.audit_reason,
        "withdrawals": [row.model_dump(mode="json") for row in request.withdrawals],
        "base_field": initial.model_dump(mode="json"),
        "repaired_field": repaired.model_dump(mode="json"),
    }


def repair(request, *, ranking, applications, initial):
    return TournamentEntryFieldResolver.repair_pre_draw(
        authority=ranking, applications=applications, previous=initial,
        withdrawn_player_ids=tuple(row.player_id for row in request.withdrawals),
    )


def signed_repair(receipt, spec, *, expected_command_id, ranking, applications, initial):
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

    try:
        command = CalendarTourCommand.model_validate_json(u_text(receipt.request["command"]))
        request = intent(command.data)
        repaired = repair(request, ranking=ranking, applications=applications, initial=initial)
        evidence = record(command, spec, initial, repaired)
        if (
            command.action == "resolve-live-entry" and command.edition_id is None
            and request.edition_id == spec.edition_id
            and command.command_id == receipt.command_id == expected_command_id
            and receipt.request.get("explicit_confirmation") is True
            and receipt.result.get("withdrawal") == evidence
            and receipt.result.get("withdrawal_fingerprint") == canonical_hash(evidence)
        ):
            return repaired, receipt.result["withdrawal_fingerprint"]
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Invalid signed pre-draw withdrawal") from exc
    raise G2IntegrityError("Signed pre-draw withdrawal differs from its owned original field")


def _historical_field(receipt, draw_entry, spec, *, expected_command_id):
    """Authenticate explicit withdrawal authority independently of a successful Draw."""
    try:
        evidence = receipt.result["withdrawal"]
        field = TournamentEntryField.model_validate_json(u_text(evidence["repaired_field"]))
        base = TournamentEntryField.model_validate_json(u_text(evidence["base_field"]))
        command = receipt.request["command"]
        request = intent(command["data"])
        explicit = [row.model_dump(mode="json") for row in request.withdrawals]
        if (
            command["command_id"] == receipt.command_id == expected_command_id
            and command["action"] == "resolve-live-entry" and command["edition_id"] is None
            and command["expected_saved_head"] == evidence["source_saved_head"]
            and command["operator_label"] == evidence["operator_label"]
            and command["audit_reason"] == evidence["audit_reason"]
            and receipt.request.get("explicit_confirmation") is True
            and evidence["schema_version"] == "native_pre_draw_withdrawal.v1"
            and evidence["source"] == spec.fingerprint
            and request.edition_id == evidence["edition_id"] == spec.edition_id
            and evidence["week"] == spec.draw_week.model_dump(mode="json")
            and evidence["withdrawals"] == explicit
            and field.event_id == base.event_id == spec.edition_id
            and field.mode == "pre_draw_repair" and base.mode == "initial"
            and field.base_field_fingerprint == base.fingerprint
            and field.applications_fingerprint == base.applications_fingerprint
            and field.ranking_snapshot_fingerprint == base.ranking_snapshot_fingerprint == draw_entry["ranking"]
            and field.withdrawn_player_ids == tuple(row.player_id for row in request.withdrawals)
            and canonical_hash(evidence) == receipt.result["withdrawal_fingerprint"]
            == draw_entry["withdrawal_fingerprint"]
        ):
            return field
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Invalid historical pre-draw withdrawal") from exc
    raise G2IntegrityError("Historical Draw does not bind the exact signed pre-draw withdrawal")


def verify_binding(receipt, draw_receipt, spec, binding, selected, *, expected_command_id):
    field = _historical_field(receipt, draw_receipt.result["entry"], spec,
                              expected_command_id=expected_command_id)
    if (
        field.withdrawn_player_ids != binding.draw_input.withdrawn_player_ids
        or selected.intersection(field.withdrawn_player_ids)
        or field.fingerprint != binding.draw_input.entry_field_fingerprint
        or draw_receipt.result.get("approved_field") != field.model_dump(mode="json")
    ):
        raise G2IntegrityError("Historical Draw chose a field differing from signed pre-draw withdrawal")


def verify_underfilled(receipt, draw_entry, spec, *, expected_command_id):
    field = _historical_field(receipt, draw_entry, spec, expected_command_id=expected_command_id)
    shape = spec.shape
    if draw_entry.get("field") != field.model_dump(mode="json") or (
        len(field.direct_main_player_ids) == shape.main_entrants - shape.qualifier_spots
        and len(field.qualification_player_ids) == shape.qualification_entrants
    ):
        raise G2IntegrityError("Historical insufficient field differs from signed pre-draw withdrawal")
