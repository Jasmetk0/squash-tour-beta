"""Share fully validated calendar ranking rows inside one L5 slot command.

A decoder receives only internal model JSON. The schema specialization is
private to this module. Any unsupported shape, noncanonical round trip or
validation error is handled by the model's ordinary strict implementation.
"""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache

from pydantic import TypeAdapter
from pydantic_core import SchemaError, SchemaValidator, core_schema, to_json

from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
)
from beta_engine.domain.replay_scope import identity_value
from beta_engine.domain.tournaments.calendar_global_slots import (
    CalendarEditionAuthority,
    GlobalSlot,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)


_RANKING = TypeAdapter(TournamentRankingSnapshotAuthority.model_fields["ranking_snapshot"].annotation)


def _snapshot(data, info):
    memo = info.context
    raw = to_json(data)
    if raw != memo.get("bytes"):
        value = _RANKING.validate_json(raw, strict=True)
        if type(value) is not CalendarOfficialRankingSnapshot:
            return value
        memo.update(bytes=raw, value=value)
    known = memo["value"]
    # Rows (including counted results and zeros) are frozen tuples of frozen
    # models. Keep independent copies of the only mutable field, run_calendar.
    result = known.model_copy(update={"run_calendar": dict(known.run_calendar)})
    identity_value(result, "fingerprint", lambda: known.fingerprint)
    return result


def _field(node, model, name):
    while node["type"] in {"definitions", "function-after", "default", "nullable"}:
        node = node["schema"]
    if node["type"] != "model" or node["cls"] is not model:
        raise KeyError("Unexpected ranking schema")
    return node["schema"]["fields"][name]


@lru_cache(maxsize=2)
def _validator(model):
    # Only the compiled schema survives a command. No cache of sporting data.
    try:
        schema = deepcopy(model.__pydantic_core_schema__)
        node = schema
        if model is GlobalSlot:
            node = _field(node, GlobalSlot, "authorities")["schema"]["items_schema"][0]
        binding = _field(node, CalendarEditionAuthority, "ranking_authority")
        field = _field(binding["schema"], TournamentRankingSnapshotAuthority, "ranking_snapshot")
        if field["schema"]["type"] != "union":
            return None
        field["schema"] = core_schema.with_info_plain_validator_function(_snapshot)
        return SchemaValidator(schema)
    except (AttributeError, KeyError, TypeError, IndexError, SchemaError):
        return None  # Unknown Pydantic layout. Leave validation to the original.


class SlotDecoder:
    """One local object for either Preview or Execute. Never persisted on the runtime."""

    def __init__(self):
        self._memo = {}

    def __call__(self, model, text):
        if model in (GlobalSlot, CalendarEditionAuthority) and type(text) is str:
            validator = _validator(model)
            if validator is not None:
                try:
                    value = validator.validate_json(text, context=self._memo)
                    if value.model_dump_json() == text:
                        return value
                except (TypeError, ValueError):
                    pass
                self._memo.clear()
        return model.model_validate_json(text)
