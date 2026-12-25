"""Repeated parts of one encoding, its text writer and its kept buffers never change a byte."""
import hashlib
import json
import random
import sys
from typing import Any

import pytest
from pydantic import Field, model_serializer

from beta_engine.experiment_gen2.graph_codec import class_table
from beta_engine.experiment_gen2.model_encoding import ModelEncoder
from beta_engine.experiment_gen2.slot_encoding import SlotEncoding
from tests.experiment_gen2.test_gen2_model_encoding import Frozen, Leaf, Tree, reference

try:
    from beta_engine.experiment_gen2 import _g2_canonical as native
except ImportError:
    native = None
compiled = pytest.mark.skipif(getattr(native, "MODEL_API", None) != 1, reason="needs the compiled model encoder")


class Pair(Frozen):
    left: Leaf
    right: Leaf | None = None
    extra: dict[str, Leaf] = {}


class Rows(Frozen):
    name: str = "rows"
    pairs: tuple[Pair, ...] = ()
    trees: tuple[Tree, ...] = ()


EVENTS = []


def _run_events(_value=None):
    """Never omits the field, but runs whatever a test planned first."""
    while EVENTS:
        EVENTS.pop()()
    return False


class Watching(Frozen):
    """Changes a shared object while the model that holds it is being written."""

    number: int = Field(default=1, exclude_if=_run_events)


class Calling(Frozen):
    number: int = 1

    @model_serializer(mode="wrap")
    def _shape(self, handler):
        _run_events()
        return handler(self)


class Mixed(Frozen):
    first: Pair
    middle: Watching | Calling
    second: Pair
    tail: Any = None
    rows: tuple[Pair, ...] = ()


class Twice(Frozen):
    a: Mixed
    b: Mixed


@compiled
def test_shared_and_separate_objects_have_the_same_text():
    encode, leaf = ModelEncoder(native), Leaf(z=0.1, a="č\n" * 9)
    pair = Pair(left=leaf, right=leaf, extra={"b": leaf, "a": leaf})
    tree = Tree(name="t", children=(Tree(name="u"),) * 3)
    shared = Rows(pairs=(pair, pair, Pair(left=leaf)), trees=(tree, tree, Tree(name="w", children=(tree, tree))))
    apart = shared.model_validate_json(shared.model_dump_json())
    assert encode(shared) == encode(apart) == reference(shared) == encode(shared)


@compiled
def test_many_shared_objects_and_random_graphs():
    source, encode = random.Random(20261224), ModelEncoder(native)
    leaves = [Leaf(z=index / 7, a="x" * (index % 23)) for index in range(3000)]
    many = Rows(pairs=tuple(Pair(left=leaf, right=leaf) for leaf in leaves + leaves[::-1]))
    assert encode(many) == reference(many)
    for _ in range(60):
        some = source.sample(leaves, 5)
        pairs = [Pair(left=source.choice(some), right=source.choice([None, *some])) for _ in range(6)]
        value = Rows(pairs=tuple(source.choice(pairs) for _ in range(30)))
        assert encode(value) == reference(value)


@compiled
@pytest.mark.parametrize("middle", (Watching(), Calling()))
def test_a_change_made_by_a_callback_is_never_hidden_by_an_earlier_text(middle):
    encode, leaf = ModelEncoder(native), Leaf(z=1.0)
    pair = Pair(left=leaf, right=leaf)
    value = Mixed(first=pair, middle=middle, second=pair)
    before = reference(value)
    assert encode(value) == before
    EVENTS.append(lambda: leaf.__dict__.update(z=2.0))
    text = json.loads(encode(value))
    assert not EVENTS
    assert text["first"]["left"]["z"] == 1.0
    assert text["second"]["left"]["z"] == text["second"]["right"]["z"] == 2.0
    assert encode(value) == reference(value) != before


@compiled
def test_a_change_is_not_hidden_after_a_large_table_was_released():
    encode, leaf = ModelEncoder(native), Leaf(z=1.0)
    many = tuple(Pair(left=Leaf(z=index)) for index in range(9000))
    kept = [pair.left for pair in many]  # a second reference, so every leaf enters the table
    assert encode(Rows(pairs=many)) == reference(Rows(pairs=many)) and len(kept) == 9000
    first = Pair(left=leaf, right=leaf)
    inner = Mixed(first=first, middle=Watching(), second=first, rows=many)
    # ``inner`` begins before the callback and must not be remembered as a whole.
    EVENTS.append(lambda: leaf.__dict__.update(z=2.0))
    text = json.loads(encode(Twice(a=inner, b=inner)))
    assert text["a"]["first"]["left"]["z"] == 1.0
    assert text["a"]["second"]["left"]["z"] == text["b"]["first"]["left"]["z"] == 2.0


@compiled
def test_a_text_larger_than_the_kept_buffer_and_the_calls_after_it():
    encode = ModelEncoder(native)
    big, small = Leaf(z=1, a="ž\"" * 1_500_000), Leaf(z=2)
    value = Rows(pairs=(Pair(left=big, right=big), Pair(left=small, right=small)))
    for item in (small, value, small, value, small):
        assert encode(item) == reference(item)


@compiled
def test_references_are_balanced():
    encode, leaf = ModelEncoder(native), Leaf(z=1, a="".join(["a", "b"]))
    value = Rows(pairs=(Pair(left=leaf, right=leaf),) * 4)
    counts = sys.getrefcount(leaf), sys.getrefcount(leaf.a), sys.getrefcount(value.pairs[0])
    for _ in range(50):
        encode(value)
    assert (sys.getrefcount(leaf), sys.getrefcount(leaf.a), sys.getrefcount(value.pairs[0])) == counts


@compiled
def test_escapes_at_every_position_of_every_length():
    encode = ModelEncoder(native)
    for length in range(1, 34):
        for special in ('"', "\\", "\n", "\x00", "\x1f", "\x7f", "é", "😀"):
            for at in range(length):
                value = Leaf(z=1, a="a" * at + special + "b" * (length - at - 1))
                assert encode(value) == reference(value)
        plain = Leaf(z=1, a="~" * length)
        assert encode(plain) == reference(plain)


@compiled
def test_a_kept_guard_buffer_gives_equal_bytes_after_a_large_value():
    table, _ = class_table(native, Rows)
    small, big = Rows(name="a"), Rows(name="b" * 5_000_000)
    first = native.content_bytes(table, small)
    large = native.content_bytes(table, big)
    assert first and len(large) > 5_000_000
    assert native.content_bytes(table, small) == first and native.content_bytes(table, big) == large


def test_the_checkpoint_text_must_be_the_ledger_text():
    encoding = SlotEncoding(None, {})
    assert not encoding.agrees("0" * 64, "a")
    encoding.checkpoint_text = "".join(["slot ", "é"])
    digest = hashlib.sha256("slot é".encode()).hexdigest()
    assert not encoding.agrees(digest, "slot e") and not encoding.agrees("0" * 64, None)
    assert encoding.agrees(digest, None)
    ledger = "".join(["slot", " é"])
    assert encoding.agrees(digest, ledger) and encoding.checkpoint_text is ledger
    encoding.clear()
    assert not encoding.agrees(digest, ledger)
