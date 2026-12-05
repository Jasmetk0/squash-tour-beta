"""[EXPERIMENT · DO NOT MERGE · PR #1991] Shared immutable history segments.

Profile (real HTTP/SQLite global-slot Run, 57 Saved Revisions): the largest
repeated work of one Run step is not reading bytes but the defensive
``deepcopy`` of already decoded history. Every cache hit or retention of a
decoded checkpoint / Tour value copies the COMPLETE history (2.08 M copy calls
per Save, 9 M per Week Transition), i.e. O(history) per step and O(N x history)
per Run. Almost all of it is immutable historical ledger entries
(``week_events``, accepted matches, player records): frozen pydantic models
whose fields are tuples and scalars.

Opt-in alternative (``BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1``): before the
ordinary ``deepcopy`` the copy memo is seeded with every *segment* of the value
that is PROVEN deeply immutable, so the copy references the same segment
object instead of rebuilding it. Everything else is copied exactly as before.

What is shared (a "segment")
---------------------------
Only an element of a tuple-valued field of a pydantic model (a ledger entry),
never the copied root, a direct model field, or an element of a bare top-level
tuple. A segment must be proven deeply immutable from its ACTUAL current
object graph: an instance of a ``frozen=True`` pydantic model without extra or
private state whose field values are exact ``str``/``int``/``float``/``bool``/
``None``/``bytes``, ``Enum`` members, ``tuple``/``frozenset`` of immutable values
or such proven models. Lists, dicts, sets, non-frozen models and unknown types
are never shared; they and every container holding them are deep-copied.

Nothing here is an authority: no byte, hash, source, owner, lineage or replay
check is skipped or derived from it. A proof is the pure property "this exact
object graph cannot be mutated through its public API"; it is remembered per
live object identity (weak reference, so an identity is never reused while
remembered) only to avoid re-walking a segment the process already proved.
Frozen models reject attribute assignment; tuples have no mutators.

Contract change (documented, measured): a caller that bypasses ``frozen`` via
``segment.__dict__[...] = ...`` or ``object.__setattr__`` on a SHARED segment
would now affect other holders. Production code never does that (verified by
search; tests cover the root and direct-field isolation that remains).
"""

from __future__ import annotations

import os
import threading
import weakref
from enum import Enum

from pydantic import BaseModel

ENVIRONMENT_VARIABLE = "BETA_ENGINE_EXPERIMENT_SHARED_HISTORY"
_SCALARS = frozenset((str, int, float, bool, type(None), bytes))

COUNTERS: dict[str, int] = {"copies": 0, "segments_shared": 0, "segments_proved": 0,
                            "segments_rejected": 0}


def enabled() -> bool:
    return os.environ.get(ENVIRONMENT_VARIABLE, "") in ("1", "trust-diagnostic")


def _trust() -> bool:
    # DIAGNOSTIC ARM ONLY (attribution of the upper bound): share every ledger
    # element WITHOUT an immutability proof. Never a candidate configuration.
    return os.environ.get(ENVIRONMENT_VARIABLE, "") == "trust-diagnostic"


