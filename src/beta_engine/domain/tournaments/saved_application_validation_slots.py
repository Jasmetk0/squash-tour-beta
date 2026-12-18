"""Strict Saved Revision decoder for application validation slots."""

from __future__ import annotations

import hashlib
import json

from beta_engine.domain.tournaments.application_validation_authority import (
    ResolvedApplicationValidationSlot,
)

APPLICATION_VALIDATION_SLOT_COMPONENT_KEY = "application_validation_slots"


def _canonical(
    slots: tuple[ResolvedApplicationValidationSlot, ...]
    | list[ResolvedApplicationValidationSlot],
) -> tuple[ResolvedApplicationValidationSlot, ...]:
    return tuple(
        sorted(
            slots,
            key=lambda item: (
                item.slot.week.ordinal,
                item.slot.decision_slot_ordinal,
            ),
        )
    )


def _component_fingerprint(
    slots: tuple[ResolvedApplicationValidationSlot, ...],
) -> str:
    body = [item.model_dump(mode="json") for item in slots]
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_saved_application_validation_slots(
    payload: dict,
    *,
    run_id: str,
    branch_id: str,
) -> tuple[ResolvedApplicationValidationSlot, ...] | None:
    component = payload.get("content", {}).get(APPLICATION_VALIDATION_SLOT_COMPONENT_KEY)
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {"fingerprint", "slots"}:
        raise ValueError("Invalid Saved Revision application validation component")
    raw = component["slots"]
    if not isinstance(raw, list):
        raise ValueError("Saved application validation slots must be a list")
    slots = tuple(
        ResolvedApplicationValidationSlot.model_validate_json(json.dumps(item))
        for item in raw
    )
    if slots != _canonical(slots):
        raise ValueError("Saved application validation slots are not ordered")
    keys = [
        (item.slot.week.ordinal, item.slot.decision_slot_ordinal) for item in slots
    ]
    if len(set(keys)) != len(keys):
        raise ValueError("Saved application validation slots contain duplicate positions")
    if any(
        (item.slot.run_id, item.slot.branch_id) != (run_id, branch_id)
        for item in slots
    ):
        raise ValueError("Saved application validation slot scope mismatch")
    if _component_fingerprint(slots) != component["fingerprint"]:
        raise ValueError("Saved application validation slot fingerprint mismatch")
    return slots
