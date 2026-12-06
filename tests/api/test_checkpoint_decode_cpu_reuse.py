"""Strict checkpoint decode: faster part encoding and value-keyed prefix-hash reuse stay exact.

Component tests on a genuinely produced v13 checkpoint (real HTTP/SQLite global
slots and MatchEngine via ``prepared_slots``). Oracles are computed outside the
optimisation: the ordinary full canonical hash and the original ``json.dumps``
strict-input path.
"""

import gc
import json
import math

import pytest
from pydantic import BaseModel, ConfigDict
from pydantic_core import to_json

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke


def _memo():
    from beta_engine.domain.tournaments import checkpoint_prefix_memo

    return checkpoint_prefix_memo


@pytest.fixture
def raw_checkpoint(tmp_path, prepared_slots):
    from beta_engine.infrastructure.db.models import CalendarPlayerSportingCheckpointModel

    path = tmp_path / "decode-cpu-reuse.db"
    copy_database(prepared_slots, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        execute(server, command(inspect(server), "next-match", name="decode-cpu-first-result"))
        with server.app.state.runtime.repository._session_factory() as session:
            raw = session.get(CalendarPlayerSportingCheckpointModel, ("run", "branch")).payload_json
    assert len(json.loads(raw)["events"]) >= 2
    _memo().clear()  # the server above legitimately remembered states
    return raw


@pytest.fixture(autouse=True)
def _clean_memo():
    _memo().clear()
    yield
    _memo().clear()


def _full(value):
    from beta_engine.domain.run_packages import canonical_hash

    return canonical_hash(value.model_dump(mode="json"))


def _decode(body):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    return parse_checkpoint_json(None, _decoded=body, _json_decoded=True)


def _fingerprint(value):
    """``value.fingerprint`` inside a fresh private replay scope (one operation)."""
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    with slots.global_replay_projection_scope():
        return value.fingerprint


class _CountEventEncodings:
    """Counts the canonical (sorted-key) encodings the incremental hash performs."""

    def __init__(self, monkeypatch):
        self.calls = 0
        original = json.dumps

        def counted(value, *args, **kwargs):
            if kwargs.get("sort_keys"):
                self.calls += 1
            return original(value, *args, **kwargs)

        monkeypatch.setattr(json, "dumps", counted)


def _encodings(monkeypatch, value):
    counter = _CountEventEncodings(monkeypatch)
    fingerprint = _fingerprint(value)
    monkeypatch.undo()
    assert fingerprint == _full(value)
    return counter.calls


# ---------------------------------------------------------------- part encoding


def _typed(value):
    if isinstance(value, dict):
        return {k: _typed(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_typed(v) for v in value]
    if isinstance(value, float) and math.isnan(value):
        return ("float", "nan")
    return (type(value).__name__, repr(value))


EDGE_VALUES = [
    {"a": [1, 2.5, -0.0, 0.0, 1e-05, 1e16, 1e22, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308]},
    {"ints": [0, -1, 2**53 + 1, -(2**63), 2**64, 10**40, True, False, None]},
    {"nan": float("nan"), "inf": float("inf"), "ninf": float("-inf")},
    {"text": ["é😀", "\n\t\r\b\f", "\"\\/", "\x00\x1f\x7f", "  ", "﻿", "", "𝔘𝔫𝔦"]},
    {"deep": [[[[{"x": 1.0}]]]], "empty": {}, "list": [], "keys": {"": 1, "é": 2, "\x00": 3}},
]


@pytest.mark.parametrize("value", EDGE_VALUES)
def test_to_json_text_parses_to_the_same_typed_value_as_json_dumps(value):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import _json_part_text

    # Every value here is a json.loads output (the only declared input).
    assert repr(_typed(json.loads(json.dumps(value)))) == repr(_typed(value))
    assert repr(_typed(json.loads(_json_part_text(value)))) == repr(_typed(json.loads(json.dumps(value))))


def test_a_value_the_fast_encoder_cannot_write_takes_the_original_path():
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import _json_part_text

    surrogate = {"name": "\ud800"}
    assert _json_part_text(surrogate) == json.dumps(surrogate)


def test_the_encoders_disagree_only_on_values_a_json_decoder_never_produces():
    # Documented boundary: these bodies are never declared _json_decoded.
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import _json_part_text

    assert json.loads(_json_part_text({None: 1})) != json.loads(json.dumps({None: 1}))
    with pytest.raises(TypeError):
        json.dumps({"s": {1}})
    assert _json_part_text({"s": {1}}) == b'{"s":[1]}'


def test_decoded_json_parse_equals_the_original_json_dumps_parse(raw_checkpoint, monkeypatch):
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as storage

    fast = storage.parse_checkpoint_json(raw_checkpoint)
    body = json.loads(raw_checkpoint)
    assert storage.parse_checkpoint_json(None, _decoded=body, _json_decoded=True) == fast
    monkeypatch.setattr(storage, "_json_part_text", json.dumps)
    original = storage.parse_checkpoint_json(raw_checkpoint)
    assert fast == original
    assert _full(fast) == _full(original) == _full(storage.parse_checkpoint_json(None, _decoded=body))


def test_a_body_not_declared_json_decoded_never_uses_the_fast_encoder(raw_checkpoint, monkeypatch):
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as storage

    def forbidden(part):
        raise AssertionError("fast encoder used for an undeclared body")

    monkeypatch.setattr(storage, "_json_part_text", forbidden)
    assert storage.parse_checkpoint_json(None, _decoded=json.loads(raw_checkpoint)).events


def _leaves(value, path=()):
    if isinstance(value, dict):
        for key in value:
            yield from _leaves(value[key], (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _leaves(item, (*path, index))
    else:
        yield path, value


def _replaced(body, path, new):
    body = json.loads(json.dumps(body))
    target = body
    for step in path[:-1]:
        target = target[step]
    target[path[-1]] = new
    return body


def _outcome(parse):
    try:
        return ("ok", _full(parse()))
    except (TypeError, ValueError) as exc:
        return ("error", type(exc).__name__, str(exc))


def test_invalid_values_are_rejected_identically_by_both_encodings(raw_checkpoint):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    body = json.loads(raw_checkpoint)
    leaves = list(_leaves(body["events"][-1], ("events", len(body["events"]) - 1)))
    picked = ([leaf for leaf in leaves if type(leaf[1]) is int][:6]
              + [leaf for leaf in leaves if type(leaf[1]) is str][:4]
              + [leaf for leaf in leaves if type(leaf[1]) is float][:3])
    assert len(picked) >= 6
    replacements = [True, 1.5, "1", None, float("nan"), float("inf"), 10**40, -1, "é😀", "\ud800", [], {}]
    compared = rejected = 0
    for path, _ in picked:
        for new in replacements:
            mutated = _replaced(body, path, new)
            original = _outcome(lambda: parse_checkpoint_json(json.dumps(mutated)))
            fast = _outcome(lambda: parse_checkpoint_json(None, _decoded=mutated, _json_decoded=True))
            assert fast == original, (path, new)
            compared += 1
            rejected += original[0] == "error"
    assert rejected > compared // 2  # the cases genuinely exercise rejection


# ------------------------------------------------- value-keyed prefix hash reuse


def test_the_serializer_writes_exactly_the_canonical_json_mode_value(raw_checkpoint):
    # The equivalence the memo key relies on (see checkpoint_prefix_memo).
    value = _decode(json.loads(raw_checkpoint))
    for part in (value.competition_root, *value.events):
        direct = to_json(part, by_alias=False, inf_nan_mode="constants")
        assert direct == to_json(part.model_dump(mode="json"), inf_nan_mode="constants")


class _Loose(BaseModel):
    model_config = ConfigDict(frozen=True)
    data: dict[str, object]


@pytest.mark.parametrize("left,right", [
    ({"v": {1, 2}}, {"v": [1, 2]}),
    ({"v": (1, 2)}, {"v": [1, 2]}),
    ({"v": {None: 1}}, {"v": {"None": 1}}),
    ({"v": -0.0}, {"v": 0.0}),
    ({"v": 1}, {"v": 1.0}),
    ({"v": 1}, {"v": True}),
    ({"v": float("nan")}, {"v": None}),
])
def test_equal_serializer_text_implies_equal_canonical_json_for_loose_values(left, right):
    from beta_engine.domain.run_packages import canonical_hash

    a, b = _Loose(data=left), _Loose(data=right)
    for model in (a, b):
        assert to_json(model, by_alias=False, inf_nan_mode="constants") == to_json(
            model.model_dump(mode="json"), inf_nan_mode="constants")
    same_key = to_json(a, by_alias=False, inf_nan_mode="constants") == to_json(b, by_alias=False, inf_nan_mode="constants")
    if same_key:
        assert canonical_hash(a.model_dump(mode="json")) == canonical_hash(b.model_dump(mode="json"))


def test_a_later_operation_on_an_equal_history_skips_every_event_encoding(raw_checkpoint, monkeypatch):
    body = json.loads(raw_checkpoint)
    first = _encodings(monkeypatch, _decode(body))
    # A different decode (new objects, new scope) of the equal value.
    second = _encodings(monkeypatch, _decode(json.loads(raw_checkpoint)))
    assert first - second == len(body["events"])


def test_an_appended_event_encodes_only_the_new_event(raw_checkpoint, monkeypatch):
    body = json.loads(raw_checkpoint)
    events = len(body["events"])
    cold = _encodings(monkeypatch, _decode(body))
    _memo().clear()
    assert _fingerprint(_decode({**body, "events": body["events"][:-1]}))
    warm = _encodings(monkeypatch, _decode(body))
    assert cold - warm == events - 1


def test_truncated_reordered_and_replaced_histories_hash_to_their_own_full_hash(raw_checkpoint):
    original = _decode(json.loads(raw_checkpoint))
    assert _fingerprint(original) == _full(original)
    variants = [
        original.model_copy(update={"events": original.events[:-1]}),
        original.model_copy(update={"events": original.events[:1]}),
        original.model_copy(update={"events": tuple(reversed(original.events))}),
        original.model_copy(update={"events": (original.events[-1], *original.events[1:-1], original.events[0])}),
    ]
    for variant in variants:
        assert _fingerprint(variant) == _full(variant)
    assert _full(variants[2]) != _full(original)  # reordering changes the hash


def _first_mutable(value):
    """The first in-place mutable container (dict/list) reachable inside a model."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, BaseModel):
            for name in reversed(type(item).model_fields):
                field = getattr(item, name)
                if isinstance(field, dict) and field and all(type(v) is int for v in field.values()):
                    return field
                stack.append(field)
        elif isinstance(item, (tuple, list)):
            stack.extend(reversed(item))
    return None


@pytest.mark.parametrize("remembered_first", [True, False])
def test_in_place_mutation_never_poisons_or_borrows_a_remembered_state(raw_checkpoint, remembered_first):
    body = json.loads(raw_checkpoint)
    pristine = _full(_decode(body))
    if remembered_first:
        assert _fingerprint(_decode(body)) == pristine
    mutated = _decode(body)
    container = _first_mutable(mutated.events[-1])
    assert container is not None, "the produced history has no mutable nested container"
    key = next(iter(container))
    container[key] += 1  # in place, bypassing every frozen model
    assert _full(mutated) != pristine
    assert _fingerprint(mutated) == _full(mutated)
    # A fresh, unmodified decode still gets its own pristine hash.
    assert _fingerprint(_decode(body)) == pristine


@pytest.mark.parametrize("run_id,branch_id", [
    ("a|b", "c"), ("a", "b|c"), ("", "x"), ("é😀", "\"\\"), ("run\x00", "branch\n"), ("x" * 300, "y"),
])
def test_unusual_and_ambiguous_identifiers_never_share_a_chain(raw_checkpoint, run_id, branch_id):
    original = _decode(json.loads(raw_checkpoint))
    root = original.competition_root.model_copy(update={"run_id": run_id, "branch_id": branch_id})
    moved = original.model_copy(update={"run_id": run_id, "branch_id": branch_id, "competition_root": root})
    assert _fingerprint(original) == _full(original)
    assert _fingerprint(moved) == _full(moved) != _full(original)


def test_pipe_separated_identifiers_do_not_collide(raw_checkpoint):
    original = _decode(json.loads(raw_checkpoint))
    fingerprints = []
    for run_id, branch_id in (("a|b", "c"), ("a", "b|c")):
        root = original.competition_root.model_copy(update={"run_id": run_id, "branch_id": branch_id})
        moved = original.model_copy(update={"run_id": run_id, "branch_id": branch_id, "competition_root": root})
        assert _fingerprint(moved) == _full(moved)
        fingerprints.append(_full(moved))
    assert fingerprints[0] != fingerprints[1]


def test_remembered_states_are_bounded_and_hold_no_model_objects(raw_checkpoint, monkeypatch):
    memo = _memo()
    monkeypatch.setattr(memo, "MAX_STATES", 2)
    value = _decode(json.loads(raw_checkpoint))
    assert _fingerprint(value) == _full(value)
    assert 0 < memo.size() <= 2
    with memo._lock:
        assert all(type(key) is bytes and len(key) == 32 for key in memo._states)
        assert all(type(state).__name__.startswith("sha256") or hasattr(state, "hexdigest")
                   for state in memo._states.values())
    referrers = [r for r in gc.get_referrers(value.events[-1]) if r is memo._states]
    assert not referrers


def test_outside_a_replay_scope_nothing_is_remembered(raw_checkpoint):
    decoded = _decode(json.loads(raw_checkpoint))
    assert decoded.fingerprint == _full(decoded)
    assert _memo().size() == 0


def test_an_unserializable_event_hashes_in_full_without_memo(raw_checkpoint, monkeypatch):
    memo = _memo()

    def refuse(previous, event):
        raise ValueError("cannot write")

    monkeypatch.setattr(memo, "_event_key", refuse)
    value = _decode(json.loads(raw_checkpoint))
    assert _fingerprint(value) == _full(value)
    assert memo.size() == 0
