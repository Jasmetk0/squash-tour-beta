"""[EXPERIMENT · DO NOT MERGE · PR #1991] Content-addressed immutable history segments (arm Y).

Problem (measured, Generation II phase 3): every Run step decodes, strictly
validates, proves and copies the COMPLETE sporting history again, although a
step appends only a few events. ``parse_checkpoint_json`` re-encodes every
historical event with ``json.dumps`` and runs its full pydantic validator; the
caches above it are keyed by a hash of the complete payload, so the first read
of every new live row is a full O(history) object rebuild.

Idea: strict validation is a pure function of (model class, exact input text).
This module memoizes that function for history parts whose decoded value is
PROVEN deeply immutable (``immutable_history``: frozen pydantic models without
extra/private state, tuples, scalars, enums, transitively). Identical bytes are
then decoded once per process; a new step validates only its new parts.

Safety contract
---------------
* The key is the SHA-256 of the exact text that is about to be validated,
  computed here from the caller's actual bytes. No stored digest, declared
  fingerprint, row hash or earlier proof is ever accepted as a key.
* Only values proven deeply immutable from their actual object graph are
  retained, so sharing one instance between requests, Runs, Branches and
  forks cannot leak a mutation (assignment raises; tuples have no mutators).
  A NaN anywhere disqualifies a value (NaN breaks value equality).
* Nothing here authenticates anything: owners, lineage, Saved hashes, replay,
  physical node digests and every other gate run exactly as before on the
  returned value. A hit returns the value a fresh strict validation of the
  same text would produce (validators of these models are pure functions of
  their input: no context, no I/O, no global state; see tests).
* Default off. ``BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY=1`` enables it; it
  requires the frozen history models (``BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY=1``)
  to prove anything, otherwise every part is a miss that is not retained.
* Bounded: least recently used entries are dropped beyond the character
  budget (``BETA_ENGINE_EXPERIMENT_INTERN_BUDGET`` characters of input text).
"""

from __future__ import annotations

import hashlib
import math
import os
import threading
from collections import OrderedDict
from enum import Enum

from pydantic import BaseModel

ENVIRONMENT_VARIABLE = "BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY"
BUDGET_VARIABLE = "BETA_ENGINE_EXPERIMENT_INTERN_BUDGET"
_DEFAULT_BUDGET = 512 * 1024 * 1024

COUNTERS = {"hits": 0, "misses": 0, "retained": 0, "rejected": 0, "evicted": 0,
            "hit_chars": 0, "miss_chars": 0}

_lock = threading.Lock()
_store: "OrderedDict[tuple, tuple[int, object]]" = OrderedDict()
_chars = 0


def enabled() -> bool:
    return os.environ.get(ENVIRONMENT_VARIABLE, "") == "1"


def _budget() -> int:
    try:
        return int(os.environ.get(BUDGET_VARIABLE, "") or _DEFAULT_BUDGET)
    except ValueError:
        return _DEFAULT_BUDGET


def clear() -> None:
    global _chars
    with _lock:
        _store.clear()
        _chars = 0


def _nan_free(value, seen=None) -> bool:
    """No float NaN anywhere in an (already proven immutable) value graph.

    Fail closed: a value of any kind this walk does not descend into
    explicitly disqualifies the graph.
    """
    from beta_engine.infrastructure.db.frozen_containers import FrozenDict, FrozenList
    from beta_engine.infrastructure.db.immutable_history import _DATACLASS_SHAPES

    stack, seen = [value], set() if seen is None else seen
    while stack:
        item = stack.pop()
        kind = type(item)
        if kind is float:
            if math.isnan(item):
                return False
            continue
        if kind in (str, int, bool, type(None), bytes) or isinstance(item, Enum):
            continue
        if id(item) in seen:
            continue
        seen.add(id(item))
        if isinstance(item, BaseModel):
            stack.extend(item.__dict__.values())
            if item.__pydantic_extra__:
                stack.extend(item.__pydantic_extra__.values())
        elif kind is tuple or kind is frozenset or kind is FrozenList:
            stack.extend(item)
        elif kind is FrozenDict:
            stack.extend(item.keys())
            stack.extend(item.values())
        elif _DATACLASS_SHAPES.get(kind):
            stack.extend(getattr(item, name) for name in _DATACLASS_SHAPES[kind])
        else:
            return False
    return True


def provably_immutable(value) -> bool:
    from beta_engine.infrastructure.db import immutable_history

    if not isinstance(value, BaseModel):
        return False
    return immutable_history._model_immutable(value) and _nan_free(value)


def intern_validated(model, text: str, validate):
    """``validate(text)`` memoized by (model, sha256(text)) for immutable results.

    ``validate`` must be the strict validator of ``model`` applied to exactly
    ``text`` (e.g. ``model.model_validate_json``). Mutable or NaN-carrying
    results are returned but never retained or shared.
    """
    global _chars
    data = text.encode("utf-8") if type(text) is str else bytes(text)
    key = (model, hashlib.sha256(data).digest(), len(data))
    with _lock:
        entry = _store.get(key)
        if entry is not None:
            _store.move_to_end(key)
            COUNTERS["hits"] += 1
            COUNTERS["hit_chars"] += len(data)
            return entry[1]
    value = validate(text)
    COUNTERS["misses"] += 1
    COUNTERS["miss_chars"] += len(data)
    if type(value) is not model:
        COUNTERS["rejected"] += 1
        return value
    from beta_engine.infrastructure.db.frozen_containers import seal_model
    # The fresh value is still private: replace its list/dict fields by
    # mutation-proof containers and prove the actual graph immutable and
    # NaN-free in the same fail-closed walk.
    if not seal_model(value):
        COUNTERS["rejected"] += 1
        # Never hand out a half-frozen value that is not retained: the caller
        # receives exactly what the ordinary strict validation returns.
        return validate(text)
    budget = _budget()
    if len(data) > budget:
        return value
    with _lock:
        known = _store.get(key)
        if known is not None:  # a concurrent equal decode won; both are equal
            _store.move_to_end(key)
            return known[1]
        _store[key] = (len(data), value)
        _chars += len(data)
        COUNTERS["retained"] += 1
        while _chars > budget and _store:
            _, (size, _value) = _store.popitem(last=False)
            _chars -= size
            COUNTERS["evicted"] += 1
    return value


def stats() -> dict:
    with _lock:
        return {**COUNTERS, "entries": len(_store), "chars": _chars}
