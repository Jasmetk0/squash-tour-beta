"""Strict checkpoint decode: faster part encoding and value-keyed prefix-hash reuse stay exact.

Component tests on a genuinely produced v13 checkpoint (real HTTP/SQLite global
slots and MatchEngine via ``prepared_slots``). Oracles are computed outside the
optimisation: the ordinary full canonical hash and the original ``json.dumps``
strict-input path.
"""

import gc
import hashlib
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
    """Counts the canonical (sorted-key) encodings the incremental hash performs.

    One composed model encoding (``canonical_records.model_bytes`` and
    ``model_bytes_and_core``, which build the same bytes from several partial
    ``json.dumps`` calls) counts as ONE encoding, like the single full
    ``json.dumps`` it replaces; every other sorted-key ``json.dumps`` counts
    as one too.
    """

    def __init__(self, monkeypatch):
        from beta_engine.domain.tournaments import calendar_global_slots as slots

        self.calls = 0
        self.depth = 0
        original = json.dumps

        def counted(value, *args, **kwargs):
            if kwargs.get("sort_keys") and not self.depth:
                self.calls += 1
            return original(value, *args, **kwargs)

        def one_encoding(function):
            def encode(value):
                if not self.depth:
                    self.calls += 1
                self.depth += 1
                try:
                    return function(value)
                finally:
                    self.depth -= 1
            return encode

        monkeypatch.setattr(json, "dumps", counted)
        for name in ("model_bytes", "model_bytes_and_core"):
            monkeypatch.setattr(slots, name, one_encoding(getattr(slots, name)))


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


def _children(value):
    if isinstance(value, dict):
        return list(value.items())
    if isinstance(value, list):
        return list(enumerate(value))
    return None


def _leaves(value, path=()):
    """``(path, scalar)`` pairs of a JSON value, depth first."""
    stack = [(path, value)]
    while stack:
        path, item = stack.pop()
        children = _children(item)
        if children is None:
            yield path, item
        else:
            stack.extend(((*path, key), child) for key, child in reversed(children))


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


REPLACEMENTS = [True, 1.5, "1", None, float("nan"), float("inf"), 10**40, -1, "é😀", "\ud800", [], {}]


def _picked_leaves(body):
    """A few int, str and float leaves of the last event, by JSON path."""
    leaves = list(_leaves(body["events"][-1], ("events", len(body["events"]) - 1)))
    by_type = {kind: [leaf for leaf in leaves if type(leaf[1]) is kind] for kind in (int, str, float)}
    return by_type[int][:6] + by_type[str][:4] + by_type[float][:3]


def _both_outcomes(body):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    original = _outcome(lambda: parse_checkpoint_json(json.dumps(body)))
    fast = _outcome(lambda: parse_checkpoint_json(None, _decoded=body, _json_decoded=True))
    return original, fast


def test_invalid_values_are_rejected_identically_by_both_encodings(raw_checkpoint):
    body = json.loads(raw_checkpoint)
    picked = _picked_leaves(body)
    assert len(picked) >= 6
    outcomes = [_both_outcomes(_replaced(body, path, new)) for path, _ in picked for new in REPLACEMENTS]
    assert all(fast == original for original, fast in outcomes)
    # The cases genuinely exercise rejection.
    assert sum(original[0] == "error" for original, _ in outcomes) > len(outcomes) // 2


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


def test_a_collecting_cold_validation_seeds_the_next_operation_on_an_equal_history(raw_checkpoint, monkeypatch):
    """The comparison-hash chain of a cold validation records its prefix states too."""
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    body = json.loads(raw_checkpoint)
    events = len(body["events"])
    _memo().clear()
    cold = _encodings(monkeypatch, _decode(body))
    _memo().clear()
    collected = _decode(json.loads(raw_checkpoint))
    with slots.global_replay_projection_scope():
        projection = slots._replay_projections.get()
        projection["collect_checkpoint_value_hashes"] = True
        assert collected.fingerprint == _full(collected)
        ordered = json.loads(json.dumps(collected.model_dump(mode="json"), sort_keys=True, ensure_ascii=False))
        assert projection["checkpoint_value_hashes"][_full(collected)] == hashlib.sha256(
            to_json(ordered, inf_nan_mode="constants")).digest()
    assert _memo().size() == events
    # A new operation on a separately decoded equal history encodes no event.
    warm = _encodings(monkeypatch, _decode(json.loads(raw_checkpoint)))
    assert cold - warm == events
    # A truncated history resumes its own prefix and still hashes in full.
    shorter = _decode({**json.loads(raw_checkpoint), "events": body["events"][:-1]})
    assert _encodings(monkeypatch, shorter) == cold - events


