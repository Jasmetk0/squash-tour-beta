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
* copy/deepcopy return an ordinary private ``list``/``dict`` -- exactly the
  shape the reference decode (arm A) has -- so a defensive copy never shares
  the sealed history it was made from; pickling rebuilds them through the C
  constructor, never through a blocked mutator.
"""

from __future__ import annotations

from copy import deepcopy
from enum import Enum

from pydantic import BaseModel


def _blocked(self, *args, **kwargs):
    raise TypeError(f"{type(self).__name__} is immutable shared history")


class FrozenList(list):
    __slots__ = ()
    append = extend = insert = remove = pop = clear = sort = reverse = _blocked
    __setitem__ = __delitem__ = __iadd__ = __imul__ = _blocked

    def __copy__(self):
        return list(self)

    def __deepcopy__(self, memo):
        result = []
        memo[id(self)] = result
        result.extend(deepcopy(item, memo) for item in self)
        return result

    def __reduce__(self):
        return (FrozenList, (list(self),))


class FrozenDict(dict):
    __slots__ = ()
    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _blocked
    __ior__ = _blocked

    def __copy__(self):
        return dict(self)

    def __deepcopy__(self, memo):
        result = {}
        memo[id(self)] = result
        for key, item in self.items():
            result[deepcopy(key, memo)] = deepcopy(item, memo)
        return result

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


class _Unsealable(Exception):
    pass


def _seal(value, depth, proofs, dataclass_shape):
    """Return ``value`` with list/dict replaced by frozen containers, or raise.

    One fail-closed walk that both freezes and PROVES a fresh decoded value:
    accepted are exact scalars (finite or infinite floats; NaN rejected because
    it breaks value equality), enum members, tuples, frozensets of hashable
    immutables, frozen pydantic models without extra/private state, frozen
    slotted dataclasses (as proven by ``immutable_history``) and lists/dicts
    with string keys, which become ``FrozenList``/``FrozenDict``. Anything else
    raises ``_Unsealable``.
    """
    kind = type(value)
    if kind is str or kind is int or kind is bool or value is None or kind is bytes:
        return value
    if kind is float:
        if value != value:
            raise _Unsealable("NaN")
        return value
    if isinstance(value, Enum):
        return value
    if depth > 200:
        raise _Unsealable("depth")
    if kind is tuple:
        items = tuple(_seal(item, depth + 1, proofs, dataclass_shape) for item in value)
        return value if all(a is b for a, b in zip(items, value)) else items
    if kind is list or kind is FrozenList:
        return FrozenList(_seal(item, depth + 1, proofs, dataclass_shape) for item in value)
    if kind is dict or kind is FrozenDict:
        sealed = {}
        for key, item in value.items():
            if type(key) is not str:
                raise _Unsealable("non-string key")
            sealed[key] = _seal(item, depth + 1, proofs, dataclass_shape)
        return FrozenDict(sealed)
    if kind is frozenset:
        for item in value:
            if _seal(item, depth + 1, proofs, dataclass_shape) is not item:
                raise _Unsealable("frozenset member")
        return value
    if isinstance(value, BaseModel):
        if proofs.known(value):
            return value
        if kind.model_config.get("frozen") is not True:
            raise _Unsealable(kind.__name__)
        if value.__pydantic_extra__ or getattr(value, "__pydantic_private__", None) is not None:
            raise _Unsealable("extra/private state")
        data = value.__dict__
        for name, item in list(data.items()):
            sealed = _seal(item, depth + 1, proofs, dataclass_shape)
            if sealed is not item:
                data[name] = sealed
        proofs.add(value)
        return value
    shape = dataclass_shape(kind)
    if shape:
        for name in shape:
            item = getattr(value, name)
            if _seal(item, depth + 1, proofs, dataclass_shape) is not item:
                raise _Unsealable("container inside frozen dataclass")
        return value
    raise _Unsealable(kind.__name__)


def seal_model(model) -> bool:
    """Freeze and prove a FRESH, unshared decoded model in one walk.

    True: every reachable value is immutable (the model is safe to share).
    False: the graph holds something unprovable; it may then be partially
    frozen and must be discarded by the caller.
    """
    from beta_engine.infrastructure.db import immutable_history

    def dataclass_shape(kind):
        return immutable_history._DATACLASS_SHAPES[kind] if immutable_history._frozen_slots_dataclass(kind) else None

    if not isinstance(model, BaseModel):
        return False
    try:
        return _seal(model, 0, immutable_history.PROOFS, dataclass_shape) is model
    except (_Unsealable, RecursionError):
        return False
