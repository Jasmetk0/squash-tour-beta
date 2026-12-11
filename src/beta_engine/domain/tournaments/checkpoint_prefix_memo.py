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
json-mode values without non-finite floats (``1``/``1.0``/``true`` and
``-0.0``/``0.0`` are distinct), so equal ``T_i`` means equal ``V_i`` and an
equal canonical encoding. A model's serializer writes ``inf``/``-inf``/``nan``
as ``null`` whatever ``inf_nan_mode`` says (the model config decides), which
the canonical encoding writes as ``Infinity``/``-Infinity``/``NaN``: such texts
are NOT injective. Hence an event whose ``T_i`` contains ``null`` gets a key
only when the same serializer with ``exclude_none=True`` writes no ``null`` at
all: that serialization omits only model fields that are ``None`` and still
writes every non-finite float (in a field, list or mapping) as ``null``. Any
other event (a non-finite float, a ``None`` list item or mapping value, or a
string containing ``null``) has no key and its history is hashed in full. The key is computed from the object as it is NOW, so it depends on
neither the bytes it was decoded from nor on the object never having been
mutated, and it needs no provenance or reference to the object.

A state is recorded only right after it was computed from the actual encoded
canonical events. It never decides acceptance and is never persisted: it only
skips re-encoding a prefix whose value was already encoded in this process.
Bounded (``MAX_STATES`` small hash states, least recently used evicted).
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


def event_key(previous: bytes, event) -> bytes:
    """The key after ``event``, given the key ``previous`` of the prefix before it.

    Raises ``ValueError`` when the serializer cannot write the event or its
    text is ambiguous (a ``null`` that may stand for a non-finite float).
    """
    return _event_key(previous, event)


def _event_key(previous: bytes, event) -> bytes:
    text = to_json(event, by_alias=False, inf_nan_mode="constants")
    if b"null" in text and b"null" in to_json(event, by_alias=False, exclude_none=True):
        # A null that may stand for a non-finite float: no injective key.
        raise ValueError("event key text is ambiguous")
    digest = hashlib.sha256(previous)
    digest.update(f"{type(event).__module__}.{type(event).__qualname__}".encode())
    digest.update(b"\0")
    digest.update(text)
    return digest.digest()


def chain_keys(head: bytes, events) -> list[bytes] | None:
    """``[head, key after 1 event, ..., key after n events]``, or None.

    None when the serializer cannot write an event (for example a lone
    surrogate) or its text is ambiguous (see above); the caller then hashes
    everything in full.
    """
    keys = [head]
    try:
        for event in events:
            keys.append(_event_key(keys[-1], event))
    except ValueError:
        return None
    return keys


def longest_known(keys: list[bytes]):
    """``(count, copy of the state after count events)`` of the longest remembered prefix, else ``(0, None)``."""
    with _lock:
        for count in range(len(keys) - 1, 0, -1):
            state = _states.get(keys[count])
            if state is not None:
                _states.move_to_end(keys[count])
                return count, state.copy()
    return 0, None


def remember(keys: list[bytes], hashes) -> None:
    """Record ``hashes[i]`` (the state after ``i`` events) under ``keys[i]``.

    ``hashes[0]`` is the head state and is not recorded; ``None`` entries
    (prefix states that were resumed rather than computed) are skipped.
    """
    with _lock:
        for key, state in zip(keys[1:], hashes[1:]):
            if state is not None and key not in _states:
                _states[key] = state.copy()
        while len(_states) > MAX_STATES:
            _states.popitem(last=False)


def clear() -> None:
    with _lock:
        _states.clear()


def size() -> int:
    with _lock:
        return len(_states)
