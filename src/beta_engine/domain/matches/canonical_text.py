"""Write the canonical JSON of a complete typed record directly.

An event hash covers ``json.dumps(event.model_dump(mode="json", exclude=...),
sort_keys=True, separators=(",", ":"), ensure_ascii=False)``. The dump builds a
tree of dicts only so that the encoder can sort and walk it again. The members,
their order and their types are already known from the class, so this module
compiles one function per class that writes the same text at once.

The ordinary encoding stays the definition. A function writes a value only when
its exact type is the declared one, every float is finite, every nested record is
exactly the declared class and the record holds exactly its declared fields.
Anything else gives None, and so does every class that holds, at any depth, a custom
serializer, an alias, an excluded field, a root model or itself. The caller then
encodes the ordinary dump. Nothing is remembered between calls except the compiled
functions, so the text always describes the current value.
"""

from __future__ import annotations

from enum import Enum
from json.encoder import encode_basestring
from types import NoneType, UnionType
from typing import Annotated, Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel, RootModel


class _Undeclared(Exception):
    """The current value or class needs the ordinary encoder."""


def _stop(*_unused: object) -> str:
    raise _Undeclared


def _plain_text(value: str) -> bool:
    return encode_basestring(value) == f'"{value}"'


class _Source:
    """The Python source of one class's function and the names it refers to."""

    def __init__(self) -> None:
        self.names: dict[str, object] = {"_quote": encode_basestring, "_stop": _stop}
        self.floats: list[str] = []
        self.checks: list[str] = []
        self.lines: list[str] = []
        self._count = 0

    def name(self, value: object, hint: str) -> str:
        for known, item in self.names.items():
            if item is value:
                return known
        known = self.local(hint)
        self.names[known] = value
        return known

    def local(self, hint: str) -> str:
        self._count += 1
        return f"_{hint}{self._count}"


def _choices(annotation: Any) -> tuple[Any, ...]:
    """The alternatives of a field, with ``Annotated`` and ``Literal`` resolved to types."""
    origin = get_origin(annotation)
    if origin is Annotated:
        return _choices(get_args(annotation)[0])
    if origin in (Union, UnionType):
        return tuple(
            dict.fromkeys(x for item in get_args(annotation) for x in _choices(item))
        )
    if origin is Literal:
        return tuple(dict.fromkeys(type(item) for item in get_args(annotation)))
    return (annotation,)


def _is(kind: Any, parent: type) -> bool:
    return isinstance(kind, type) and issubclass(kind, parent)


def _scalar(source: _Source, kind: Any, value: str) -> str:
    """An expression inside an f-string for one non-optional value of a declared type."""
    if kind is float:
        source.floats.append(value)
        return f"{{{value}!r}}"
    if kind is str:
        # ``encode_basestring`` accepts subclasses, whose dump could differ.
        source.checks.append(f"type({value}) is str")
        return f"{{_quote({value})}}"
    if kind is int:
        source.checks.append(f"type({value}) is int")
        return f"{{{value}!r}}"
    if kind is bool:
        # ``is`` accepts only the two singletons, so no separate type check.
        return (
            f"{{'true' if {value} is True else 'false' if {value} is False "
            "else _stop()}"
        )
    if _is(kind, Enum) and _is(kind, str):
        if not all(
            type(item.value) is str and _plain_text(item.value) for item in kind
        ):
            raise _Undeclared
        source.checks.append(f"type({value}) is {source.name(kind, 'enum')}")
        return f'"{{{value}._value_}}"'
    if _is(kind, BaseModel):
        return _record(source, kind, value)
    raise _Undeclared


def _record(
    source: _Source, cls: type[BaseModel], value: str, exclude: tuple[str, ...] = ()
) -> str:
    """The members of one nested record, read and checked in the same function."""
    _check_class(cls)
    fields = cls.model_fields
    held = source.local("record")
    source.lines += [
        f"if type({value}) is not {source.name(cls, 'class')}:",
        "    _stop()",
        f"{held} = {value}.__dict__",
        f"if len({held}) != {len(fields)}:",
        "    _stop()",
    ]
    members = []
    for name in sorted(set(fields) - set(exclude)):
        item = source.local("x")
        source.lines.append(f"{item} = {held}[{name!r}]")
        members.append(
            f'"{name}":{_expression(source, fields[name].annotation, item, name)}'
        )
    return "{{" + ",".join(members) + "}}"


def _nested(source: _Source, kind: Any, hint: str) -> str:
    """The name of a function that writes one value of its own."""
    if _is(kind, BaseModel):
        return source.name(_writer(kind), hint)
    inner = _Source()
    return source.name(_function(inner, _expression(inner, kind, "v", hint)), hint)


