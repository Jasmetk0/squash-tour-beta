"""Split retained origin projections and the one-walk proof of appended values.

Pure component tests. A split projection must decode to exactly the projection
it retains (with receipts from the actual text's proven spans or re-encoded),
a reader that asks only for receipt texts never sees a partial receipt list,
the walk-private receipt decodes stay within their character budget, and the
hinted canonical walk gives exactly the verdict of the plain definition.
"""

import json
import random

import pytest

from beta_engine.infrastructure.db import calendar_tour as tour
from beta_engine.infrastructure.db import canonical_text
from beta_engine.infrastructure.db.canonical_text import (
    CanonicalTextProofs,
    verify_canonical_text,
)

pytestmark = pytest.mark.pr_critical

KEY = tour.COMPONENT_KEY


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def payload(receipts, *, note="n"):
    return {
        "run": {"run_id": "run", "run_calendar": {"year": 1}},
        "branch": {"branch_id": "branch"},
        "content": {
            KEY: {"fingerprint": "f" * 64, "state": {"editions": [], "receipts": receipts, "note": note}},
            "calendar_player_sporting_checkpoint": {"fingerprint": "c" * 64, "state": {"big": "x" * 64}},
            "run_prospect_source": {"snapshot": [1, 2, 3]},
        },
    }


RECEIPTS = [{"request": {"command": {"action": "next-slot", "n": i}}, "result": {"v": [i, 1.5, None, "é"]}}
            for i in range(5)]


def retained(cache, key):
    return cache[key][1]


@pytest.mark.parametrize("with_text", [False, True])
def test_a_split_projection_decodes_to_exactly_the_retained_projection(monkeypatch, with_text):
    monkeypatch.setattr(canonical_text, "LAYOUT_THRESHOLD", 16)
    value = payload(RECEIPTS)
    text = canonical(value)
    if with_text:
        monkeypatch.setattr(canonical_text, "PROOFS", CanonicalTextProofs())
        assert canonical_text.PROOFS.prove(text, scope="run") is not None
    projection = tour._origin_projection(json.loads(text))
    cache = {}
    tour._retain_origin_projection(cache, "k", projection, text if with_text else None)
    encoded = retained(cache, "k")
    assert type(encoded) is tour._SplitOriginJSON
    rest, texts = encoded
    assert len(texts) == len(RECEIPTS)
    assert [json.loads(t) for t in texts] == RECEIPTS
    assert json.loads(rest)["content"][KEY]["state"]["receipts"] == 0
    assert tour._decoded_projection(encoded, None) == projection
    # Retained size counts every character that is kept.
    assert cache["k"][0] == len(rest.encode()) + sum(len(t.encode()) for t in texts)
    # Each decode is fresh: mutating one never changes the next.
    tour._decoded_projection(encoded, None)["content"][KEY]["state"]["receipts"].append("x")
    assert tour._decoded_projection(encoded, None) == projection


def test_proven_spans_are_used_only_for_a_matching_receipt_list(monkeypatch):
    monkeypatch.setattr(canonical_text, "LAYOUT_THRESHOLD", 16)
    monkeypatch.setattr(canonical_text, "PROOFS", CanonicalTextProofs())
    text = canonical(payload(RECEIPTS))
    assert canonical_text.PROOFS.prove(text, scope="run") is not None
    # A projection whose receipt list differs in length from the text's spans
    # re-encodes its own receipts.
    shorter = tour._origin_projection(payload(RECEIPTS[:3]))
    assert [json.loads(t) for t in tour._receipt_texts(shorter, text)] == RECEIPTS[:3]
    # Unproven text and no text: re-encoded receipts.
    assert [json.loads(t) for t in tour._receipt_texts(shorter, text + " ")] == RECEIPTS[:3]
    assert tour._receipt_texts({"content": {KEY: {"state": {"receipts": "no list"}}}}, None) is None
    assert tour._receipt_texts({"content": "odd"}, None) is None
    assert tour._receipt_texts([], None) is None


def test_a_projection_without_a_receipt_list_is_retained_whole():
    projection = {"run": {}, "branch": {}, "content": {KEY: {"state": {"editions": []}}}}
    cache = {}
    tour._retain_origin_projection(cache, "k", projection)
    assert type(retained(cache, "k")) is str
    assert tour._decoded_projection(retained(cache, "k"), []) == projection


def test_receipt_texts_out_leaves_no_partial_receipt_list():
    projection = tour._origin_projection(payload(RECEIPTS))
    cache = {}
    tour._retain_origin_projection(cache, "k", projection)
    out = []
    decoded = tour._decoded_projection(retained(cache, "k"), out)
    assert "receipts" not in decoded["content"][KEY]["state"]
    assert len(out) == 1 and [json.loads(t) for t in out[0]] == RECEIPTS
    rest = {**decoded}
    assert rest["run"] == projection["run"]


