"""Strict Saved Revision decoder for definitive wild card assignments."""

from __future__ import annotations

import hashlib
import json

from beta_engine.domain.tournaments.definitive_wild_card_assignment import (
    DefinitiveWildCardAssignmentAuthority,
)

DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY = (
    "definitive_wild_card_assignments"
)


def _component_fingerprint(
    assignments: tuple[DefinitiveWildCardAssignmentAuthority, ...],
) -> str:
    body = [item.model_dump(mode="json") for item in assignments]
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _canonical(
    assignments: tuple[DefinitiveWildCardAssignmentAuthority, ...]
    | list[DefinitiveWildCardAssignmentAuthority],
) -> tuple[DefinitiveWildCardAssignmentAuthority, ...]:
    return tuple(
        sorted(
            assignments,
            key=lambda item: (
                item.assignment_week.ordinal,
                item.decision_slot_ordinal,
                item.source_evidence_id,
            ),
        )
    )


def load_saved_definitive_wild_card_assignments(
    payload: dict,
    *,
    run_id: str,
    branch_id: str,
) -> tuple[DefinitiveWildCardAssignmentAuthority, ...] | None:
    component = payload.get("content", {}).get(
        DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY
    )
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {
        "fingerprint",
        "assignments",
    }:
        raise ValueError("Invalid Saved Revision definitive WC component")
    raw = component["assignments"]
    if not isinstance(raw, list):
        raise ValueError("Saved definitive WC assignments must be a list")
    assignments = tuple(
        DefinitiveWildCardAssignmentAuthority.model_validate_json(json.dumps(item))
        for item in raw
    )
    if assignments != _canonical(assignments):
        raise ValueError("Saved definitive WC assignments are not ordered")
    if len({item.source_evidence_id for item in assignments}) != len(assignments):
        raise ValueError("Saved definitive WC assignments contain duplicate IDs")
    if any(
        (item.run_id, item.branch_id) != (run_id, branch_id) for item in assignments
    ):
        raise ValueError("Saved definitive WC assignment scope mismatch")
    if _component_fingerprint(assignments) != component["fingerprint"]:
        raise ValueError("Saved definitive WC assignment fingerprint mismatch")
    return assignments
