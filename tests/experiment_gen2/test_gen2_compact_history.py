"""Compacting an event changes neither a value nor what a reader can observe."""

import copy
import gc
import math
import pickle
import struct
import sys
from enum import Enum

import pytest
from pydantic import BaseModel, ConfigDict, PrivateAttr

from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.experiment_gen2 import compact_history as compacting
from beta_engine.experiment_gen2 import shared_field_sets
from beta_engine.experiment_gen2.ledger import G2IntegrityError

try:
    from beta_engine.experiment_gen2 import _g2_canonical as native
except ImportError:
    native = None

# A module-level skip would precede the selection record of the CI telemetry.
pytestmark = pytest.mark.skipif(not hasattr(native, "compact_values"), reason="Compiled extension is not built")


class Kind(str, Enum):
    A = "a"


class Bar(BaseModel):
    kind: Kind = Kind.A
    now: float = 0.0
    top: float = 100.0


class Point(BaseModel):
    model_config = ConfigDict(frozen=True)
    x: float
    y: float = 0.0
    label: str = "p"


class Tree(BaseModel):
    model_config = ConfigDict(frozen=True)
    points: tuple[Point, ...] = ()
    bars: tuple[Bar, ...] = ()
    raw: dict = {}
    listed: list = []
    child: "Tree | None" = None


def tree(n=60):
    text = canonical_bytes({
        "points": [{"x": i % 3 + 0.5, "label": f"player {i % 2}"} for i in range(n)],
        "bars": [{"now": i % 4 + 0.25} for i in range(n)],
        "raw": {"z": 0.5, "list": [0.5, 0.5], "b": "player 0"},
        "listed": [0.5, {"q": 1.5}],
        "child": {"points": [{"x": 0.5, "label": "player 0"}]},
    }).decode()
    return Tree.model_validate_json(text)


@pytest.fixture(params=["1", "verify"])
def history(request, monkeypatch):
    monkeypatch.setenv(compacting.FLAG, request.param)
    return compacting.configured_history()


def test_equal_immutable_values_become_one_object_and_the_content_stays(history):
    value, expected = tree(), tree()
    before = compacting._content(value.points)
    assert history.share(value) is value
    assert value == expected and compacting._content(value.points) == before
    assert canonical_bytes(value.model_dump(mode="json")) == canonical_bytes(expected.model_dump(mode="json"))
    assert value.model_dump(exclude_unset=True) == expected.model_dump(exclude_unset=True)
    assert value.model_dump_json() == expected.model_dump_json() and repr(value) == repr(expected)
    assert len({id(p) for p in value.points}) == 6 == len({(p.x, p.label) for p in value.points})
    assert value.child.points[0] is value.points[0]
    assert len({id(p.x) for p in value.points}) == 3
    assert history.merged and history.compacted


def test_float_growth_and_repeated_container_aliases(history):
    # Exercise multiple table doublings, including distinct objects whose
    # numbers compare equal but have different binary representations.
    values = [i / 4096 for i in range(4096)] + [-0.0, math.inf, -math.inf]
    first = tuple(float.fromhex(v.hex()) for v in values)
    second = tuple(float.fromhex(v.hex()) for v in values)
    shared = [first, second]
    history.share((shared, shared))
    assert shared[0] is first and shared[1] is second
    assert all(x is y for x, y in zip(first, second, strict=True))
    assert [v.hex() for v in first] == [v.hex() for v in values]


def test_early_names_preserve_content_and_leave_copied_context_inactive(history):
    from concurrent.futures import ThreadPoolExecutor
    from contextvars import copy_context

    from beta_engine.domain.players.calendar_continuation_match import _result_observer

    first, second = tree(), tree()
    assert _result_observer.get() is None
    with pytest.raises(RuntimeError, match="abort"):
        with compacting.share_result_names(history):
            _result_observer.get()(first)
            _result_observer.get()(second)
            assert first.points[0].model_fields_set is second.points[0].model_fields_set
            assert first.points[0] is not second.points[0]
            assert first.model_dump_json() == tree().model_dump_json()
            saved = copy_context()
            other = tree()
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(saved.run, _result_observer.get(), other).result()
            assert other.points[0].model_fields_set is not first.points[0].model_fields_set
            raise RuntimeError("abort")
    assert _result_observer.get() is None
    third = tree()
    saved.run(_result_observer.get)(third)
    assert third.points[0].model_fields_set is not first.points[0].model_fields_set