def test_receipt_texts_cannot_be_requested_with_a_decoded_tour():
    with pytest.raises(TypeError):
        tour._origin_inputs(object(), {}, _decode_tour=True, _receipts_out=[])


@pytest.mark.parametrize("count", [0, 1, 3, 5])
def test_receipt_prefix_comparison_equals_the_decoded_list_comparison(count):
    texts = tuple(json.dumps(r) for r in RECEIPTS[:count])
    for expected in (RECEIPTS, RECEIPTS[:count], RECEIPTS[:max(count - 1, 0)],
                     [*RECEIPTS[:max(count - 1, 0)], {"other": 1}, *RECEIPTS[count:]]):
        plain = [json.loads(t) for t in texts] == expected[:len(texts)] and len(texts) <= len(expected)
        assert tour.origin_receipts_are_prefix({}, texts, expected) is plain


def test_receipt_prefix_comparison_never_returns_shared_decodes():
    cache = {}
    texts = (json.dumps({"a": [1]}),)
    assert tour.origin_receipts_are_prefix(cache, texts, [{"a": [1]}])
    # A caller mutating its own expected values cannot change a remembered decode.
    expected = [{"a": [1]}]
    expected[0]["a"].append(2)
    assert not tour.origin_receipts_are_prefix(cache, texts, expected)
    assert tour.origin_receipts_are_prefix(cache, texts, [{"a": [1]}])


def test_walk_receipt_decodes_are_bounded_by_characters(monkeypatch):
    monkeypatch.setattr(tour, "_MAX_WALK_RECEIPT_VALUE_CHARACTERS", 64)
    values = tour._ReceiptValues()
    texts = [json.dumps({"n": i, "pad": "x" * 10}) for i in range(20)]
    for text in texts:
        assert values.decoded(text) == json.loads(text)
        assert values.characters <= 64
        assert values.characters == sum(len(t) for t in values.values)
    big = json.dumps({"pad": "y" * 100})
    assert values.decoded(big) == json.loads(big)
    assert big not in values.values  # larger than the whole budget: never retained
    assert values.characters <= 64


def _assert_spans(text, node, value):
    assert text[node.start:node.end] == canonical(value)
    if node.keys is not None:
        assert type(value) is dict and list(node.keys) == sorted(value)
        for key, child in node.keys.items():
            _assert_spans(text, child, value[key])
    if node.items is not None:
        assert type(value) is list and len(node.items) == len(value)
        for child, item in zip(node.items, value):
            _assert_spans(text, child, item)


def test_the_hinted_walk_of_appended_values_has_the_definition_verdict(monkeypatch):
    """Histories grow by appended (often similar) events; each text is proven
    against its predecessor's proof and must get exactly the verdict of
    ``canonical_json(json.loads(text)) == text``, also after damage."""
    monkeypatch.setattr(canonical_text, "LAYOUT_THRESHOLD", 40)
    rng = random.Random(2026)
    hinted = []
    original = canonical_text._object

    def observed(*args, **kwargs):
        hinted.append(kwargs.get("_hint") is not None)
        return original(*args, **kwargs)

    monkeypatch.setattr(canonical_text, "_object", observed)

    def leaf(depth):
        r = rng.random()
        if depth > 3 or r < 0.3:
            return rng.choice([1, -2, 1.5, "s", "é", 'a"b', True, None, 10 ** 20, 0.1])
        if r < 0.65:
            return {rng.choice("abcdefgh"): leaf(depth + 1) for _ in range(rng.randint(0, 5))}
        return [leaf(depth + 1) for _ in range(rng.randint(0, 6))]

    def damage(text):
        i = rng.randrange(len(text))
        return rng.choice([
            lambda: text[:i] + " " + text[i:], lambda: text.replace(":", ": ", 1),
            lambda: text.replace("1.5", "1.50", 1), lambda: text[:i] + text[i + 1:],
            lambda: text.replace('{"a":', '{"z":1,"a":', 1), lambda: text.replace("true", "1", 1),
        ])()

    checked = 0
    for _case in range(400):
        value = {"events": [leaf(0) for _ in range(rng.randint(1, 3))], "k": leaf(1)}
        reference = None
        for _step in range(4):
            value["events"].append(leaf(0) if rng.random() < 0.5 else json.loads(json.dumps(value["events"][-1])))
            text = canonical(value)
            if rng.random() < 0.25:
                text = damage(text)
            proof = verify_canonical_text(text, reference)
            try:
                truth = canonical(json.loads(text)) == text
            except ValueError:
                truth = False
            assert (proof is not None) is truth, text
            if proof is not None:
                # Every recorded span is exactly the canonical encoding of the
                # value at its path, with every key/element of that value.
                _assert_spans(text, proof.layout, json.loads(text))
                reference = proof
            checked += 1
    assert checked == 1600
    assert any(hinted)
