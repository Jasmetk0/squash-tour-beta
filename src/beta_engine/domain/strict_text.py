"""The complete current text of a model, straight from the live values.

``to_json`` of a model writes None, NaN and infinities all as ``null``, so
equal texts would not prove equal content. This text keeps them apart. It is
written from the models themselves, without the Python dump that a canonical
text needs, and costs a third of it. It is only compared with other texts of
this form in this process, never stored or shown.

A value that its field visibly does not declare is written by the ordinary dump
instead. A few exchanges made in memory stay unseen: a ``Decimal`` in the place
of an equal float, a tuple of the wrong length, or a model with a NaN where
the field declares no model. Neither the engine nor a stored text can produce them.
"""

from functools import lru_cache

from pydantic import BaseModel
from pydantic_core import PydanticSerializationError, SchemaSerializer, to_json

_CONSTANTS = {"ser_json_inf_nan": "constants"}
_VALUES = ("cls", "default", "metadata")  # may hold anything, never a schema


class _Probe(BaseModel):
    value: float | None


def _apart(schema):
    """The same schema, in which every model writes NaN and infinities as such."""
    if isinstance(schema, dict):
        # A map of fields or choices has no type, its keys are only names.
        kept = _VALUES if isinstance(schema.get("type"), str) else ()
        found = {key: value if key in kept else _apart(value) for key, value in schema.items()}
        if found.get("type") in ("model", "dataclass", "typed-dict"):
            found["config"] = {**(found.get("config") or {}), **_CONSTANTS}
        return found
    if isinstance(schema, (list, tuple)):
        return type(schema)(_apart(item) for item in schema)
    return schema


def _serializer(cls):
    # The finished serializers of nested models would keep their own setting.
    return SchemaSerializer(_apart(cls.__pydantic_core_schema__), _CONSTANTS, _use_prebuilt=False)


@lru_cache(maxsize=1)
def _supported():
    """Whether the installed pydantic really keeps the values apart this way."""
    class Outer(BaseModel):
        inner: _Probe

    try:
        texts = {
            _serializer(Outer).to_json(Outer.model_construct(inner=_Probe.model_construct(value=value)))
            for value in (None, float("nan"), float("inf"), float("-inf"))
        }
    except TypeError:  # an older version without that argument
        return False
    return len(texts) == 4


@lru_cache(maxsize=16)
def _writer(cls):
    return _serializer(cls) if _supported() else None


def strict_text(model) -> bytes:
    """Equal bytes mean equal ``model_dump(mode="json")``, but for the exchanges above.

    Only for models without custom serializers.
    """
    writer = _writer(type(model))
    if writer is not None:
        try:
            return writer.to_json(model, by_alias=False, warnings="error")
        except PydanticSerializationError:
            pass  # a value of another type
    return to_json(model.model_dump(), inf_nan_mode="constants")
