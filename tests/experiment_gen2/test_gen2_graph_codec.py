"""One match as a compact stream between two processes: the same content, types and sharing."""

import gc
import json
import math
import random
import struct
import sys
import weakref
from enum import Enum
from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ConfigDict, PrivateAttr

from beta_engine.domain.matches.models import MatchResult
from beta_engine.experiment_gen2 import compact_history, graph_codec
from beta_engine.experiment_gen2.compact_history import _content


class Side(Enum):
    A = "a"
    B = "b"


class Value(BaseModel):
    model_config = ConfigDict(frozen=True)
    number: float = 0.0
    text: str = ""
    whole: int | None = None


class Changing(BaseModel):
    number: float = 0.0


class Loose(BaseModel):
    model_config = ConfigDict(extra="allow")
    number: float = 0.0


class Hidden(BaseModel):
    number: float = 0.0
    _secret: int = PrivateAttr(default=1)


class Root(BaseModel):
    side: Side = Side.A
    values: tuple[Value, ...] = ()
    changing: tuple[Changing, ...] = ()
    rows: list[Value | int] = []
    table: dict[str, Value | float] = {}
    loose: Loose | None = None
    hidden: Hidden | None = None
    anything: object = None


@pytest.fixture
def codec():
    made = graph_codec.graph_codec(Root)
    if made is None:
        pytest.skip("needs the compiled extension")
    return made


@pytest.fixture
def history(monkeypatch):
    monkeypatch.setenv(compact_history.FLAG, "1")
    made = compact_history.configured_history()
    if not isinstance(made, compact_history.CompactHistory):
        pytest.skip("needs the compiled extension")
    return made


def _moved(codec, root):
    data = codec.encode(root)
    assert type(data) is bytes
    return codec.decode(data)


def _matches(count):
    from beta_engine.experiment_gen2.match_workers import _play
    from tools.bench_match_engine import build_cases

    return [_play(case.context, case.simulation_seed, case.snapshot_hash, case.effective_match_health)
            for case in build_cases(count)]


def test_values_types_and_names_are_exact(codec):
    values = (Value(number=-0.0), Value(number=0.0), Value(number=math.inf), Value(number=5e-324, text="č\0😀"),
              Value(whole=-2**63), Value(whole=2**63 - 1), Value.model_construct(number=1), Value(number=1.0),
              Value.model_construct(whole=True), Value.model_construct(whole=1), Value.model_construct(text=b""[:0].decode()))
    root = Root(side=Side.B, values=values, rows=[values[0], 3], table={"b": 1.5, "a": values[3]})
    moved = _moved(codec, root)
    assert _content(moved) == _content(root) and moved == root and moved.side is Side.B
    assert [value.model_fields_set for value in moved.values] == [value.model_fields_set for value in values]
    assert [type(value.number) for value in moved.values][6:8] == [int, float]
    assert list(moved.table) == ["b", "a"] and moved.__pydantic_extra__ is None and moved.__pydantic_private__ is None
    nan = struct.unpack("<d", struct.pack("<Q", 0x7FF8000000000001))[0]
    assert struct.pack("<d", _moved(codec, Root(values=(Value(number=nan),))).values[0].number) == struct.pack("<d", nan)


def test_only_values_that_cannot_change_are_shared(codec):
    row = [Value(number=2.5)]
    root = Root(values=(Value(number=2.5), Value(number=2.5), Value(text="x")),
                changing=(Changing(number=2.5), Changing(number=2.5)), anything=(row, row, [Value(number=2.5)]))
    moved = _moved(codec, root)
    assert moved.values[0] is moved.values[1] is moved.anything[0][0]
    assert moved.changing[0] is not moved.changing[1]
    assert moved.anything[0] is moved.anything[1] and moved.anything[0] is not moved.anything[2]
    moved.changing[0].number = 3.0
    assert moved.changing[1].number == 2.5 and moved.changing[0].model_dump() == {"number": 3.0}


def _incomplete():
    value = Value()
    del value.__dict__["text"]
    return value


@pytest.mark.parametrize("value", (
    Loose(number=1.0), Hidden(), object(), {1: 2}, {1, 2}, 2**63, b"bytes", "\ud800", Value,
    type("Text", (str,), {})("x"), type("Other", (BaseModel,), {})(), _incomplete()))
def test_anything_else_is_declined(codec, value):
    assert codec.encode(Root.model_construct(anything=(1, value))) is None


def test_a_cycle_and_a_deep_graph_are_declined(codec):
    rows = []
    rows.append(rows)
    assert codec.encode(Root.model_construct(anything=rows)) is None
    deep = ()
    for _ in range(5000):
        deep = (deep,)
    assert codec.encode(Root.model_construct(anything=deep)) is None


def test_damaged_bytes_never_give_an_unsafe_value(codec):
    data = codec.encode(Root(values=(Value(number=1.5, text="abc"), Value(whole=7)), rows=[1], table={"a": 1.0}))
    for size in range(len(data)):
        try:  # a short stream may end in a plain value, which the caller's type check refuses
            assert not isinstance(codec.decode(data[:size]), Root)
        except ValueError:
            pass
    source = random.Random(1)
    for _ in range(20000):
        changed = bytearray(data)
        for _ in range(source.randint(1, 3)):
            changed[source.randrange(len(changed))] = source.randrange(256)
        try:
            repr(codec.decode(bytes(changed)))
        except (ValueError, UnicodeDecodeError, TypeError):
            pass


def test_both_sides_number_the_same_classes(codec, monkeypatch):
    assert codec.signature == graph_codec.graph_codec(Root).signature != graph_codec.graph_codec(Value).signature
    monkeypatch.setitem(sys.modules, "beta_engine.experiment_gen2._g2_canonical", SimpleNamespace())
    from beta_engine import experiment_gen2

    monkeypatch.setattr(experiment_gen2, "_g2_canonical", SimpleNamespace(), raising=False)
    assert graph_codec.graph_codec(Root) is None


def test_real_matches_arrive_in_the_compact_form(history):
    matches = _matches(3)
    expected = [match.model_dump_json() for match in matches]
    sender, receiver = graph_codec.graph_codec(MatchResult), graph_codec.graph_codec(MatchResult, history)
    moved = [_moved_between(sender, receiver, match) for match in matches]
    assert moved == matches and [match.model_dump_json() for match in moved] == expected
    assert list(map(_content, moved)) == list(map(_content, matches))
    assert json.loads(expected[0]) == moved[0].model_dump(mode="json")
    # Nothing is left for the walk over the finished event.
    replaced = history._field_sets.replaced
    before = history.merged, history.compacted
    history.finished(moved)
    history.share(tuple(moved))
    assert (history.merged, history.compacted) == before and history._field_sets.replaced == replaced
    history.require_unchanged()
    history.share(tuple(moved))  # an ordinary walk finds no larger dictionary either
    assert history.compacted == before[1] and list(map(_content, moved)) == list(map(_content, matches))


def _moved_between(sender, receiver, match):
    return receiver.decode(sender.encode(match))


def test_nothing_is_kept_after_the_codec(history):
    codec = graph_codec.graph_codec(MatchResult, history)
    match = _matches(1)[0]
    data = codec.encode(match)
    text = codec.decode(data).rally_log.events[0].score_before
    codec.decode(data)
    count, alive = sys.getrefcount(text), weakref.ref(codec)
    del codec
    assert alive() is None and sys.getrefcount(text) <= count  # at once, without the collector
