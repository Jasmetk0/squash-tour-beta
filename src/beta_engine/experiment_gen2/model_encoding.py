"""Class plans for the compiled canonical encoding of complete frozen models.

``model_dump(mode="json")`` followed by the canonical writer builds one dict per
nested model only to read it once. For models made of ordinary fields the
canonical object is just the sorted field names with each member encoded the
same way, so the compiled writer can read the instance state directly.

A plan is derived from the classes, never from values, and lists which exact
types every field may hold. The writer declines the complete model (``None``,
the caller then dumps it) for any value outside the plan: a subclass, a foreign
model, an enum of another class, a missing or extra member, a non-finite float,
an integer above 64 bits or any type JSON mode would have to convert.

* Scalars must have a type the annotation names. JSON mode writes the int ``1``
  in a ``float`` field as ``1.0``, so an int is declined wherever ``float`` is
  also named, and a bool wherever a number is.
* A field's ``exclude_if`` predicate is called with the current value, exactly
  like the ordinary serializer does.
* A frozen slotted dataclass (the Run calendar) is read attribute by attribute.
* A model whose own schema has a custom or computed serializer, an alias, an
  always excluded or extra field, or is a root model is OPAQUE. Its bytes come from its
  ordinary ``model_dump(mode="json")``. The parent's serializer runs the same
  serializer for a member of exactly that type.
* An enum is admitted only with exact string values.

The plan does not record which arm of a union holds which class. Validated
members always fit, but ``model_construct`` could put a subclass where only its
base class belongs. A field that names that subclass elsewhere is refused.
"""

from __future__ import annotations

import dataclasses
from enum import Enum
import types
import typing

from pydantic import BaseModel, RootModel


_SCALARS = {str: 1, int: 2, float: 4, bool: 8, type(None): 16}


def _dump(value):
    # A parent's serializer never calls an override of ``model_dump``.
    return BaseModel.model_dump(value, mode="json")


def _own_nodes(node, cls, *, inside=False):
    """Core schema nodes that belong to ``cls``, not to a nested model."""
    if isinstance(node, dict):
        nested = node.get("type") == "model" and node.get("cls") is not cls
        if nested:
            # A serializer attached to this use of the model is ours. The one
            # the nested class declares itself is handled by its own plan.
            if "serialization" in node and not _declares_serializer(node["cls"]):
                yield node
            return
        yield node
        for key, child in node.items():
            # Definitions hold other classes; a reference to one is a plain node.
            if key not in ("definitions", "cls", "metadata"):
                yield from _own_nodes(child, cls)
    elif isinstance(node, (list, tuple)):
        for child in node:
            yield from _own_nodes(child, cls)


def _declares_serializer(cls):
    decorators = cls.__pydantic_decorators__
    return bool(decorators.model_serializers or decorators.field_serializers or cls.model_computed_fields)


def _own_schema(cls):
    schema = cls.__pydantic_core_schema__
    if schema.get("type") != "definitions":
        return schema
    # A recursive or shared class refers to its own body by name.
    target = schema["schema"]
    if target.get("type") == "definition-ref":
        return next(d for d in schema["definitions"] if d.get("ref") == target["schema_ref"])
    return target


def _shared_nodes(cls):
    """Nodes of shared definitions that are not models, e.g. a dataclass or a named type.

    Which of them ``cls`` really uses is not resolved: a custom rule in any of
    them makes the class opaque.
    """
    schema = cls.__pydantic_core_schema__
    for definition in schema["definitions"] if schema.get("type") == "definitions" else ():
        yield from _own_nodes(definition, cls)


def _plain(cls):
    """Is ``cls`` serialized as exactly its declared fields, by the default rules?"""
    if issubclass(cls, RootModel) or _declares_serializer(cls):
        return False
    config = cls.model_config
    if config.get("extra") == "allow" or config.get("serialize_by_alias") or config.get("json_encoders"):
        return False
    if any(field.exclude is not None or field.alias is not None or field.serialization_alias is not None
           for field in cls.model_fields.values()):
        return False
    if any(_overlapping(field.annotation) for field in cls.model_fields.values()):
        return False
    return not any("serialization" in node or node.get("computed_fields")
                   for nodes in (_own_nodes(_own_schema(cls), cls), _shared_nodes(cls)) for node in nodes)


def _positions(annotation):
    """The models each position of an annotation may hold: ``tuple[A | B] | C`` is {C}, {A, B}."""
    here, inner, pending = set(), [], [annotation]
    while pending:
        item = pending.pop()
        origin = typing.get_origin(item)
        if isinstance(item, getattr(typing, "TypeAliasType", ())):
            pending.append(item.__value__)
        elif origin is typing.Annotated:
            pending.append(typing.get_args(item)[0])
        elif origin in (typing.Union, types.UnionType):
            pending.extend(typing.get_args(item))
        elif isinstance(item, type) and issubclass(item, BaseModel):
            here.add(item)
        elif origin is not typing.Literal:
            for argument in typing.get_args(item):
                inner += _positions(argument)
    return [here, *inner]


def _overlapping(annotation):
    """May a class belong to one position while only its base class belongs to another?"""
    positions = _positions(annotation)
    known = set().union(*positions)
    return any(sub is not base and issubclass(sub, base) and base in position and sub not in position
               for position in positions for base in position for sub in known)