def test_models_that_can_change_stay_separate_and_independent(history):
    value = history.share(tree())
    assert len({id(bar) for bar in value.bars}) == len(value.bars)
    assert value.bars[0].now is value.bars[4].now
    value.bars[0].now = 7.5
    value.bars[0].__dict__["top"] = 8.5
    assert (value.bars[4].now, value.bars[4].top) == (0.25, 100.0)
    assert value.bars[0].model_dump() == {"kind": Kind.A, "now": 7.5, "top": 8.5}


def test_dicts_and_lists_keep_their_own_items(history):
    value = tree()
    numbers = [value.raw["z"], *value.raw["list"], value.listed[0]]
    history.share(value)
    assert all(a is b for a, b in zip(numbers, [value.raw["z"], *value.raw["list"], value.listed[0]]))
    value.raw["list"].append(2)
    assert value.listed == [0.5, {"q": 1.5}]


def test_exact_values_of_different_kinds_are_never_merged(history):
    class Any_(BaseModel):
        model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)
        v: object

    class Other(BaseModel):
        model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)
        v: object

    class Text(str):
        pass

    payload = struct.unpack("d", struct.pack("Q", 0x7FF8000000000001))[0]
    values = [0.0, -0.0, 0, False, 1, True, 1.0, "1", Text("1"), None, math.nan, payload, (0.0,), (-0.0,), (0,), ()]
    models = [Any_(v=v) for v in values] + [Other(v=0.0)]
    history.share(models)
    assert len({id(m) for m in models}) == len(models)
    root = tuple(Any_(v=v) for v in values) + (Other(v=0.0), Any_(v=0.0))
    history.share(root)
    assert len({id(m) for m in root}) == len(root) - 1 and root[-1] is root[0]
    for model, value in zip(root, values):
        assert type(model.v) is type(value)
        if type(value) is float:
            assert struct.pack("d", model.v) == struct.pack("d", value)
        elif type(value) is not tuple:
            assert model.v == value


def test_field_names_extra_and_private_content_keep_models_apart(history):
    class Extra(BaseModel):
        model_config = ConfigDict(frozen=True, extra="allow")
        x: float

    class Private(BaseModel):
        model_config = ConfigDict(frozen=True)
        x: float
        _note: str = PrivateAttr(default="")

    root = (Point(x=1.5), Point(x=1.5, y=0.0), Point(x=1.5), Extra(x=1.5, more=1), Extra(x=1.5, more=1),
            Private(x=1.5), Private(x=1.5))
    root[6]._note = "other"
    history.share(root)
    assert root[0] is root[2] and root[0] is not root[1]
    assert root[0].model_fields_set == {"x"} and root[1].model_fields_set == {"x", "y"}
    assert root[3] is not root[4] and root[3].more == 1
    assert root[5] is not root[6] and (root[5]._note, root[6]._note) == ("", "other")


def test_order_missing_names_and_foreign_entries_of_a_dictionary_survive(history):
    odd = Point.model_construct(_fields_set={"y"}, y=2.5)
    turned = Point.model_construct(_fields_set={"x", "y", "label"}, x=1.5, y=2.5, label="p")
    turned.__dict__ = {"label": "p", "y": 2.5, "x": 1.5, "cached": (1.5, 1.5)}
    straight = Point(x=1.5, y=2.5, label="p")
    history.share((odd, turned, straight))
    assert list(odd.__dict__) == ["y", "label"] or set(odd.__dict__) == {"y", "label"}
    assert list(turned.__dict__) == ["label", "y", "x", "cached"] and turned.cached == (1.5, 1.5)
    assert list(straight.__dict__) == ["x", "y", "label"]


def test_dictionaries_get_smaller_and_very_wide_models_stay(history):
    Wide = type("Wide", (BaseModel,), {"__annotations__": {f"f{i}": int for i in range(30)}})
    value = tree()
    size = sum(sys.getsizeof(b.__dict__) for b in value.bars)
    wide = [Wide(**{f"f{i}": i for i in range(30)}) for _ in range(3)]
    dicts = [w.__dict__ for w in wide]
    history.share(value)
    history.share(wide)
    assert sum(sys.getsizeof(b.__dict__) for b in value.bars) < size * 0.6
    assert all(w.__dict__ is d for w, d in zip(wide, dicts))


