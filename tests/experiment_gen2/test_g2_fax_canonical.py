"""Optional CPython extension, built by python -m beta_engine.experiment_gen2.fax_canonical."""

import json
import math
import random

import pytest
from pydantic_core import to_json

from beta_engine.experiment_gen2 import fax_canonical
from beta_engine.experiment_gen2.fax_open import read_event
from beta_engine.experiment_gen2.ledger import u_text
from tests.experiment_gen2 import test_g2_fax_slot_plans as plans

slot_json = plans.slot_json

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def compare():
    compiled = fax_canonical._load()
    if compiled is None:
        pytest.skip("Optional K-24 native comparator not built")
    return compiled


def test_unavailable_binary_falls_back(slot_json, monkeypatch, tmp_path):
    slot = read_event(slot_json)
    text = u_text(slot.model_dump(mode="json"))
    fax_canonical._load.cache_clear()
    try:
        private = tmp_path / "missing.so"
        monkeypatch.setattr(fax_canonical, "_binary", lambda: private)
        assert not fax_canonical.canonical_matches(slot, text)
        private.write_bytes(b"invalid")
        fax_canonical._load.cache_clear()
        assert not fax_canonical.canonical_matches(slot, text)
    finally:
        fax_canonical._load.cache_clear()


def test_comparator_preserves_slot_and_resists_ambiguous_values(compare, slot_json):
    slot = read_event(slot_json, reuse=True)
    text = u_text(slot.model_dump(mode="json"))
    assert fax_canonical.canonical_matches(slot, text)
    assert not fax_canonical.canonical_matches(slot, '{"accepted":[],' + text[1:])
    assert not fax_canonical.canonical_matches(slot, text + " ")
    value = json.loads(text)
    value["scheduled"][1]["seed"] += 1
    assert not fax_canonical.canonical_matches(slot, u_text(value))
    overrides = slot.authorities[0].canonical_binding.source_event.event_level_overrides
    for non_finite in (math.inf, -math.inf, math.nan):
        overrides["number"] = non_finite
        assert not fax_canonical.canonical_matches(
            slot, u_text(json.loads(slot.model_dump_json()))
        )


def test_native_sort_and_cpython_number_encoding(compare):
    rng = random.Random(127)
    decimals = [
        0.0,
        -0.0,
        0.00004936,
        2.95e-6,
        -8.923e-5,
        5e-324,
        1.7976931348623157e308,
    ]
    decimals.extend(
        math.ldexp(rng.random() - 0.5, rng.randrange(-1074, 1024)) for _ in range(512)
    )
    nested = {
        "ž": [True, False, None, {}, [], {"b": 1, "a": "x"}],
        "až": decimals,
        "a": 'A " quote, a \\ slash, a newline\n',
        "": ["", "\t\b\r\f", 0, -1, 2**64 - 1],
    }
    direct = to_json(nested).decode()
    expected = u_text(nested)
    assert compare(direct, expected)
    assert not compare(direct, expected[:-2] + "]")
    assert not compare(direct, direct)


@pytest.mark.parametrize(
    "direct",
    [
        '{"a":1,"a":1}',
        '{"a\\\\b":1}',
        '{"a":"\\u0010"}',
        '{"a":NaN}',
        '{"a":Infinity}',
        '{"a":1e309}',
        '{"a":-0}',
        "[" * 100 + "1" + "]" * 100,
    ],
)
def test_unsupported_direct_encoding_cannot_authorize_itself(compare, direct):
    assert not compare(direct, direct)
