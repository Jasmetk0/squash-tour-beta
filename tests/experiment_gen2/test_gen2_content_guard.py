"""Binary guards of finished matches: equal bytes only for completely equal content."""

import copy
import dataclasses
import random
import struct

import pytest

from beta_engine.domain.canonical_records import scoped_writer
from beta_engine.experiment_gen2 import content_guard
from beta_engine.experiment_gen2.graph_codec import _classes, class_table, graph_codec
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_gen2_graph_codec import (
    Changing,
    Hidden,
    Loose,
    Root,
    Side,
    Value,
    _incomplete,
    _matches,
)

try:
    from beta_engine.experiment_gen2 import _g2_canonical as native
except ImportError:
    native = None
pytestmark = pytest.mark.skipif(native is None, reason="needs the compiled extension")


@pytest.fixture(scope="module")
def content():
    table, _ = class_table(native, Root)
    return lambda value: native.content_bytes(table, value)


def test_every_difference_changes_the_bytes(content):
    nan = [struct.unpack("<d", struct.pack("<Q", 0x7FF8000000000000 + payload))[0] for payload in (0, 1)]
    values = [
        None, True, False, 1, 0, 1.0, 0.0, -0.0, *nan, float("inf"), float("-inf"), -1, 2**63 - 1, -2**63,
        "", "a", "b", "ab", "n", "\0", "č", (), (None,), ((),), [], [None], {}, {"a": 1}, {"a": 1, "b": 2},
        {"b": 2, "a": 1}, {"a": 2}, ("a", "b"), ("ab",), ("ab", ""), ("", "ab"), ["a", "b"], ("a", ("b",)),
        (("a",), "b"), (1, 2), (2, 1), (1, (2,)), Side.A, Side.B, Value(), Value(number=1.0), Value(text="a"),
        Value(whole=0), Value.model_construct(number=0), Value.model_construct(text=None), Changing(), Root(),
        (Value(), Value()), (Value(), Value(number=-0.0)),
        # Both sides of the short forms, and changes in every place around the values read ahead.
        255, 256, 257, -256, *("x" * size for size in (255, 256, 257)),
        *(kind((None,) * size) for kind in (tuple, list) for size in (255, 256, 257)),
        *(kind(int(at == place) for at in range(20)) for kind in (tuple, list) for place in range(21)),
        *({str(at): int(at == place) for at in range(20)} for place in range(21)),
    ]
    seen = [content(Root.model_construct(anything=value)) for value in values]
    assert all(seen) and len(set(seen)) == len(values)


def test_sharing_of_objects_does_not_matter(content):
    value, row = Value(number=0.1, text="x" * 40), [1.5]
    shared = Root(values=(value,) * 3, anything=(row, row, (value, row)))
    apart = copy.deepcopy(Root(values=tuple(Value(number=0.1, text="".join(["x"] * 40)) for _ in range(3)),
                               anything=([1.5], [1.5], (value.model_copy(), [1.5]))))
    assert content(shared) == content(apart) == content(shared)


@pytest.mark.parametrize("value", (
    Loose(number=1.0), Hidden(), object(), {1, 2}, 2**63, b"bytes", "\ud800", Value, _incomplete()))
def test_anything_else_gets_no_guard(content, value):
    assert content(Root.model_construct(anything=(1, value))) is None


def test_cycles_and_deep_graphs_get_no_guard(content):
    rows = []
    rows.append(rows)
    assert content(Root.model_construct(anything=rows)) is None
    model = Root.model_construct(anything=None)
    object.__setattr__(model, "anything", (model,))
    assert content(model) is None
    deep = ()
    for _ in range(5000):
        deep = (deep,)
    assert content(Root.model_construct(anything=deep)) is None


def _places(value, found, path=()):
    """Every place of a real match with a scalar value, by its path."""
    from pydantic import BaseModel

    if isinstance(value, BaseModel):
        value = value.__dict__
    if isinstance(value, dict):
        for key, item in value.items():
            _places(item, found, (*path, key))
    elif isinstance(value, (tuple, list)):
        for index, item in enumerate(value):
            _places(item, found, (*path, index))
    elif type(value) in (int, float, str):
        found.append((path, value))
    return found


