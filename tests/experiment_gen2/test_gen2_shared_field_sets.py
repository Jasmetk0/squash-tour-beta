"""Only equal name sets of models become one object. No model or value is shared."""

import copy
import gc
import os
import pickle
import sys

import pytest
from pydantic import BaseModel, ConfigDict

from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.experiment_gen2 import shared_field_sets as sharing
from beta_engine.experiment_gen2.ledger import G2IntegrityError

try:
    from beta_engine.experiment_gen2 import _g2_canonical as native
except ImportError:
    native = None

# A module-level skip would precede the selection record of the CI telemetry.
needs_native = pytest.mark.skipif(
    os.environ.get("SQUASH_GEN2_NATIVE") == "0" or not hasattr(native, "share_field_sets"),
    reason="Compiled extension is not built or switched off")


class Leaf(BaseModel):
    model_config = ConfigDict(frozen=True)
    a: int
    b: int = 0


class Open(BaseModel):
    a: int
    leaf: Leaf | None = None


class Tree(BaseModel):
    model_config = ConfigDict(frozen=True)
    leaves: tuple[Leaf, ...] = ()
    listed: list[Leaf] = []
    named: dict[str, Leaf] = {}
    opened: Open | None = None
    child: "Tree | None" = None


def names(model):
    return model.__pydantic_fields_set__


@pytest.fixture(params=[pytest.param("1", marks=needs_native), pytest.param("verify", marks=needs_native), "python"])
def sets(request, monkeypatch):
    if request.param == "python":
        monkeypatch.setenv("SQUASH_GEN2_NATIVE", "0")
    monkeypatch.setenv(sharing.FLAG, "1" if request.param == "python" else request.param)
    found = sharing.configured_field_sets()
    assert (found._share is sharing._share_in_python) is (request.param == "python")
    return found


def tree():
    return Tree.model_validate_json(
        '{"leaves":[{"a":1},{"a":2},{"a":3,"b":4}],"listed":[{"a":5}],"named":{"x":{"a":6,"b":7}},'
        '"opened":{"a":8,"leaf":{"a":9}},"child":{"leaves":[{"a":10}]}}')


def test_equal_sets_are_shared_in_every_container_and_values_stay(sets):
    value = tree()
    expected, dump = tree(), value.model_dump(exclude_unset=True)
    leaves = value.leaves
    assert sets.share(value) is value
    assert value == expected and value.leaves is leaves
    assert value.model_dump(exclude_unset=True) == dump
    assert canonical_bytes(value.model_dump(mode="json")) == canonical_bytes(expected.model_dump(mode="json"))
    only_a = [*value.leaves[:2], value.listed[0], value.opened.leaf, value.child.leaves[0]]
    assert len({id(names(leaf)) for leaf in only_a}) == 1 and names(only_a[0]) == {"a"}
    assert names(value.leaves[2]) is names(value.named["x"]) and names(value.leaves[2]) == {"a", "b"}
    assert names(value) is not names(value.child)


@needs_native
def test_python_shares_exactly_what_the_extension_shares():
    def sharing_of(share):
        leaf, own = Leaf(a=1), Leaf(a=2)
        own.__dict__["a"] = (own.a, leaf)  # a place where no annotation expects a model
        graph = [tree(), leaf, own, (leaf, [{"k": leaf}]), Open(a=1), Open(a=2, leaf=leaf), Open(a=3, leaf=None),
                 Open.model_construct(_fields_set={"a", "other"}, a=1), 1.5, None, object()]
        sets = sharing.FieldSets(share)
        for _ in range(2):
            sets.share(graph)
        owners = {}
        groups = [owners.setdefault(id(names(model)), len(owners)) for model in sharing._models(graph)]
        found = [sorted(names(model)) for model in sharing._models(graph)]
        table = {model.__name__: known and (type(known), [sorted(item) for item in known])
                 for model, known in sets._table.items()}
        return sets.replaced, groups, found, table

    assert sharing_of(sharing._share_in_python) == sharing_of(native.share_field_sets)