def _sequence(source: _Source, kind: Any, value: str, hint: str) -> str:
    items = get_args(kind)
    if len(items) == 2 and items[1] is Ellipsis:
        source.checks.append(f"type({value}) is tuple")
        try:
            write = _nested(source, items[0], hint)
        except _Undeclared:
            # A member type without a function, but an empty tuple needs none.
            return f"{{'[]' if not {value} else _stop()}}"
        return f"[{{','.join([{write}(x) for x in {value}]) if {value} else ''}}]"
    source.lines += [
        f"if type({value}) is not tuple or len({value}) != {len(items)}:",
        "    _stop()",
    ]
    parts = []
    for index, item in enumerate(items):
        member = source.local("item")
        source.lines.append(f"{member} = {value}[{index}]")
        parts.append(_expression(source, item, member, hint))
    return "[" + ",".join(parts) + "]"


def _expression(source: _Source, annotation: Any, value: str, hint: str) -> str:
    choices = _choices(annotation)
    required = tuple(item for item in choices if item is not NoneType)
    if len(required) == 1 and len(choices) == 1:
        if get_origin(required[0]) is tuple:
            return _sequence(source, required[0], value, hint)
        return _scalar(source, required[0], value)
    if len(required) == 1:
        return (
            f"{{'null' if {value} is None else "
            f"{_nested(source, required[0], hint)}({value})}}"
        )
    if NoneType in choices or not all(_is(item, BaseModel) for item in required):
        raise _Undeclared
    # Exactly one declared class can match the exact type of a union member.
    table = source.name({item: _writer(item) for item in required}, "kinds")
    return f"{{{table}.get(type({value}), _stop)({value})}}"


def _function(source: _Source, body: str):
    checks = list(dict.fromkeys(source.checks))
    if source.floats:
        checks.append(
            " is ".join(f"type({item})" for item in source.floats) + " is float"
        )
        # Zero for finite numbers, NaN as soon as one of them is infinite or NaN.
        checks.append("(" + " + ".join(source.floats) + ") * 0.0 == 0.0")
    lines = ["def write(v):", *(f"    {line}" for line in source.lines)]
    if checks:
        lines += [f"    if not ({' and '.join(checks)}):", "        _stop()"]
    lines.append(f"    return f'''{body}'''")
    namespace = dict(source.names)
    exec(compile("\n".join(lines), "<canonical_text>", "exec"), namespace)  # noqa: S102
    return namespace["write"]


def _check_class(cls: type[BaseModel]) -> None:
    decorators = cls.__pydantic_decorators__
    if (
        issubclass(cls, RootModel)
        or cls.model_dump is not BaseModel.model_dump
        or cls.model_config.get("json_encoders")
        or cls.model_config.get("serialize_by_alias")
        or decorators.field_serializers
        or decorators.model_serializers
        or decorators.computed_fields
        or cls.model_config.get("extra") == "allow"
        or cls.model_config.get("use_enum_values")
        or cls.model_config.get("ser_json_inf_nan")
    ):
        raise _Undeclared
    for name, field in cls.model_fields.items():
        if (
            field.exclude
            or getattr(field, "exclude_if", None)
            or field.alias
            or field.serialization_alias
            or not name.isidentifier()
            or any("Serializer" in type(item).__name__ for item in field.metadata)
        ):
            raise _Undeclared


def _check_schema(cls: type[BaseModel]) -> None:
    """Refuse a serializer that pydantic itself knows of, wherever it was declared."""
    waiting: list[Any] = [cls.__pydantic_core_schema__]
    if not isinstance(waiting[0], dict):
        raise _Undeclared
    seen: set[int] = set()
    while waiting:
        node = waiting.pop()
        if id(node) in seen:
            continue
        seen.add(id(node))
        if isinstance(node, dict):
            if "serialization" in node:
                raise _Undeclared
            waiting.extend(node.values())
        elif isinstance(node, (list, tuple)):
            waiting.extend(node)


def _models(annotation: Any):
    if _is(annotation, BaseModel):
        yield annotation
    elif get_origin(annotation) is not Literal:
        for item in get_args(annotation):
            yield from _models(item)


def _check_nesting(cls: type[BaseModel], above: tuple[type, ...] = ()) -> None:
    if cls in above:
        raise _Undeclared
    for field in cls.model_fields.values():
        for item in _models(field.annotation):
            _check_nesting(item, (*above, cls))


def _compile(cls: type[BaseModel], exclude: tuple[str, ...]):
    source = _Source()
    return _function(source, _record(source, cls, "v", exclude))


_writers: dict[tuple[type, tuple[str, ...]], Any] = {}


def _writer(cls: type[BaseModel], exclude: tuple[str, ...] = ()):
    key = (cls, exclude)
    if key not in _writers:
        _writers[key] = _compile(cls, exclude)
    return _writers[key]


def model_text(value: BaseModel, exclude: tuple[str, ...] = ()) -> str | None:
    """The canonical JSON text of the current value, or None for the ordinary encoder."""
    key = (type(value), exclude)
    try:
        write = _writers[key]
    except KeyError:
        try:
            _check_schema(key[0])
            _check_nesting(key[0])
            write = _writer(*key)
        except _Undeclared:
            write = _writers[key] = _stop
    try:
        return write(value)
    except (_Undeclared, KeyError, TypeError, AttributeError):
        return None
