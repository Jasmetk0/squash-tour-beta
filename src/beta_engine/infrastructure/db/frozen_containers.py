"""[EXPERIMENT · DO NOT MERGE · PR #1991] Mutation-proof list/dict for decoded history (arm Y).

``frozen=True`` alone does not make a model deeply immutable: a ``list`` or
``dict`` field of a frozen model can still be changed in place. Arm Y freezes
such containers of a FRESHLY decoded history value (before anybody else can
see it) by replacing them with these subclasses:

* every mutating method raises ``TypeError`` (a forgotten in-place mutation of
  shared history fails loudly instead of corrupting other holders);
* they are ``list``/``dict`` subclasses, so pydantic serialization, ``json``
  encoding, canonical hashes and equality with ordinary lists/dicts are
  unchanged (the canonical bytes are identical; see tests);
* copy/deepcopy return the same object (immutable); pickling rebuilds them
  through the C constructor, never through a blocked mutator.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


def _blocked(self, *args, **kwargs):
    raise TypeError(f"{type(self).__name__} is immutable shared history")


class FrozenList(list):
    __slots__ = ()
    append = extend = insert = remove = pop = clear = sort = reverse = _blocked
    __setitem__ = __delitem__ = __iadd__ = __imul__ = _blocked

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    def __reduce__(self):
        return (FrozenList, (list(self),))


class FrozenDict(dict):
    __slots__ = ()
    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _blocked
    __ior__ = _blocked

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    def __reduce__(self):
        return (FrozenDict, (dict(self),))


_SCALARS = (str, int, float, bool, type(None), bytes)


def _freeze(value, seen):
    kind = type(value)
    if kind in _SCALARS or isinstance(value, Enum):
        return value
    if kind is list:
        return FrozenList(_freeze(item, seen) for item in value)
    if kind is dict:
        return FrozenDict({key: _freeze(item, seen) for key, item in value.items()})
    if kind is tuple:
        items = tuple(_freeze(item, seen) for item in value)
        return value if all(a is b for a, b in zip(items, value)) else items
    if isinstance(value, BaseModel):
        freeze_model(value, seen)
    return value


def freeze_model(model, seen=None):
    """Replace list/dict field values (transitively) of a FRESH, unshared model.

    Must only be applied to a value the caller has just created and not yet
    exposed: it writes the instance ``__dict__`` directly (the model may be
    frozen). Scalars, enums, tuples and nested models keep their identity.
    """
    seen = set() if seen is None else seen
    if id(model) in seen:
        return model
    seen.add(id(model))
    data = model.__dict__
    for name, item in list(data.items()):
        frozen = _freeze(item, seen)
        if frozen is not item:
            data[name] = frozen
    return model
