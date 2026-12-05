"""[EXPERIMENT · DO NOT MERGE · PR #1991] Structural defensive copy of decoded history.

``copy.deepcopy`` of a decoded checkpoint / Tour value is the largest repeated
cost of one native Run step (profile in the experiment report). Its generic
protocol (``__reduce_ex__``/``__deepcopy__`` dispatch through pydantic, a memo
entry and a keep-alive append for EVERY object) costs more than the copy.

``structural_copy(value, memo)`` returns a value with EXACTLY the semantics of
``copy.deepcopy(value, memo)`` for the closed set of types it handles itself:

* exact ``str``/``int``/``float``/``bool``/``None``/``bytes``/``complex`` and
  ``Enum`` members are returned as is (deepcopy treats them as atomic);
* a ``tuple`` is rebuilt from copied items and, like deepcopy, the ORIGINAL
  tuple is returned when every item copies to itself;
* ``list``/``dict`` are new containers of copied items (dict keys are copied
  like deepcopy does);
* a pydantic ``BaseModel`` whose class uses the unmodified
  ``BaseModel.__deepcopy__`` gets a new instance with a deep-copied ``__dict__``,
  deep-copied extra/private state and a shallow copy of its field set, exactly
  like that method;
* every object is recorded in ``memo`` by identity, so shared references and
  cycles keep their aliasing, and objects already in ``memo`` are reused (the
  existing hints, e.g. immutable sporting attribute tuples, keep working).

Every other object (custom ``__deepcopy__`` classes such as
``PlayerSportingRecord``, dataclasses, sets, datetimes, ...) is delegated to
``copy.deepcopy`` with the SAME memo, so the result is the deepcopy result.
Nothing is shared that deepcopy would copy: the caller's isolation (including
mutation through ``__dict__``) is unchanged. Opt-in via
``BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1``; otherwise ``deepcopy`` runs.
"""

from __future__ import annotations

import os
from copy import deepcopy
from enum import Enum

from pydantic import BaseModel

from beta_engine.infrastructure.db.frozen_containers import FrozenDict, FrozenList

ENVIRONMENT_VARIABLE = "BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY"
_ATOMIC = frozenset((str, int, float, bool, type(None), bytes, complex))
COUNTERS = {"copies": 0}
_BASE_DEEPCOPY = BaseModel.__deepcopy__
_object_setattr = object.__setattr__
_new = object.__new__
_plain_model_classes: dict[type, bool] = {}


def enabled() -> bool:
    return os.environ.get(ENVIRONMENT_VARIABLE, "") == "1"


def _plain_model(cls) -> bool:
    known = _plain_model_classes.get(cls)
    if known is None:
        known = _plain_model_classes[cls] = (
            cls.__deepcopy__ is _BASE_DEEPCOPY
            and cls.__new__ is object.__new__
        )
    return known


def structural_copy(value, memo):
    COUNTERS["copies"] += 1
    return _copy(value, memo)


def _copy(value, memo):
    kind = type(value)
    if kind in _ATOMIC:
        return value
    key = id(value)
    known = memo.get(key, memo)
    if known is not memo:
        return known
    if kind is tuple:
        items = [_copy(item, memo) for item in value]
        for original, copied in zip(value, items):
            if original is not copied:
                result = tuple(items)
                break
        else:
            result = value
        # deepcopy records a tuple only when it rebuilt it (or a recursive
        # reference created it); recording the identity result is harmless.
        memo[key] = result
        return result
    if kind is list or kind is FrozenList:  # arm Y: a copy is a private plain list
        result = []
        memo[key] = result
        append = result.append
        for item in value:
            append(_copy(item, memo))
        return result
    if kind is dict or kind is FrozenDict:  # arm Y: a copy is a private plain dict
        result = {}
        memo[key] = result
        for item_key, item in value.items():
            result[_copy(item_key, memo)] = _copy(item, memo)
        return result
    if isinstance(value, BaseModel) and _plain_model(kind):
        result = _new(kind)
        memo[key] = result
        _object_setattr(result, "__dict__", _copy(value.__dict__, memo))
        _object_setattr(result, "__pydantic_extra__", _copy(value.__pydantic_extra__, memo))
        _object_setattr(result, "__pydantic_fields_set__", set(value.__pydantic_fields_set__))
        private = getattr(value, "__pydantic_private__", None)
        if private is None:
            _object_setattr(result, "__pydantic_private__", None)
        else:
            from pydantic_core import PydanticUndefined
            _object_setattr(result, "__pydantic_private__", deepcopy(
                {k: v for k, v in private.items() if v is not PydanticUndefined}, memo))
        return result
    if isinstance(value, Enum):
        return value
    return deepcopy(value, memo)
