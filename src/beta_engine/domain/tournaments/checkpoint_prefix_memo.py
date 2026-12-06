"""Canonical prefix-hash states of v13 checkpoint histories, addressed by VALUE.

``calendar_global_slots._incremental_checkpoint_fingerprint`` hashes the
canonical JSON ``{head}e1,e2,...,en{suffix}``, where ``head`` is the exact
canonical text before the event list (``{"branch_id":...,"competition_root":
...,"events":[``) and each ``ei`` is ``json.dumps(event.model_dump(mode=
"json"), sort_keys=True, ...)``. Encoding the events is most of the cost of a
fingerprint (about 4 s for the W16 1,040-player history). The same history is
fingerprinted again by later operations (the Saved HEAD on every Inspect, the
live checkpoint after each command), so this module remembers the SHA-256
state after each event prefix.

Key
---
``keys[0] = sha256("v13-head\\0" + head bytes)``: the exact canonical head
text, so Run/Branch identity and the root are bound byte-for-byte (no ad hoc
encoding of identifiers). ``keys[i] = sha256(keys[i-1] + type + "\\0" + T_i)``
where ``T_i`` is the JSON text Pydantic's serializer writes for the CURRENT
value of event ``i`` (``by_alias=False``, NaN/Infinity as constants).

Why equal keys give the equal canonical prefix
----------------------------------------------
``model_dump(mode="json")`` and ``to_json`` run the same json-mode serializer:
``T_i`` is the JSON text of exactly the value ``V_i`` that the canonical
encoding sorts and dumps (verified byte-for-byte on real checkpoints by
``tests/api/test_checkpoint_decode_cpu_reuse.py``). JSON text is injective on
json-mode values (``1``/``1.0``/``true``, ``-0.0``/``0.0`` and ``NaN``/``null``
are distinct), so equal ``T_i`` means equal ``V_i`` and an equal canonical
encoding. The key is computed from the object as it is NOW, so it depends on
neither the bytes it was decoded from nor on the object never having been
mutated, and it needs no provenance or reference to the object.

Value-hash (auxiliary) states
-----------------------------
Inside a replay scope that collects comparison value hashes
(``collect_checkpoint_value_hashes``), each prefix also has a second state:
the SHA-256 of ``to_json(json.loads(head))`` followed by
``to_json(json.loads(e_i))``. Its head is a pure function of the canonical head
text and each of its contributions a pure function of ``V_i``, so it is keyed
by the same ``keys[i]`` and stored beside the canonical state. A prefix stored
without it (computed outside such a scope) never resumes a collecting chain.

A state is recorded only right after it was computed from the actual encoded
canonical events. It never decides acceptance and is never persisted: it only
skips re-encoding a prefix whose value was already encoded in this process.
Bounded (``MAX_STATES`` entries of at most two small hash states, least
recently used evicted).
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict

from pydantic_core import to_json

MAX_STATES = 1024

_states: OrderedDict = OrderedDict()
_lock = threading.Lock()


def head_key(prefix: bytes) -> bytes:
    """Key of the exact canonical head text (everything before the first event)."""
    return hashlib.sha256(b"v13-head\0" + prefix).digest()


def _event_key(previous: bytes, event) -> bytes:
    digest = hashlib.sha256(previous)
    digest.update(f"{type(event).__module__}.{type(event).__qualname__}".encode())
    digest.update(b"\0")
    digest.update(to_json(event, by_alias=False, inf_nan_mode="constants"))
    return digest.digest()


def chain_keys(head: bytes, events) -> list[bytes] | None:
    """``[head, key after 1 event, ..., key after n events]``, or None.

    None when the serializer cannot write an event (for example a lone
    surrogate); the caller then hashes everything in full.
    """
    keys = [head]
    try:
        for event in events:
            keys.append(_event_key(keys[-1], event))
    except ValueError:
        return None
    return keys


def longest_known(keys: list[bytes], *, auxiliary: bool = False):
    """``(count, state, value-hash state)`` of the longest remembered prefix.

    Copies of the states after ``count`` events; ``(0, None, None)`` when no
    prefix is known. With ``auxiliary`` only a prefix that also has its
    value-hash state qualifies; otherwise that state is returned as None.
    """
    with _lock:
        for count in range(len(keys) - 1, 0, -1):
            known = _states.get(keys[count])
            if known is None or auxiliary and known[1] is None:
                continue
            _states.move_to_end(keys[count])
            return count, known[0].copy(), known[1].copy() if auxiliary else None
    return 0, None, None


def remember(keys: list[bytes], hashes, auxiliary=None) -> None:
    """Record ``hashes[i]`` (the state after ``i`` events) under ``keys[i]``.

    ``auxiliary``, when given, is the value-hash chain aligned with ``hashes``
    (same length; see the module notes). ``hashes[0]`` is the head state and is
    not recorded; ``None`` entries (prefix states that were resumed rather than
    computed) are skipped. A known prefix gains a missing value-hash state.
    """
    if auxiliary is not None and len(auxiliary) != len(hashes):
        auxiliary = None
    pairs = zip(keys[1:], hashes[1:], auxiliary[1:] if auxiliary is not None else [None] * (len(hashes) - 1))
    with _lock:
        for key, state, value_state in pairs:
            if state is None:
                continue
            known = _states.get(key)
            if known is None:
                _states[key] = (state.copy(), value_state.copy() if value_state is not None else None)
            elif known[1] is None and value_state is not None:
                _states[key] = (known[0], value_state.copy())
        while len(_states) > MAX_STATES:
            _states.popitem(last=False)


def clear() -> None:
    with _lock:
        _states.clear()


def size() -> int:
    with _lock:
        return len(_states)
