"""The strict text of a model separates every value that its canonical dump separates."""
import json

import pytest
from pydantic import BaseModel
from pydantic_core import to_json

from beta_engine.domain import strict_text as module
from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
from beta_engine.domain.strict_text import strict_text

pytestmark = pytest.mark.pr_critical
VALUES = [None, float("nan"), float("inf"), float("-inf"), 0.0, -0.0, 1.5]


class Inner(BaseModel, frozen=True):
    points: tuple[float | None, ...]
    by_name: dict[str, float | None]


class Outer(BaseModel, frozen=True):
    inner: Inner
    many: tuple[Inner, ...]
    value: float | None


def outer(value, where):
    def inner(name):
        return Inner.model_construct(points=(value if where == name else 1.0,),
                                     by_name={"č": value if where == name + "-dict" else 1.0})

    return Outer.model_construct(inner=inner("inner"), many=(inner("many"),), value=value if where == "own" else 1.0)


@pytest.fixture(params=["direct", "older pydantic"])
def form(request, monkeypatch):
    module._writer.cache_clear()
    if request.param == "older pydantic":
        monkeypatch.setattr(module, "_supported", lambda: False)
    yield request.param
    module._writer.cache_clear()


@pytest.mark.parametrize("where", ["own", "inner", "inner-dict", "many", "many-dict"])
def test_values_that_ordinary_json_merges_stay_apart(where, form):
    models = [outer(value, where) for value in VALUES]
    assert len({strict_text(model) for model in models}) == len(VALUES)
    assert len({canonical_bytes(model.model_dump(mode="json")) for model in models}) == len(VALUES)


def test_the_text_is_the_ordinary_dump_and_is_written_again_every_time(form):
    model = outer(2.5, "many")
    text = strict_text(model)
    assert json.loads(text) == model.model_dump(mode="json")
    assert strict_text(model.model_copy(deep=True)) == text
    model.inner.by_name["č"] = 3.0
    assert strict_text(model) != text


class Named(BaseModel, frozen=True):
    metadata: Inner
    default: Inner


def test_field_names_that_schemas_use_themselves_are_ordinary_names(form):
    def named(value, where):
        return Named.model_construct(**{name: Inner.model_construct(points=(value if name == where else 1.0,),
                                                                   by_name={}) for name in ("metadata", "default")})

    for where in ("metadata", "default"):
        assert len({strict_text(named(value, where)) for value in VALUES}) == len(VALUES)


@pytest.mark.filterwarnings("ignore:Pydantic serializer warnings")
@pytest.mark.parametrize("value", ["1.0", (1.0,), {"a": float("nan")}, Inner.model_construct(points=(), by_name={})])
def test_a_value_of_another_type_is_written_by_the_ordinary_dump(value, form):
    model = outer(value, "many")
    assert strict_text(model) == to_json(model.model_dump(), inf_nan_mode="constants")
    assert strict_text(model) != strict_text(outer(1.0, "many"))


def _models(schema, found):
    """Walk everything that is not a class, also under names the module leaves alone."""
    if isinstance(schema, dict):
        if schema.get("type") in ("model", "dataclass", "typed-dict"):
            found.append(schema)
        for key, value in schema.items():
            if key != "cls":
                _models(value, found)
    elif isinstance(schema, (list, tuple)):
        for item in schema:
            _models(item, found)
    return found


def test_every_model_inside_a_match_gets_the_setting():
    original = _models(CalendarContinuationMatch.__pydantic_core_schema__, [])
    changed = _models(module._apart(CalendarContinuationMatch.__pydantic_core_schema__), [])
    assert len(original) == len(changed) > 5
    assert all(item["config"]["ser_json_inf_nan"] == "constants" for item in changed)
    # The schema of the class itself is left as it was.
    assert not any("ser_json_inf_nan" in (item.get("config") or {}) for item in original)


def test_the_installed_pydantic_offers_the_direct_form():
    assert module._supported()