def test_every_profile_start_without_the_extension_shares_and_keeps_its_proof(monkeypatch):
    from beta_engine.experiment_gen2.compact_history import configured_history

    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "0")
    monkeypatch.setenv(sharing.FLAG, "1")
    monkeypatch.setenv("SQUASH_GEN2_COMPACT_HISTORY", "1")
    current = configured_history()
    first = current.share(Leaf(a=1))
    assert configured_history(current) is current
    names(first).add("b")
    with pytest.raises(G2IntegrityError, match="was changed"):
        configured_history(current).require_unchanged()


def test_sets_are_shared_across_calls_but_not_across_classes(sets):
    class Other(BaseModel):
        model_config = ConfigDict(frozen=True)
        a: int

    first, second, other = Leaf(a=1), Leaf(a=2), Other(a=1)
    for value in (first, second, other):
        sets.share(value)
    assert names(first) is names(second) and names(first) is not names(other)


def test_models_that_can_change_share_only_the_complete_set(sets):
    first, second = Open(a=1), Open(a=2)
    third, fourth = Open(a=3, leaf=None), Open(a=4, leaf=Leaf(a=5))
    sets.share([first, second, third, fourth])
    assert names(first) is not names(second) and names(third) is names(fourth)
    first.leaf = Leaf(a=3)
    assert names(first) == {"a", "leaf"} and names(second) == {"a"}
    third.a, third.leaf = 9, Leaf(a=6)
    assert names(third) is names(fourth) and names(third) == {"a", "leaf"}
    changed = third.model_copy(update={"a": 7})
    assert names(changed) is not names(third)
    sets.share([first, second])
    assert names(first) is names(third)


def test_classes_with_extra_names_and_unknown_names_are_left_alone(sets):
    class Extra(BaseModel):
        model_config = ConfigDict(extra="allow")
        a: int

    first, second = Extra(a=1), Extra(a=2)
    odd = Open.model_construct(_fields_set={"a", "other"}, a=1)
    sets.share([first, second, odd])
    first.more = 1
    assert names(first) is not names(second) and "more" not in names(second)
    assert names(odd) == {"a", "other"}


@pytest.mark.parametrize("change", [
    lambda leaf: leaf.model_copy(update={"b": 5}),
    lambda leaf: names(copied := copy.copy(leaf)).add("b") or copied,
    lambda leaf: names(copied := copy.deepcopy(leaf)).add("b") or copied,
    lambda leaf: names(copied := pickle.loads(pickle.dumps(leaf))).add("b") or copied,
    lambda leaf: names(built := Leaf.model_construct(a=1)).add("b") or built,
    lambda leaf: names(read := Leaf.model_validate(leaf.model_dump(exclude_unset=True))).add("b") or read,
], ids=["model_copy", "copy", "deepcopy", "pickle", "model_construct", "validate"])
def test_new_models_never_write_into_a_shared_set(sets, change):
    first, second = Leaf(a=1), Leaf(a=2)
    sets.share((first, second))
    assert names(change(first)) == {"a", "b"}
    assert names(first) == names(second) == {"a"}
    sets.share(first)


def test_changed_shared_set_fails_closed(sets):
    first = Leaf(a=1)
    sets.share(first)
    names(first).add("b")
    with pytest.raises(G2IntegrityError, match="was changed"):
        sets.share(Leaf(a=2))


def test_an_interrupted_walk_leaves_no_false_alarm(sets):
    share = sets._share

    def interrupted(*args):
        share(*args)
        raise MemoryError

    sets.share(Leaf(a=1))
    sets._share = interrupted
    with pytest.raises(MemoryError):
        sets.share((Leaf(a=1, b=2), tree()))  # one more set of a class that is already known
    sets._share = share
    value = sets.share(tree())
    names(value.child).add("unknown")
    with pytest.raises(G2IntegrityError):
        sets.require_unchanged()