def test_cold_lineage_seeds_keys_from_replay_and_keeps_both_full_hashes(raw_checkpoint, monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    saved = _decode(json.loads(raw_checkpoint))
    rebuilt = _decode(json.loads(raw_checkpoint))
    memo = _memo()
    calls = []
    original = memo._event_key

    def counted(previous, event):
        calls.append(event)
        return original(previous, event)

    monkeypatch.setattr(memo, "_event_key", counted)
    with slots.global_replay_projection_scope(_reuse_simulated_matches=True, _defer_cold_prefix_keys=True):
        assert saved.fingerprint == _full(saved)
        assert not calls and memo.size() == 0
        projection = slots._replay_projections.get()
        projection["collect_checkpoint_value_hashes"] = True
        for count in range(1, len(rebuilt.events) + 1):
            step = saved.model_copy(update={"events": rebuilt.events[:count]})
            assert step.fingerprint == _full(step)
        assert len(calls) == memo.size() == len(rebuilt.events)
        ordered = json.loads(json.dumps(step.model_dump(mode="json"), sort_keys=True))
        assert projection["checkpoint_value_hashes"][step.fingerprint] == hashlib.sha256(
            to_json(ordered, inf_nan_mode="constants")).digest()

    # A nonempty memo still checks the current values, including their order.
    calls.clear()
    changed = saved.model_copy(update={"events": tuple(reversed(rebuilt.events))})
    with slots.global_replay_projection_scope(_defer_cold_prefix_keys=True):
        assert changed.fingerprint == _full(changed) != _full(saved)
        assert len(calls) == len(rebuilt.events)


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


def _members(item):
    if isinstance(item, BaseModel):
        return [getattr(item, name) for name in type(item).model_fields]
    if isinstance(item, (tuple, list)):
        return list(item)
    return []


def _is_int_mapping(value):
    return isinstance(value, dict) and bool(value) and all(type(v) is int for v in value.values())


def _first_mutable(value):
    """The first in-place mutable ``dict[str, int]`` reachable inside a model."""
    stack = [value]
    while stack:
        item = stack.pop()
        if _is_int_mapping(item):
            return item
        stack.extend(reversed(_members(item)))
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


def _grown_in_one_scope(value):
    """Fingerprint every prefix of ``value``'s history, appending one event at a time
    (the same event objects), inside ONE private replay scope, as a replay does."""
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    results = []
    with slots.global_replay_projection_scope():
        for count in range(1, len(value.events) + 1):
            grown = value.model_copy(update={"events": value.events[:count]})
            results.append((grown, grown.fingerprint))
    return results


def test_a_history_grown_by_appended_events_seeds_the_next_operation(raw_checkpoint, monkeypatch):
    """A replay's incrementally extended chain records every appended prefix state."""
    body = json.loads(raw_checkpoint)
    events = len(body["events"])
    cold = _encodings(monkeypatch, _decode(body))
    _memo().clear()
    for grown, fingerprint in _grown_in_one_scope(_decode(json.loads(raw_checkpoint))):
        assert fingerprint == _full(grown)
    assert _memo().size() == events
    # A separately decoded equal history in a new operation encodes no event.
    warm = _encodings(monkeypatch, _decode(json.loads(raw_checkpoint)))
    assert cold - warm == events


def test_mutation_inside_a_grown_chain_never_lends_a_state_to_another_value(raw_checkpoint):
    body = json.loads(raw_checkpoint)
    pristine = _full(_decode(body))
    _memo().clear()
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    value = _decode(json.loads(raw_checkpoint))
    container = _first_mutable(value.events[-1])
    assert container is not None, "the produced history has no mutable nested container"
    longer = value.model_copy(update={"events": (*value.events, value.events[0])})
    with slots.global_replay_projection_scope():
        for count in range(1, len(value.events) + 1):
            prefix = value.model_copy(update={"events": value.events[:count]})
            assert prefix.fingerprint == _full(prefix)
        key = next(iter(container))
        container[key] += 1  # in place, after its event was encoded and keyed
        assert longer.fingerprint  # extends the identity-shared chain by one event
    # Whatever the chain recorded, a later operation on the MUTATED values and on
    # pristine decodes each gets its own full canonical hash.
    assert _fingerprint(value) == _full(value) != pristine
    assert _fingerprint(longer) == _full(longer)
    assert _fingerprint(_decode(body)) == pristine
    pristine_longer = _decode(body)
    pristine_longer = pristine_longer.model_copy(
        update={"events": (*pristine_longer.events, pristine_longer.events[0])})
    assert _fingerprint(pristine_longer) == _full(pristine_longer) != _full(longer)


def test_event_keys_never_identify_non_finite_floats_with_each_other_or_none():
    """A model serializer writes inf, -inf and nan as null; such texts get no key."""
    class Event(BaseModel):
        p: float = 1.0
        q: float | None = None
        values: list[float | None] = []
        named: dict[str, float | None] = {}

    memo = _memo()
    head = memo.head_key(b"{")
    # None in a model field keeps an injective key text; 1.0 and None differ.
    assert memo.event_key(head, Event()) != memo.event_key(head, Event(q=1.0))
    for ambiguous in (Event(p=float("inf")), Event(p=float("nan")), Event(p=float("-inf")),
                      Event(q=float("inf")), Event(values=[float("nan")]), Event(values=[None]),
                      Event(named={"a": float("inf")}), Event(named={"a": None})):
        with pytest.raises(ValueError):
            memo.event_key(head, ambiguous)
    assert memo.chain_keys(head, [Event(), Event(p=float("nan"))]) is None


def _first_float_holder(value):
    """(model, field name) of the first float field reachable inside ``value``."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, BaseModel):
            fields = (name for name in type(item).model_fields if type(getattr(item, name)) is float)
            name = next(fields, None)
            if name is not None:
                return item, name
        stack.extend(reversed(_members(item)))
    return None, None


def test_histories_differing_only_in_non_finite_floats_never_share_a_state(raw_checkpoint):
    body = json.loads(raw_checkpoint)
    hashes = set()
    for special in (float("inf"), float("nan"), float("-inf")):
        value = _decode(json.loads(raw_checkpoint))
        holder, name = _first_float_holder(value.events[-1])
        assert holder is not None, "the produced history has no float field"
        object.__setattr__(holder, name, special)  # in place, bypassing the frozen model
        assert _fingerprint(value) == _full(value)
        hashes.add(_full(value))
    assert len(hashes) == 3
    assert _fingerprint(_decode(body)) == _full(_decode(body)) not in hashes


@pytest.mark.pr_critical
def test_inspect_reuses_only_the_actual_sqlite_prefix_in_its_read_transaction(raw_checkpoint):
    from sqlalchemy import create_engine, update
    from sqlalchemy.orm import Session

    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        InspectSavedPrefix, _matches_saved_prefix, load_checkpoint, parse_checkpoint_json,
    )
    from beta_engine.infrastructure.db.models import CalendarPlayerSportingCheckpointModel as Row

    body = json.loads(raw_checkpoint)
    saved_body = {**body, "events": body["events"][:-1]}
    saved = parse_checkpoint_json(json.dumps(saved_body))
    full = parse_checkpoint_json(raw_checkpoint)
    owner = {"run_id": saved.run_id, "branch_id": saved.branch_id}
    engine = create_engine("sqlite://")
    Row.__table__.create(engine)

    with Session(engine) as session:
        row = Row(**owner, fingerprint=_full(full), payload_json=raw_checkpoint)
        session.add(row)
        session.flush()
        txn = session.get_transaction()

        def read(transaction=txn):
            return load_checkpoint(session, **owner, _verified_source=saved,
                                   _inspect_prefix=InspectSavedPrefix(transaction, saved, saved_body))

        loaded = read()
        assert loaded == full and _full(loaded) == row.fingerprint
        assert loaded.competition_root is saved.competition_root
        assert all(left is right for left, right in zip(loaded.events, saved.events))
        assert read(object()).competition_root is not saved.competition_root

        def replace_columns(**values):
            # Leave the already loaded ORM instance stale on purpose.
            session.execute(update(Row).values(**values).execution_options(synchronize_session=False))

        replace_columns(fingerprint="0" * 64)
        with pytest.raises(ValueError, match="identity/hash mismatch"):
            read()
        replace_columns(fingerprint=_full(full))

        # Change an interior object in the FIRST common event, keeping its
        # version, every other event, the complete suffix and row hash intact.
        interior = json.loads(raw_checkpoint)
        nested_path = next(path for path, _ in _leaves(interior["events"][0])
                           if len(path) >= 3 and isinstance(path[-1], str))
        target = interior["events"][0]
        for key in nested_path[:-1]:
            target = target[key]
        target["unexpected_common_field"] = True
        assert not _matches_saved_prefix(interior, saved, saved_body)
        replace_columns(payload_json=json.dumps(interior))
        with pytest.raises((TypeError, ValueError)):
            read()

        # A malformed new event must go through its strict validator too.
        bad_suffix = json.loads(raw_checkpoint)
        bad_suffix["events"][-1]["unexpected_suffix_field"] = True
        assert _matches_saved_prefix(bad_suffix, saved, saved_body)
        replace_columns(payload_json=json.dumps(bad_suffix))
        with pytest.raises((TypeError, ValueError)):
            read()

    # Python equality alone would accept this change in the common history.
    path, number = next((p, n) for p, n in _leaves(body["events"][0])
                        if type(n) is int and n in (0, 1))
    changed = _replaced(body, ("events", 0, *path), bool(number))
    assert changed == body and not _matches_saved_prefix(changed, saved, saved_body)
    wrong_root = {**body, "competition_root": {**body["competition_root"], "run_id": "other"}}
    assert not _matches_saved_prefix(wrong_root, saved, saved_body)
    assert not _matches_saved_prefix({**body, "extra": 1}, saved, saved_body)
    assert not _matches_saved_prefix({**body, "branch_id": "other"}, saved, saved_body)
    assert not _matches_saved_prefix(body, saved, {**saved_body, "competition_root": {}})
    # At least two common events are needed to distinguish a permutation.
    with_two = {**body, "events": [*body["events"], body["events"][-1]]}
    with_two["events"][0], with_two["events"][1] = with_two["events"][1], with_two["events"][0]
    assert not _matches_saved_prefix(with_two, full, body)
