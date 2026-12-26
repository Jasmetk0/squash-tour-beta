"""Exact JSON-mode bytes, declined values and isolation of the compiled model encoder."""
import json
import random
from dataclasses import dataclass
from enum import Enum
from typing import Annotated, Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, RootModel, computed_field, model_serializer
from typing_extensions import TypeAliasType, TypedDict

from beta_engine.domain import canonical_records
from beta_engine.domain.canonical_records import scoped_writer
from beta_engine.domain.matches.content_hash import canonical_sha256, model_sha256
from beta_engine.experiment_gen2.model_encoding import ModelEncoder, specification
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer


class Colour(str, Enum):
    RED = "červená"
    BLUE = 'b"lue'


class Number(int, Enum):
    ONE = 1


@dataclass(frozen=True, slots=True)
class Clock:
    weeks: int
    label: str = "ž"


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Leaf(Frozen):
    z: float
    a: str = "\x00\n"
    colour: Colour = Colour.RED


class WiderLeaf(Leaf):
    hidden: int = 1


class Omitting(Frozen):
    values: tuple[int, ...] = Field(default=(), exclude_if=lambda value: not value)
    kept: int | None = None


class Custom(Frozen):
    first: int = 1

    @model_serializer(mode="wrap")
    def _shape(self, handler):
        body = handler(self)
        body["added"] = [True, None]
        return body


class Tree(Frozen):
    name: str
    children: tuple["Tree", ...] = ()


class Root(Frozen):
    clock: Clock
    leaves: tuple[Leaf, ...]
    either: Leaf | Omitting | str | None = None
    omitting: Omitting = Omitting()
    custom: Custom = Custom()
    mapping: dict[str, Leaf] = {}
    anything: Any = None
    literal: Literal[Colour.BLUE] | None = None
    tree: Tree = Tree(name="t", children=(Tree(name="é"), Tree(name="u", children=(Tree(name="v"),))))
    rows: list[list[float]] = []
    hash: str = "x"


def reference(value, exclude=()):
    body = value.model_dump(mode="json", exclude=set(exclude))
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


@pytest.fixture
def native():
    module = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    if getattr(module, "MODEL_API", None) != 1:
        pytest.skip("This build has no model encoder")
    return module


@pytest.fixture
def encode(native):
    return ModelEncoder(native)


def sample(**changes):
    leaf = Leaf(z=-0.0)
    values = dict(clock=Clock(61), leaves=(leaf, Leaf(z=5e-324, colour=Colour.BLUE), leaf))
    return Root(**{**values, **changes})


@pytest.mark.parametrize("changes", [
    {}, {"either": Leaf(z=1e22)}, {"either": Omitting(values=(3, 2))}, {"either": "\\"},
    {"mapping": {"ž": Leaf(z=1.5), "a\n": Leaf(z=2)}}, {"anything": {"b": [1, None, {"a": -1.0}]}},
    {"literal": Colour.BLUE}, {"rows": [[0.1, 1e-7], []]}, {"omitting": Omitting(values=(0,), kept=2**63 - 1)},
])
def test_exact_bytes_of_every_supported_shape(encode, changes):
    value = sample(**changes)
    assert encode(value) == reference(value)
    assert encode(value, ("hash",)) == reference(value, ("hash",))
    assert encode(value, ("hash", "leaves")) == reference(value, ("hash", "leaves"))


@pytest.mark.parametrize("changes", [
    {"leaves": (WiderLeaf(z=1),)},  # JSON mode emits only the declared fields
    {"anything": Leaf(z=1.0)},
    {"anything": {1: 2}},
    {"anything": Colour.RED},
    {"anything": float("nan")},
    {"anything": 2**80},
    {"anything": {1, 2}},
])
def test_values_outside_the_plan_decline_the_complete_model(encode, changes):
    value = sample(**changes)
    assert encode(value) is None
    with active_writer(LocalWriter(lambda _: None, False, {}, encode)):
        assert model_sha256(value, ("hash",)) is None


def test_foreign_instance_state_is_declined(encode):
    assert encode(Leaf.model_construct(a="missing the others")) is None
    changed = Leaf(z=1)
    changed.__dict__["foreign"] = 1
    assert encode(changed) is None


class Scalars(Frozen):
    real: float = 1.5
    text: str = "a"
    whole: int = 3
    flag: bool = True
    either: int | float = 2.5
    switch: bool | int = 4
    optional: int | None = None
    open: Any = None
    table: dict[str, tuple[float, ...]] = {}