def test_asking_for_a_set_never_accepts_a_changed_one(sets):
    shared = sets.named(Leaf, {"a"})
    sets.require_unchanged()
    shared.add("b")
    sets.named(Leaf, {"a", "b"})
    sets.named(Leaf, {"b"})
    with pytest.raises(G2IntegrityError, match="field names was changed"):
        sets.require_unchanged()


def test_frozen_assignment_is_still_rejected(sets):
    leaf = sets.share(Leaf(a=1))
    with pytest.raises(ValueError, match="frozen"):
        leaf.b = 2
    assert names(leaf) == {"a"}


def test_replaced_sets_are_released_and_shared_graphs_are_visited_once(sets):
    leaf = Leaf(a=1)
    own = names(leaf)
    held = sys.getrefcount(own)
    value = (leaf,) * 5
    sets.share(value)
    assert sys.getrefcount(own) == held - 1 and sets.replaced == 1
    sets.share(value)
    assert sets.replaced == 1
    gc.collect()
    assert leaf == Leaf(a=1)


@needs_native
def test_native_function_rejects_a_foreign_slot():
    with pytest.raises(TypeError, match="object slot"):
        native.share_field_sets(Leaf(a=1), {}, BaseModel, Leaf.__dict__.get("missing") or type.__dict__["__basicsize__"],
                                bool)

    def refuse(_):
        raise RuntimeError("no decision")

    with pytest.raises(RuntimeError, match="no decision"):
        native.share_field_sets(Leaf(a=1), {}, BaseModel, sharing._SLOT, refuse)
    for entry in (1, [], [1], ("a",)):
        with pytest.raises(TypeError, match="Expected None"):
            native.share_field_sets(Leaf(a=1), {}, BaseModel, sharing._SLOT, lambda _, entry=entry: entry)


@needs_native
def test_switch_is_opt_in_and_verification_needs_the_extension(monkeypatch):
    monkeypatch.delenv(sharing.FLAG, raising=False)
    assert sharing.configured_field_sets() is None
    monkeypatch.setenv(sharing.FLAG, "1")
    current = sharing.configured_field_sets()
    assert sharing.configured_field_sets(current) is current
    monkeypatch.setenv(sharing.FLAG, "verify")
    assert sharing.configured_field_sets(current) is not current
    monkeypatch.delattr(native, "share_field_sets")
    with pytest.raises(RuntimeError, match="requires the compiled extension"):
        sharing.configured_field_sets()
    monkeypatch.setenv(sharing.FLAG, "1")
    assert sharing.configured_field_sets()._share is sharing._share_in_python


@needs_native
def test_runtime_proves_the_shared_sets_before_it_executes_and_starts_anew_on_reload(monkeypatch):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    # This bare runtime has no compiled writer, which the digest proof mode rightly demands.
    # Compact history would take over the switch under test.
    monkeypatch.delenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", raising=False)
    monkeypatch.delenv("SQUASH_GEN2_COMPACT_HISTORY", raising=False)
    rt = object.__new__(L5Runtime)
    rt._reject_unverified_draft_writes = lambda: None
    rt._persist = None
    monkeypatch.setenv(sharing.FLAG, "1")
    leaf = rt._ready_field_sets().share(Leaf(a=1))
    names(leaf).add("b")
    monkeypatch.setattr(L5Runtime.__mro__[1], "execute", lambda *_a, **_k: pytest.fail("must not reach the journal"))
    with pytest.raises(G2IntegrityError, match="was changed"):
        rt.execute({"command": {"action": "next-slot"}})

    def absent(*_):
        raise RuntimeError("failed head lookup")

    rt.store = SimpleNamespace(branch_head=absent)
    rt.run_id = rt.pointer_id = "x"
    with pytest.raises(RuntimeError, match="failed head lookup"):
        rt._load_head(semantic=True)
    assert rt._field_sets is None and rt._ready_field_sets().share(Leaf(a=2)) == Leaf(a=2)

    monkeypatch.setenv(sharing.FLAG, "verify")
    monkeypatch.delattr(native, "share_field_sets")
    with pytest.raises(RuntimeError, match="requires the compiled extension"):
        rt.execute({"command": {"action": "next-slot"}})