@pytest.mark.parametrize("again", [
    lambda p: p.model_copy(update={"y": 9.0}), copy.copy, copy.deepcopy,
    lambda p: pickle.loads(pickle.dumps(p)), lambda p: Point.model_validate(p.model_dump()),
])
def test_copies_of_a_compact_model_are_ordinary_models(history, again):
    value = history.share(tree())
    first = value.points[0]
    made = again(first)
    assert made.x == first.x and made.label == first.label and first.y == 0.0
    made.__dict__["y"] = 4.0
    assert first.y == 0.0 and value.points[6].y == 0.0
    with pytest.raises(ValueError, match="frozen"):
        first.x = 2.0


def test_narrowed_dictionary_is_released_before_visiting_the_next_model():
    first = Point(x=7.5)
    previous = first.__dict__
    held = sys.getrefcount(previous)
    observed = []

    def describe(model):
        if model is Bar:
            observed.append(sys.getrefcount(previous))
        return compacting._describe(model)

    value = (first, Bar(), first)
    native.compact_values(value, {}, describe, BaseModel, *compacting._SLOTS)
    assert first.__dict__ is not previous and first.__dict__ == previous
    assert observed == [held - 1]
    assert value[0] is value[2]
    previous["x"] = 10.0
    assert first.x == 7.5


def test_two_models_with_a_shared_dictionary_keep_all_values(history):
    first, second = Bar(now=0.25), Bar(now=0.25)
    second.__dict__ = first.__dict__
    alias = first.__dict__
    root = [first, second, alias, first]
    history.share(root)
    assert first.__dict__ == second.__dict__ == alias
    assert root[0] is root[3] and root[1] is not first
    assert root[2] is alias


def test_a_second_pass_changes_nothing_and_replaced_values_are_released(history):
    value = tree()
    first, copy_ = value.points[0], value.points[6]
    held = sys.getrefcount(copy_)
    history.share(value)
    assert value.points[6] is first and sys.getrefcount(copy_) == held - 1
    state = history.merged, history.compacted
    dicts = [p.__dict__ for p in value.points]
    history.share(value)
    assert history.compacted == state[1] and all(p.__dict__ is d for p, d in zip(value.points, dicts))
    gc.collect()
    assert value == tree()


def test_nothing_is_held_after_the_event_is_dropped(history):
    import weakref

    class Held(BaseModel):
        model_config = ConfigDict(frozen=True)
        x: float
        __slots__ = ("__weakref__",)

    root = (Held(x=1.5), Held(x=1.5), Held(x=2.5))
    alive = [weakref.ref(m) for m in root]
    history.share(root)
    del root
    gc.collect()
    assert [ref() for ref in alive] == [None] * 3


def test_too_deep_graph_is_refused_without_damage(history):
    value = Tree()
    for _ in range(300):
        value = Tree(child=value)
    if history.verify:
        before = compacting._content(value)
    with pytest.raises(RecursionError):
        history.share(value)
    if history.verify:
        assert compacting._content(value) == before


def test_native_function_rejects_foreign_arguments():
    slots = compacting._SLOTS
    with pytest.raises(TypeError, match="object slots"):
        native.compact_values(Point(x=1), {}, bool, BaseModel, type.__dict__["__basicsize__"], *slots[1:])
    for answer in (True, (1, 2), (True, int), (True,)):
        with pytest.raises(TypeError, match="Expected .frozen"):
            native.compact_values(Point(x=1), {}, lambda _, a=answer: a, BaseModel, *slots)

    def refuse(_):
        raise RuntimeError("no decision")

    with pytest.raises(RuntimeError, match="no decision"):
        native.compact_values(Point(x=1), {}, refuse, BaseModel, *slots)


def test_verification_reports_changed_content(monkeypatch):
    monkeypatch.setenv(compacting.FLAG, "verify")
    history = compacting.configured_history()

    def broken(root, *_):
        root.points[0].__dict__["x"] = 9.0
        return 1, 0

    history._compact = broken
    with pytest.raises(G2IntegrityError, match="changed the content"):
        history.share(tree())


def test_switches(monkeypatch):
    monkeypatch.delenv(compacting.FLAG, raising=False)
    monkeypatch.delenv(shared_field_sets.FLAG, raising=False)
    assert compacting.configured_history() is None
    monkeypatch.setenv(shared_field_sets.FLAG, "1")
    sets = compacting.configured_history()
    assert type(sets) is shared_field_sets.FieldSets and compacting.configured_history(sets) is sets
    monkeypatch.setenv(compacting.FLAG, "1")
    current = compacting.configured_history(sets)
    assert type(current) is compacting.CompactHistory and compacting.configured_history(current) is current
    monkeypatch.delenv(compacting.FLAG)
    assert type(compacting.configured_history(current)) is shared_field_sets.FieldSets
    monkeypatch.setenv(compacting.FLAG, "verify")
    assert compacting.configured_history(current).verify
    monkeypatch.delattr(native, "compact_values")
    with pytest.raises(RuntimeError, match="requires the compiled extension"):
        compacting.configured_history()
    monkeypatch.setenv(compacting.FLAG, "1")
    assert type(compacting.configured_history()) is shared_field_sets.FieldSets