def test_scalars_are_admitted_only_by_their_declared_type(encode):
    # The int 1 in a float field is written as 1.0. The value cannot tell.
    assert reference(Scalars.model_construct(**{**dict(Scalars()), "real": 1})) == reference(Scalars(real=1.0))
    good = Scalars(table={"x": (1, 2.5)}, open=[1, 1.0, True, None, "x"])
    assert encode(good) == reference(good)
    for change in ({"real": 1}, {"real": True}, {"text": 1}, {"whole": 1.0}, {"whole": True}, {"flag": 1},
                   {"either": 1}, {"switch": True}, {"optional": "1"}, {"whole": None}, {"table": {"x": (1,)}}):
        assert encode(Scalars.model_construct(**{**dict(good), **change})) is None, change


def test_classes_with_other_serialization_rules_have_no_plan():
    class Aliased(Frozen):
        a: int = Field(default=1, serialization_alias="b")

    class Computed(Frozen):
        a: int = 1

        @computed_field
        @property
        def b(self) -> int:
            return 2

    class Annotated_(Frozen):
        a: Annotated[int, PlainSerializer(str)] = 1

    class NestedAnnotated(Frozen):
        a: Annotated[Leaf, PlainSerializer(lambda value: "leaf")] = Leaf(z=1)

    class Extra(BaseModel):
        model_config = ConfigDict(extra="allow")

    class Hidden(Frozen):
        a: int = Field(default=1, exclude=True)

    class Listed(RootModel[tuple[int, ...]]):
        pass

    for cls in (Aliased, Computed, Annotated_, NestedAnnotated, Extra, Hidden, Listed, Custom):
        assert specification(cls) is None, cls
    assert specification(Leaf, ("unknown",)) is None

    class Holder(Frozen):
        members: tuple[Computed | Aliased | NestedAnnotated | Hidden, ...]

    module = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    value = Holder(members=(Computed(), Aliased(), NestedAnnotated(), Hidden()))
    assert ModelEncoder(module)(value) == reference(value)


def test_non_string_enum_members_decline(encode):
    class Counted(Frozen):
        number: Number = Number.ONE

    assert encode(Counted()) is None


def test_serializers_may_reenter_the_encoder_and_change_their_container(native, encode):
    seen = []

    class Reentrant(Frozen):
        @model_serializer
        def _shape(self):
            seen.append(encode(sample()))
            holder.items.clear()
            return {"inner": native.encode({"b": 1, "a": [2]}).decode()}

    class Holder(BaseModel):
        items: list[Reentrant]
        last: str = "end"

    holder = Holder(items=[Reentrant(), Reentrant()])
    assert encode(holder) == b'{"items":[{"inner":"{\\"a\\":[2],\\"b\\":1}"}],"last":"end"}'
    assert seen == [reference(sample())]
    assert encode(sample()) == reference(sample())


def test_errors_of_serializers_and_predicates_are_not_hidden(encode):
    class Broken(Frozen):
        a: int = Field(default=1, exclude_if=lambda value: 1 / 0)

    with pytest.raises(ZeroDivisionError):
        encode(Broken())
    assert encode(sample()) == reference(sample())


def test_recursion_limit_declines(encode):
    tree = Tree(name="leaf")
    for _ in range(40):
        tree = Tree(name="node", children=(tree,))
    assert encode(tree) is None


def test_invalid_specifications_are_refused(native):
    good = specification(Leaf)
    assert native.encode_model(native.model_plan(*good), Leaf(z=1)) == reference(Leaf(z=1))
    root, models, dump = good
    (size, fields), = models
    for bad in (
        (root, (), dump), (root, models, None), (root, ((size,),), dump),
        (root, ((size, fields[::-1]),), dump), (root, ((size, ((1, (), None, 0),)),), dump),
        (root, ((size, (("a", ((Leaf, 9),), None, 0),)),), dump),
    ):
        with pytest.raises((TypeError, ValueError)):
            native.model_plan(*bad)
    with pytest.raises((TypeError, ValueError)):
        native.encode_model(object(), Leaf(z=1))


def test_scope_verification_and_statistics(encode, monkeypatch):
    # The subject is the step's own scope, also when the whole suite compares every encoding.
    monkeypatch.setattr(canonical_records, "_process_writer", None)
    value = sample()
    assert model_sha256(value, ("hash",)) is None  # no scope
    stats = {}
    with active_writer(LocalWriter(lambda _: None, True, stats, encode)):
        expected = canonical_sha256(value.model_dump(mode="json", exclude={"hash"}))
        assert model_sha256(value, ("hash",)) == expected
        kept = scoped_writer.get()
    assert stats["models"] == stats["verified"] == 1
    assert kept.model(value) is None
    with active_writer(LocalWriter(lambda _: None, True, {}, lambda *_: b"{}")):
        with pytest.raises(ValueError, match="model encoding mismatch"):
            model_sha256(value, ("hash",))
    with active_writer(LocalWriter(lambda _: None, False, {})):  # an older build
        assert model_sha256(value, ("hash",)) is None


