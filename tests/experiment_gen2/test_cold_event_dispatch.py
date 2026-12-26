"""Preserve old checkpoint parser semantics even when the canonical hint misleads."""

import json

import pytest
from pydantic import BaseModel

from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported


class Slot(BaseModel):
    schema_version: str = "slot"
    accepted: list[str]


class Fallback(BaseModel):
    schema_version: str
    other: int


def select(body):
    if "schema_version" not in body:
        raise G2Unsupported("explicit version required")
    return Slot if body["schema_version"] == "slot" else Fallback


@pytest.mark.parametrize("text", [
    '{"accepted":["first"],"schema_version":"slot"}',
    '{"accepted":["hráč 🎾"],"schema_version":"slot"}',
    '{"accepted":[],"schema_version":"slot","schema_version":"other","other":7}',
    '{"schema_version":"slot","accepted":["second"]}',
    '{"accepted":[],"schema_version":"followup","other":1}',
    '{"schema_version":"followup","other":3}',
    '{"accepted":null,"schema_version":"slot"}',
    '{"accepted":["invalid no tag"]}',
    '{"accepted":[0],"schema_version":"slot"}',
    '{"accepted":[],"schema_version":"slot",',
])
@pytest.mark.parametrize("binary", [False, True])
def test_checkpoint_dispatch_has_exact_baseline_behavior(text, monkeypatch, binary):
    original_hint = history_lookup._hinted_event_model
    monkeypatch.setattr(history_lookup, "_hinted_event_model",
                        lambda body: Slot if original_hint(body) else None)
    supplied = text.encode() if binary else text
    try:
        historical = select(json.loads(text)).model_validate_json(text)
    except (ValueError, G2Unsupported) as before:
        with pytest.raises(type(before)) as current:
            history_lookup.decode_checkpoint_event(supplied, select)
        assert str(current.value) == str(before)
    else:
        assert history_lookup.decode_checkpoint_event(supplied, select) == historical
