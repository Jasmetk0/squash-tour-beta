"""The compiled transfer of one model graph between two processes (see ``graph_codec.hpp``).

Pickle rebuilds every value on its own. Then the runtime merges equal values
(``compact_history``), and the collector walks all of the new objects once.
This codec sends each distinct value once and builds it once, already in the
form that ``CompactHistory`` gives an event, and outside of the collector.

Both sides derive the same class table from the annotations of the root class.
Only ordinary models take part: declared fields in their order, no private
state, no extra content and no own slots. A graph with anything else is
declined by the sender, and the caller sends it another way.
"""

import dataclasses
import hashlib
import typing
from enum import Enum

from pydantic import BaseModel

from beta_engine.experiment_gen2.compact_history import CompactHistory
from beta_engine.experiment_gen2.model_encoding import _mentioned

_SLOTS = tuple(BaseModel.__dict__[name] for name in (
    "__pydantic_fields_set__", "__pydantic_extra__", "__pydantic_private__"))


def _classes(root):
    """Every model and enum below ``root``, in one order for every process of this build."""
    found, pending = {}, [root]
    while pending:
        cls = pending.pop()
        if cls in found:
            continue
        found[cls] = None
        if issubclass(cls, BaseModel):
            for field in cls.model_fields.values():
                pending.extend(_mentioned(field.annotation, {}))
        elif dataclasses.is_dataclass(cls):
            for annotation in typing.get_type_hints(cls).values():
                pending.extend(_mentioned(annotation, {}))
    return tuple(found)


def _ordinary(cls):
    return (issubclass(cls, BaseModel) and cls.model_config.get("extra") != "allow" and not cls.__private_attributes__
            and not any(vars(base).get("__slots__") for base in cls.__mro__ if base is not BaseModel))


def _slotted(cls):
    """An ordinary dataclass whose instances hold their fields in slots and nothing else."""
    if not dataclasses.is_dataclass(cls) or cls.__dictoffset__:
        return None
    names = tuple(field.name for field in dataclasses.fields(cls))
    slots = {name for base in cls.__mro__ for name in vars(base).get("__slots__", ())}
    return names if slots == set(names) else None


def _rows(root, shape):
    """Enums with their members, models with their fields and dataclasses with their slots."""
    for cls in _classes(root):
        if issubclass(cls, Enum):
            yield cls, tuple(cls)
        elif _ordinary(cls):
            yield cls, tuple(cls.model_fields), bool(cls.model_config.get("frozen")), shape(cls)
        elif names := _slotted(cls):
            yield cls, names, None


def class_table(native, root, *, shape=lambda cls: None, named=lambda cls, names: (names, False)):
    """The native table of the classes below ``root``, and its rows."""
    rows = tuple(_rows(root, shape))
    return native.graph_table(rows, named, BaseModel, *_SLOTS), rows


class GraphCodec:
    """One direction of one connection, or None from ``graph_codec`` if it is not available."""

    def __init__(self, native, root, history=None):
        self._native = native
        shape = history.shape if isinstance(history, CompactHistory) else lambda cls: None

        # The collector cannot see into the native table, so it must not lead back to this codec.
        def named(cls, names):
            shared = history.named(cls, names) if history is not None else None
            return (names, False) if shared is None else (shared, True)

        self._table, rows = class_table(native, root, shape=shape, named=named)
        # Both sides must number the same classes, names and members.
        self.signature = hashlib.sha256(repr([
            (cls.__module__, cls.__qualname__, [str(item) for item in items], kind[:1])
            for cls, items, *kind in rows]).encode()).digest()

    def encode(self, root):
        return self._native.encode_graph(self._table, root)

    def decode(self, data):
        return self._native.decode_graph(self._table, data)


def graph_codec(root, history=None):
    try:
        from beta_engine.experiment_gen2.native_module import native_module

        _g2_canonical = native_module()
        _g2_canonical.graph_table, _g2_canonical.encode_graph, _g2_canonical.decode_graph
    except (ImportError, AttributeError):
        return None
    return GraphCodec(_g2_canonical, root, history)