class _IdentityProofs:
    """Live objects already proven deeply immutable (weak, identity-keyed)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._refs: dict[int, weakref.ref] = {}

    def known(self, obj) -> bool:
        ref = self._refs.get(id(obj))
        return ref is not None and ref() is obj

    def add(self, obj) -> None:
        key = id(obj)

        def forget(dead, key=key, proofs=self):
            with proofs._lock:
                if proofs._refs.get(key) is dead:
                    del proofs._refs[key]

        with self._lock:
            self._refs[key] = weakref.ref(obj, forget)

    def clear(self) -> None:
        with self._lock:
            self._refs.clear()

    def __len__(self):
        return len(self._refs)


PROOFS = _IdentityProofs()
# Arm Y keeps a SEPARATE registry for copy sharing: defensive copies share
# exactly the segments arm X would share (F-frozen models of tuples/scalars),
# never values that are immutable only because arm Y sealed them (its extra
# frozen models, FrozenList/FrozenDict, frozen slotted dataclasses). Interned
# decode reuse and copy isolation are separate contracts: a caller that writes
# a private copy's nested ``__dict__`` must still not reach shared history.
COPY_PROOFS = _IdentityProofs()
_Y_ONLY_CLASSES: set | None = None


def _y_only_classes() -> set:
    global _Y_ONLY_CLASSES
    if _Y_ONLY_CLASSES is None:
        import importlib

        from beta_engine.domain.experiment_frozen_history import DEEP_FROZEN_HISTORY_MODELS
        _Y_ONLY_CLASSES = {getattr(importlib.import_module(module), name)
                           for module, names in DEEP_FROZEN_HISTORY_MODELS.items() for name in names}
    return _Y_ONLY_CLASSES


def _copy_shareable(value, depth=0) -> bool:
    """Arm-X proof used for copy sharing (also when arm Y is enabled)."""
    kind = type(value)
    if kind in _SCALARS:
        return True
    if kind is tuple or kind is frozenset:
        return all(_copy_shareable(item, depth + 1) for item in value)
    if isinstance(value, Enum):
        return True
    if not isinstance(value, BaseModel) or depth > 200:
        return False
    if COPY_PROOFS.known(value):
        return True
    if kind.model_config.get("frozen") is not True or kind in _y_only_classes():
        return False
    if value.__pydantic_extra__ or getattr(value, "__pydantic_private__", None) is not None:
        return False
    if not all(_copy_shareable(item, depth + 1) for item in value.__dict__.values()):
        return False
    COPY_PROOFS.add(value)
    return True


def _immutable(value, depth=0) -> bool:
    kind = type(value)
    if kind in _SCALARS:
        return True
    if kind is tuple or kind is frozenset:
        return all(_immutable(item, depth + 1) for item in value)
    if isinstance(value, Enum):
        return True
    if isinstance(value, BaseModel):
        return _model_immutable(value, depth)
    if _frozen_slots_dataclass(kind):
        return _dataclass_immutable(value, depth)
    frozen = _frozen_container_types()
    if kind is frozen[0]:  # FrozenList (arm Y): every mutator raises
        return all(_immutable(item, depth + 1) for item in value)
    if kind is frozen[1]:  # FrozenDict (arm Y): string keys, immutable values
        return all(type(key) is str and _immutable(item, depth + 1) for key, item in value.items())
    return False


_FROZEN_CONTAINERS = None


def _frozen_container_types():
    global _FROZEN_CONTAINERS
    if _FROZEN_CONTAINERS is None:
        from beta_engine.infrastructure.db.frozen_containers import FrozenDict, FrozenList
        _FROZEN_CONTAINERS = (FrozenList, FrozenDict)
    return _FROZEN_CONTAINERS


_DATACLASS_SHAPES: dict[type, tuple | None] = {}


def _frozen_slots_dataclass(kind) -> bool:
    """[arm Y only] A ``@dataclass(frozen=True, slots=True)`` without instance ``__dict__``.

    Such an instance has no attribute storage besides its declared slots and
    its generated ``__setattr__``/``__delattr__`` raise. Accepted only with the
    interned-history arm, so the measured arms H/X keep their exact behaviour.
    """
    shape = _DATACLASS_SHAPES.get(kind, False)
    if shape is False:
        import dataclasses

        shape = None
        params = getattr(kind, "__dataclass_params__", None)
        if (params is not None and params.frozen and "__slots__" in kind.__dict__
                and not any("__dict__" in getattr(base, "__dict__", {}) for base in kind.__mro__ if base is not object)
                and "__weakref__" not in getattr(kind, "__slots__", ())):
            shape = tuple(field.name for field in dataclasses.fields(kind))
        _DATACLASS_SHAPES[kind] = shape
    if shape is None:
        return False
    from beta_engine.infrastructure.db import history_intern
    return history_intern.enabled()


def _dataclass_immutable(value, depth) -> bool:
    if PROOFS.known(value):
        return True
    if depth > 200:
        return False
    if not all(_immutable(getattr(value, name), depth + 1) for name in _DATACLASS_SHAPES[type(value)]):
        return False
    try:
        PROOFS.add(value)
    except TypeError:  # slotted classes without __weakref__ cannot be remembered
        pass
    return True


def _model_immutable(model, depth=0) -> bool:
    if PROOFS.known(model):
        return True
    if depth > 200:
        return False
    config = type(model).model_config
    if config.get("frozen") is not True:
        return False
    if model.__pydantic_extra__ or getattr(model, "__pydantic_private__", None) is not None:
        return False
    if not all(_immutable(value, depth + 1) for value in model.__dict__.values()):
        return False
    PROOFS.add(model)
    return True


def seed_shared_segments(value, memo) -> int:
    """Seed ``memo`` (a ``deepcopy`` memo) with proven immutable segments of ``value``.

    Walks the non-shared part of the value graph only. Returns the number of
    segments that the following ``deepcopy(value, memo)`` will share.
    """
    shared = 0
    trust = _trust()
    from beta_engine.infrastructure.db import history_intern
    interned = history_intern.enabled()
    stack = [(value, False)]
    seen = set()
    while stack:
        item, in_model_tuple = stack.pop()
        if id(item) in seen:
            continue
        kind = type(item)
        if kind in _SCALARS or isinstance(item, Enum):
            continue
        seen.add(id(item))
        if isinstance(item, BaseModel):
            if in_model_tuple:
                if interned:  # arm Y: share only what arm X proves (see COPY_PROOFS)
                    known = trust or COPY_PROOFS.known(item)
                    proven = known or _copy_shareable(item)
                else:
                    known = trust or PROOFS.known(item)
                    proven = known or _model_immutable(item)
                if proven:
                    memo[id(item)] = item
                    shared += 1
                    if not known:
                        COUNTERS["segments_proved"] += 1
                    continue
                COUNTERS["segments_rejected"] += 1
            for field_value in item.__dict__.values():
                if type(field_value) is tuple:
                    seen.add(id(field_value))
                    stack.extend((element, True) for element in field_value)
                else:
                    stack.append((field_value, False))
            extra = item.__pydantic_extra__
            if extra:
                stack.extend((v, False) for v in extra.values())
        elif kind is tuple or isinstance(item, list) or kind is frozenset or kind is set:
            stack.extend((element, False) for element in item)
        elif isinstance(item, dict):
            stack.extend((element, False) for element in item.values())
    COUNTERS["copies"] += 1
    COUNTERS["segments_shared"] += shared
    return shared