def test_changed_shared_name_set_still_fails_closed(history):
    leaf = history.share((Point(x=1.5),))[0]
    leaf.__pydantic_fields_set__.add("y")
    with pytest.raises(G2IntegrityError, match="was changed"):
        history.share(Point(x=2.5))


def test_verified_name_sets_stay_verified_under_compaction(monkeypatch):
    monkeypatch.setenv(compacting.FLAG, "1")
    monkeypatch.setenv(shared_field_sets.FLAG, "1")
    plain = compacting.configured_history()
    assert not plain._field_sets.verify
    monkeypatch.setenv(shared_field_sets.FLAG, "verify")
    current = compacting.configured_history(plain)
    assert current is not plain and current._field_sets.verify and not current.verify
    assert compacting.configured_history(current) is current


def test_values_in_additional_slots_prevent_a_merge(history):
    class Tagged(BaseModel):
        model_config = ConfigDict(frozen=True)
        __slots__ = ("tag",)
        x: float

    rows = Tagged(x=1.0), Tagged(x=1.0)
    for row, tag in zip(rows, "ab", strict=True):
        object.__setattr__(row, "tag", tag)
    assert [row.tag for row in history.share([*rows])] == ["a", "b"]


def test_reloaded_runtimes_reuse_the_class_descriptions(monkeypatch):
    monkeypatch.setenv(compacting.FLAG, "1")
    compacting.configured_history().share(Point(x=1.5))
    known = compacting._CLASSES[Point]
    compacting.configured_history().share(Point(x=2.5))
    assert compacting._CLASSES[Point] is known


class Result(Tree):
    match_id: str


def test_batches_only_compact_new_scheduled_results_once(history):
    from beta_engine.domain.players.calendar_continuation_match import _result_observer

    size = compacting._RESULT_BATCH
    current = [Result(match_id=str(i), points=tree(12).points) for i in range(size + 1)]
    archived = Result(match_id="prior", points=tree(12).points)
    expected = compacting._content(current)
    with compacting.compact_slot_results(history, {r.match_id for r in current}):
        observe = _result_observer.get()
        for result in current:
            observe(archived)
            observe(result)
            observe(result)
    assert all(a is b for a, b in zip(history._finished, current[:-1], strict=True))
    assert current[0].points[0] is current[0].points[6]
    assert current[-1].points[0] is not current[-1].points[6]
    assert archived.points[0] is not archived.points[6]
    history.share(current)
    assert history._finished == ()
    assert current[-1].points[0] is current[-1].points[6]
    assert compacting._content(current) == expected


def test_rejected_batch_is_not_used_for_another_command(history):
    from beta_engine.domain.players.calendar_continuation_match import _result_observer

    matches = [Result(match_id=str(i), points=tree(12).points) for i in range(compacting._RESULT_BATCH)]
    with pytest.raises(RuntimeError, match="reject"):
        with compacting.compact_slot_results(history, {r.match_id for r in matches}):
            for result in matches:
                _result_observer.get()(result)
            raise RuntimeError("reject")
    assert history._finished == () and _result_observer.get() is None


def test_unconsumed_results_do_not_survive_journal_rejection(history):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

    rt = object.__new__(L5Runtime)
    rt._field_sets, rt._digests = history, {}
    history.finished([tree()])
    rt._release_slot_encoding(SlotEncoding(rt, {}))
    assert history._finished == ()


def test_partial_or_worker_slot_keeps_the_name_only_observer(history):
    from types import SimpleNamespace
    from beta_engine.domain.players.calendar_continuation_match import _result_observer

    matches = [Result(match_id=str(i), points=tree(12).points) for i in range(compacting._RESULT_BATCH)]
    with compacting.live_slot_results(history, SimpleNamespace(scheduled=matches), fresh=False):
        for result in matches:
            _result_observer.get()(result)
    assert matches[0].points[0] is not matches[0].points[6]
    assert history._finished == ()
