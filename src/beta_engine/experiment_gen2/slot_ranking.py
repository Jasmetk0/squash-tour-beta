"""EXPERIMENT — DO NOT MERGE. Parent only, for L5's internal slot round trips.

Keep the production models/serializers and all Edition, binding and slot
validators. Specialize only the embedded ranking in private JSON validators.
The single-entry memo lives for one preview OR one confirmed command. Nothing
from open, a caller's preview, a worker or a previous command is trusted.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from functools import lru_cache
from unittest.mock import patch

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


def _snapshot(data, info):
    memo = info.context
    raw = to_json(data)
    if raw != memo.get("bytes"):
        value = CalendarOfficialRankingSnapshot.model_validate_json(raw)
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
    schema = deepcopy(model.__pydantic_core_schema__)
    node = schema
    try:
        if model is GlobalSlot:
            node = _field(node, GlobalSlot, "authorities")["schema"]["items_schema"][0]
        binding = _field(node, CalendarEditionAuthority, "ranking_authority")
        field = _field(binding["schema"], TournamentRankingSnapshotAuthority, "ranking_snapshot")
        if field["schema"]["type"] != "union":
            return None
        field["schema"] = core_schema.with_info_plain_validator_function(_snapshot)
        return SchemaValidator(schema)
    except (KeyError, TypeError, IndexError, SchemaError):
        return None  # Unknown Pydantic layout. Leave validation to the original.


def _decoder(model, memo):
    original = model.model_validate_json

    def decode(cls, json_data, **kwargs):
        text = json_data
        if cls is model and not kwargs and type(text) is str:
            validator = _validator(model)
            if validator is not None:
                try:
                    value = validator.validate_json(text, context=memo)
                except ValueError:
                    pass  # The unmodified decoder owns errors and historical schemas.
                else:
                    # A hit must also reproduce the whole original JSON, with
                    # the original field order and escaping, byte for byte.
                    if value.model_dump_json() == text:
                        return value
        return original.__func__(cls, text, **kwargs)

    return patch.object(model, "model_validate_json", classmethod(decode))


@contextmanager
def scope():
    memo = {}
    with _decoder(GlobalSlot, memo), _decoder(CalendarEditionAuthority, memo):
        yield