def _slotted(cls):
    """A plain ``@dataclass(frozen=True, slots=True)`` without per-field settings."""
    return (dataclasses.is_dataclass(cls) and "__slots__" in vars(cls)
            and cls.__bases__ == (object,) and cls.__dataclass_params__.frozen
            and not hasattr(cls, "__pydantic_config__")
            and not any(type(member).__module__.startswith("pydantic") for member in vars(cls).values())
            and not any(map(_annotated, typing.get_type_hints(cls, include_extras=True).values()))
            and all(field.init and not field.metadata for field in dataclasses.fields(cls)))


def _annotated(annotation):
    """Does an annotation carry metadata, which may change how it is written?"""
    if isinstance(annotation, getattr(typing, "TypeAliasType", ())):
        return _annotated(annotation.__value__)
    return (typing.get_origin(annotation) is typing.Annotated
            or any(map(_annotated, typing.get_args(annotation))))


def _mentioned(annotation, found):
    """Every model, dataclass and enum written anywhere in an annotation."""
    if isinstance(annotation, type) and (issubclass(annotation, (BaseModel, Enum))
                                         or dataclasses.is_dataclass(annotation)):
        found[annotation] = None
    elif isinstance(annotation, Enum):  # Literal[SomeEnum.MEMBER]
        found[type(annotation)] = None
    elif isinstance(annotation, getattr(typing, "TypeAliasType", ())):
        _mentioned(annotation.__value__, found)
    for argument in typing.get_args(annotation):
        _mentioned(argument, found)
    return found


def _named(annotation):
    """Every scalar type, and ``Any``, written anywhere in an annotation."""
    if annotation is None:
        return {type(None)}
    if annotation in (typing.Any, object):
        return {typing.Any}
    if isinstance(annotation, getattr(typing, "TypeAliasType", ())):
        return _named(annotation.__value__)
    arguments = typing.get_args(annotation)
    if typing.get_origin(annotation) is typing.Literal:
        return {type(argument) for argument in arguments}
    if typing.get_origin(annotation) is typing.Annotated:
        arguments = arguments[:1]  # the rest is metadata, not a type
    found = {annotation} if isinstance(annotation, type) and annotation in _SCALARS else set()
    return found.union(*map(_named, arguments))


def _scalars(annotation):
    """Bit set of the exact scalar types this field writes the way ``Any`` would."""
    named = _named(annotation)
    allowed = set(_SCALARS) if typing.Any in named else named & set(_SCALARS)
    if float in named:
        allowed.discard(int)
    if named & {int, float}:
        allowed.discard(bool)
    return sum(_SCALARS[kind] for kind in allowed)


class _Builder:
    def __init__(self):
        self.index, self.models = {}, []

    def _admit(self, cls):
        if issubclass(cls, Enum):
            values = {member: member.value for member in cls}
            return (cls, values) if all(type(value) is str for value in values.values()) else None
        if dataclasses.is_dataclass(cls):
            return (cls, self._add_slotted(cls)) if _slotted(cls) else None
        return (cls, self.add(cls)) if _plain(cls) else (cls, None)

    def _admitted(self, annotation):
        rows = (self._admit(found) for found in _mentioned(annotation, {}))
        return tuple(row for row in rows if row is not None)

    def _fields(self, cls, exclude):
        for name in sorted(set(cls.model_fields) - set(exclude)):
            field = cls.model_fields[name]
            yield (name, self._admitted(field.annotation), getattr(field, "exclude_if", None),
                   _scalars(field.annotation))

    def _add_slotted(self, cls):
        key = (cls, None)
        if key not in self.index:
            self.index[key] = len(self.models)
            self.models.append(None)
            hints = typing.get_type_hints(cls)
            self.models[self.index[key]] = (None, tuple(
                (name, self._admitted(hints[name]), None, _scalars(hints[name]))
                for name in sorted(field.name for field in dataclasses.fields(cls))
            ))
        return self.index[key]

    def add(self, cls, exclude=()):
        """Plan index of ``cls``. Reserved first, because a class can contain itself."""
        key = (cls, exclude)
        if key not in self.index:
            self.index[key] = len(self.models)
            self.models.append(None)
            self.models[self.index[key]] = (len(cls.model_fields), tuple(self._fields(cls, exclude)))
        return self.index[key]


def specification(cls, exclude=()):
    """Input of ``_g2_canonical.model_plan`` for one root class, or None."""
    if not set(exclude) <= set(cls.model_fields) or not _plain(cls):
        return None
    builder = _Builder()
    builder.add(cls, exclude)
    return cls, tuple(builder.models), _dump


class ModelEncoder:
    """Compiled plans are shared by the process. They depend on classes only."""

    _plans: typing.ClassVar[dict] = {}

    def __init__(self, module):
        self.module = module

    def __call__(self, value, exclude=()):
        key = (type(value), exclude)
        try:
            plan = self._plans[key]
        except KeyError:
            # An object with its own ``model_dump`` is dumped by its own method.
            ordinary = getattr(key[0], "model_dump", None) is BaseModel.model_dump
            spec = specification(*key) if ordinary else None
            plan = self._plans[key] = None if spec is None else self.module.model_plan(*spec)
        return None if plan is None else self.module.encode_model(plan, value)
