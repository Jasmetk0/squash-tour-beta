"""Strict Saved Revision decoder for player tour entry triggers."""

from __future__ import annotations

import hashlib
import json

from beta_engine.domain.players.tour_entry import PlayerTourEntryTrigger

PLAYER_TOUR_ENTRY_COMPONENT_KEY = "player_tour_entry_triggers"


def _component_fingerprint(triggers: tuple[PlayerTourEntryTrigger, ...]) -> str:
    body = [item.model_dump(mode="json") for item in triggers]
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _canonical(
    triggers: tuple[PlayerTourEntryTrigger, ...] | list[PlayerTourEntryTrigger],
) -> tuple[PlayerTourEntryTrigger, ...]:
    return tuple(
        sorted(
            triggers,
            key=lambda item: (
                item.trigger_week.ordinal,
                item.decision_slot_ordinal,
                item.player_id,
            ),
        )
    )


def load_saved_tour_entry_triggers(
    payload: dict,
    *,
    run_id: str,
    branch_id: str,
) -> tuple[PlayerTourEntryTrigger, ...] | None:
    component = payload.get("content", {}).get(PLAYER_TOUR_ENTRY_COMPONENT_KEY)
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {"fingerprint", "triggers"}:
        raise ValueError("Invalid Saved Revision player Tour-entry component")
    raw = component["triggers"]
    if not isinstance(raw, list):
        raise ValueError("Saved player Tour-entry triggers must be a list")
    triggers = tuple(
        PlayerTourEntryTrigger.model_validate_json(json.dumps(item)) for item in raw
    )
    if triggers != _canonical(triggers):
        raise ValueError("Saved player Tour-entry triggers are not canonically ordered")
    if len({item.player_id for item in triggers}) != len(triggers):
        raise ValueError("Saved player Tour-entry triggers contain duplicate players")
    if any(
        (item.run_id, item.branch_id) != (run_id, branch_id) for item in triggers
    ):
        raise ValueError("Saved player Tour-entry trigger scope mismatch")
    if _component_fingerprint(triggers) != component["fingerprint"]:
        raise ValueError("Saved player Tour-entry trigger fingerprint mismatch")
    return triggers
