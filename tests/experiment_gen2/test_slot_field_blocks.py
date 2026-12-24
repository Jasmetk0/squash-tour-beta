"""Exact field-block assembly; independent of benchmark timing and native availability."""

import json

import pytest
from pydantic import BaseModel

from beta_engine.experiment_gen2 import slot_encoding

pytestmark = pytest.mark.pr_critical


class SlotFields(BaseModel):
    # Declaration order intentionally differs from canonical key order.
    z_tail: dict
    m_result: list
    a_head: str


class SingleField(BaseModel):
    only: dict


def reference(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


@pytest.mark.parametrize("name, calls", [("a_head", 2), ("m_result", 3), ("z_tail", 2), ("only", 1)])
def test_field_blocks_preserve_exact_bytes_and_nested_chunk_identity(monkeypatch, name, calls):
    value = SingleField(only={"a": [1, False, None], "z": "🎾"}) if name == "only" else SlotFields(
        z_tail={"ž": "míček\n", "a": {"str": 'an "escaped" brace }', "n": -0.0}},
        m_result=[{"rally": [1, True, None]}, "🏆"], a_head="first\nfield",
    )
    body = value.model_dump(mode="json")
    nested = reference(body[name])
    # Deliberately pass the nested value in two chunks, as a real slot does.
    split_at = len(nested) // 2
    chunks = (nested[:split_at], nested[split_at:])
    original = slot_encoding.canonical_bytes
    observed = []

    def spy(item):
        observed.append(item)
        return original(item)

    monkeypatch.setattr(slot_encoding, "canonical_bytes", spy)
    parts = slot_encoding._object_parts(value, name, chunks)
    assert b"".join(parts) == reference(body)
    assert all(any(part is chunk for part in parts) for chunk in chunks)
    assert all(part.readonly for part in parts if isinstance(part, memoryview))
    # One call for the field name and at most two nonempty contiguous objects.
    assert len(observed) == calls
