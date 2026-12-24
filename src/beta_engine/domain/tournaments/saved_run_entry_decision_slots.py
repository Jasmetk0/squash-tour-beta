"""Strict Saved Revision decoder for run entry decision slots."""

from __future__ import annotations

import hashlib
import json

from beta_engine.domain.tournaments.run_entry_decision_slot import (
    RunEntryDecisionSlotAuthority,
)

RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY = "run_entry_decision_slots"


def _canonical(
    slots: tuple[RunEntryDecisionSlotAuthority, ...]
    | list[RunEntryDecisionSlotAuthority],
) -> tuple[RunEntryDecisionSlotAuthority, ...]:
    return tuple(
        sorted(
            slots,
            key=lambda item: (item.week.ordinal, item.decision_slot_ordinal),
        )
    )


def _component_fingerprint(
    slots: tuple[RunEntryDecisionSlotAuthority, ...],
) -> str:
    body = [item.model_dump(mode="json") for item in slots]
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_saved_run_entry_decision_slots(
    payload: dict,
    *,
    run_id: str,
    branch_id: str,
) -> tuple[RunEntryDecisionSlotAuthority, ...] | None:
    component = payload.get("content", {}).get(RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY)
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {"fingerprint", "slots"}:
        raise ValueError("Invalid Saved Revision Run entry-slot component")
    raw = component["slots"]
    if not isinstance(raw, list):
        raise ValueError("Saved Run entry-decision slots must be a list")
    slots = tuple(
        RunEntryDecisionSlotAuthority.model_validate_json(json.dumps(item))
        for item in raw
    )
    if slots != _canonical(slots):
        raise ValueError("Saved Run entry-decision slots are not ordered")
    keys = [(item.week.ordinal, item.decision_slot_ordinal) for item in slots]
    if len(set(keys)) != len(keys):
        raise ValueError("Saved Run entry-decision slots contain duplicate positions")
    if any((item.run_id, item.branch_id) != (run_id, branch_id) for item in slots):
        raise ValueError("Saved Run entry-decision slot scope mismatch")
    if _component_fingerprint(slots) != component["fingerprint"]:
        raise ValueError("Saved Run entry-decision slot fingerprint mismatch")
    return slots