def test_released_serializer_bodies_never_decide_a_later_key_order(encode):
    """A new body can reuse the memory of the previous one, with the same key count."""
    class Fresh(Frozen):
        keys: tuple[str, ...]

        @model_serializer
        def _shape(self):
            return {"".join([key, "-" * 40]): {"".join([inner, "+" * 40]): 1 for inner in reversed(self.keys)}
                    for key in self.keys}

    class Holder(Frozen):
        members: tuple[Fresh, ...]

    rng = random.Random(7)
    for _ in range(1500):
        count = rng.randint(2, 4)
        value = Holder(members=tuple(Fresh(keys=tuple(rng.sample("abcdefgh", count))) for _ in range(6)))
        assert encode(value) == reference(value)


def test_shared_definitions_with_their_own_rules_are_not_planned():
    @dataclass(frozen=True, slots=True)
    class Computing:
        a: int

        @computed_field
        @property
        def b(self) -> int:
            return self.a + 1

    @dataclass(frozen=True, slots=True)
    class Serializing:
        a: Annotated[int, PlainSerializer(str)]

    Shouted = TypeAliasType("Shouted", Annotated[str, PlainSerializer(str.upper)])

    class Row(TypedDict):
        leaf: Annotated[Leaf, PlainSerializer(lambda value: "leaf")]

    module = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    for kind, member in ((Computing, Computing(1)), (Serializing, Serializing(1)), (Shouted, "x"),
                         (Row, {"leaf": Leaf(z=1)})):
        class Twice(Frozen):
            one: kind
            two: kind

        value = Twice(one=member, two=member)
        assert ModelEncoder(module)(value) in (None, reference(value)), kind


def test_an_overridden_dump_is_ignored_like_in_the_parent_serializer(encode):
    class Overriding(Custom):
        def model_dump(self, **_):
            return {"wrong": True}

    class Holder(Frozen):
        member: Overriding = Overriding()

    assert encode(Holder()) == reference(Holder())


def test_a_subclass_is_admitted_only_where_the_annotation_puts_it(encode):
    class Same(Frozen):
        rows: tuple[Leaf | WiderLeaf, ...]

    class Split(Frozen):
        rows: tuple[Leaf, ...] | dict[str, WiderLeaf]

    value = Same(rows=(WiderLeaf(z=1), Leaf(z=2)))
    assert encode(value) == reference(value)
    assert specification(Split) is None


def test_text_without_utf8_is_left_to_the_ordinary_serializer(encode):
    class Mapping(Frozen):
        rows: dict[str, int]

    assert encode(Mapping.model_construct(rows={"\ud800": 1})) is None
    assert encode(Leaf.model_construct(z=1.0, a="\ud800", colour=Colour.RED)) is None
    assert encode(sample()) == reference(sample())


def test_recovery_and_rally_transitions_use_exact_historical_hash_payloads(encode):
    from tests.domain.test_match_stamina import _result

    logs = _result().stamina_log.transitions
    events = {item.schema_version: item for item in logs}
    assert set(events) == {"stamina_transition.v1", "stamina_transition.v2"}
    stats = {}
    with active_writer(LocalWriter(lambda _: None, True, stats, encode)):
        for transition in events.values():
            assert transition._transition_hash(transition) == transition.transition_hash
            assert transition._content_hash(transition._hash_payload(transition)) == transition.transition_hash
    assert stats["models"] == stats["verified"] == 2


def test_production_classes_keep_their_reviewed_encoding_route():
    """A new custom serializer or dataclass below these roots needs a review here."""
    from beta_engine.domain.matches.rallies import RallyEvent
    from beta_engine.domain.matches.stamina import StaminaTransition
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    opaque, slotted = set(), set()
    for root in (GlobalSlot, CalendarNativeSportingWeek, RallyEvent, StaminaTransition):
        _, models, _ = specification(root)
        for size, fields in models:
            for _, admitted, _, _ in fields:
                for kind, how in admitted:
                    if how is None:
                        opaque.add(kind.__name__)
                    elif type(how) is int and models[how][0] is None:
                        slotted.add(kind.__name__)
    assert opaque == {"CalendarEvent", "CalendarTourEdition", "OfficialRankingRow"}
    assert slotted == {"RunCalendar"}
