"""Replay one reviewed player attribute Set at the opening of a native fork week."""

from pydantic import Field

from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.rankings.official import FrozenInput

SET_PLAYER_ATTRIBUTE = "set-player-attribute"


class _SetPlayerAttributeData(FrozenInput):
    player_id: str = Field(min_length=1)
    attribute: str
    value: int = Field(ge=0, le=200)


def attribute_week_has_started(checkpoint):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    ordinal = checkpoint.week.ordinal
    # The source opening knockout is stored outside played_continuations.
    return ordinal == 0 or any(
        isinstance(slot, GlobalSlot) and slot.week.ordinal == ordinal
        for slot in checkpoint.history_global_slots
    ) or any(
        match.week.ordinal == ordinal for match in checkpoint.played_continuations
    )


def _validated_input(checkpoint, command):
    data = _SetPlayerAttributeData.model_validate(command.data)
    if command.edition_id is not None:
        raise ValueError("A player attribute Set has no Edition input")
    if data.attribute not in CANONICAL_PLAYER_ATTRIBUTES:
        raise ValueError("Choose one canonical player attribute")
    if attribute_week_has_started(checkpoint):
        raise ValueError("The week already has sporting play; use a different Branch point")
    return data


def _replace_attribute(players, data):
    index = next(
        (i for i, record in enumerate(players) if record.player_id == data.player_id),
        None,
    )
    if index is None:
        raise ValueError("Player does not belong to the current native fork population")
    previous = players[index]
    attributes = tuple(
        (name, data.value if name == data.attribute else value)
        for name, value in previous.attributes
    )
    updated = previous.model_copy(update={"attributes": attributes})
    return (*players[:index], updated, *players[index + 1 :]), previous, updated


def prepare_player_attribute(checkpoint, command):
    data = _validated_input(checkpoint, command)
    players, previous, updated = _replace_attribute(checkpoint.runtime.players, data)
    return players, {
        "command_id": command.command_id,
        "action": SET_PLAYER_ATTRIBUTE,
        "manual_save_required": True,
        "impact": {
            "schema_version": "native_player_attribute_set.v1",
            "origin": "Manual",
            "effective_week": checkpoint.week.model_dump(mode="json"),
            "player_id": data.player_id,
            "attribute": data.attribute,
            "value_before": previous.attribute_value(data.attribute),
            "value_after": data.value,
            "ovr_before": previous.ovr,
            "ovr_after": updated.ovr,
        },
    }


def player_attribute_save_audit(saved, current):
    changes = []
    for event in current.journal[len(saved.journal) :]:
        command = event.request["command"]
        if command["action"] == SET_PLAYER_ATTRIBUTE:
            changes.append(
                {
                    **event.result["impact"],
                    "command_id": command["command_id"],
                    "operator_label": command["operator_label"],
                    "audit_reason": command["audit_reason"],
                }
            )
    return {"manual_player_attribute_changes": changes} if changes else {}