def _changed(value, path, new):
    """The same content with one other value; the original stays as it is."""
    from pydantic import BaseModel

    if not path:
        return new
    key, rest = path[0], path[1:]
    if isinstance(value, BaseModel):
        made = value.model_copy()
        made.__dict__[key] = _changed(value.__dict__[key], rest, new)
        return made
    if isinstance(value, dict):
        return {**value, key: _changed(value[key], rest, new)}
    rows = list(value)
    rows[key] = _changed(value[key], rest, new)
    return type(value)(rows)


def test_one_changed_value_of_a_real_match_changes_its_guard():
    from beta_engine.domain.matches.models import MatchResult

    table, _ = class_table(native, MatchResult)
    match = _matches(1)[0]
    before = native.content_bytes(table, match)
    codec = graph_codec(MatchResult)
    assert before == native.content_bytes(table, codec.decode(codec.encode(match)))  # another form of the same
    places = _places(match, [])
    assert len(places) > 10000
    for path, value in random.Random(3).sample(places, 60):
        other = value + "x" if type(value) is str else value + 1 if value != value + 1 else 0.0
        assert native.content_bytes(table, _changed(match, path, other)) != before
    assert native.content_bytes(table, match) == before


def test_every_class_of_a_finished_match_is_covered():
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
    )

    table, rows = class_table(native, CalendarContinuationMatch)
    assert {row[0] for row in rows} == set(_classes(CalendarContinuationMatch)) >= {RunCalendar}
    calendar = RunCalendar(weeks_per_year=61, season_start_year_week=1, start_year=2030, season_count=2)
    other = dataclasses.replace(calendar, season_count=3)
    seen = {native.content_bytes(table, value) for value in (calendar, other, copy.copy(calendar))}
    assert None not in seen and len(seen) == 2
    codec = graph_codec(CalendarContinuationMatch)
    assert codec.encode(calendar) is None  # only a guard reads dataclasses


def test_a_replay_uses_the_guard_unless_told_otherwise(monkeypatch):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    monkeypatch.delenv(content_guard.FLAG, raising=False)
    rt = object.__new__(L5Runtime)
    for replay in (False, True):
        rt._replay = replay
        assert (rt._match_guard() is not None) == replay
    monkeypatch.setenv(content_guard.FLAG, "0")
    assert rt._match_guard() is None


def test_a_value_that_its_field_does_not_declare_gets_no_guard():
    from decimal import Decimal

    from beta_engine.domain.matches.models import MatchResult

    table, _ = class_table(native, MatchResult)
    match = _matches(1)[0]
    path = next(path for path, value in _places(match, []) if type(value) is float)
    assert native.content_bytes(table, _changed(match, path, Decimal("1.5"))) is None


def test_switch_and_verification(monkeypatch):
    monkeypatch.delenv(content_guard.FLAG, raising=False)
    assert content_guard.configured_guard() is None
    monkeypatch.setattr(content_guard, "CalendarContinuationMatch", Value)
    monkeypatch.setenv(content_guard.FLAG, "1")
    guard = content_guard.configured_guard()
    assert guard is content_guard.configured_guard(guard) and not guard.verify
    assert guard(Value()) == guard(Value()) != guard(Value(number=1.0))
    assert guard(Hidden()) is None and guard.uses == 3
    monkeypatch.setenv(content_guard.FLAG, "verify")
    checked = content_guard.configured_guard(guard)
    assert checked.verify and checked(Value()) == guard(Value())
    checked._native = type("Broken", (), {"content_bytes": staticmethod(lambda table, value: b"same")})
    token = scoped_writer.set(None)
    try:
        checked(Value())
        with pytest.raises(G2IntegrityError, match="two canonical texts"):
            checked(Value(number=1.0))
    finally:
        scoped_writer.reset(token)
