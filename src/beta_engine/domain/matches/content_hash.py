"""Compute a freshly created event's content hash once, from its validated value.

The public event factories hash an unvalidated draft, then validate it with
that hash. The engine's typed internal factories instead validate a fresh
event, then hash the validated value. Only that fresh instance defers its
hash comparison. Persisted events are validated with their original hash.
"""

from __future__ import annotations

import hashlib
import json
from contextvars import ContextVar

from beta_engine.domain.canonical_records import current_writer
from beta_engine.domain.matches.canonical_text import model_text

_deferred: ContextVar[list | None] = ContextVar(
    "deferred_event_hash_check", default=None
)
_PLACEHOLDER_HASH = "0" * 64

# The event hash payloads are freshly serialized JSON trees. The historical
# encoder settings determine the bytes. Cycle bookkeeping adds no information
# for those trees and each event still runs its hash comparison when validated.
_EVENT_HASH_ENCODER = json.JSONEncoder(
    ensure_ascii=False, separators=(",", ":"), sort_keys=True, check_circular=False
)


def canonical_sha256(payload: dict[str, object]) -> str:
    """Hash the historical JSON representation of an event payload."""
    writer = current_writer()
    data = writer(payload) if writer is not None else None
    if data is None:
        data = _EVENT_HASH_ENCODER.encode(payload).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def model_sha256(value, exclude: tuple[str, ...]) -> str | None:
    """``canonical_sha256(value.model_dump(mode="json", exclude=set(exclude)))``, or None.

    The bytes come from the value as it is now, from the writer of the current
    step where it encodes complete models, else from ``canonical_text``. None
    sends the caller through its ordinary dump, which every value supports.
    """
    encode = getattr(current_writer(), "model", None)
    data = encode(value, exclude) if encode is not None else None
    if data is None:
        text = model_text(value, exclude)
        if text is None:
            return None
        data = text.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def create_with_input_hash(cls, values: dict, hash_field: str, compute_hash):
    """Keep the public factory's pre-validation hash contract."""
    draft = cls.model_construct(**values, **{hash_field: _PLACEHOLDER_HASH})
    return cls(**values, **{hash_field: compute_hash(draft)})


def create_with_validated_hash(cls, values: dict, hash_field: str, compute_hash):
    """``cls(**values, hash_field=compute_hash(validated))`` with one validation."""
    marker = [cls, False]
    token = _deferred.set(marker)
    try:
        draft = cls(**values, **{hash_field: _PLACEHOLDER_HASH})
    finally:
        _deferred.reset(token)
    if not marker[1]:
        raise RuntimeError(f"{cls.__name__} validator did not run")
    # This is the engine's private, newly allocated event. Its placeholder
    # already occupies an explicitly set field. Finish that one field before
    # publishing the object, without copying its dict and field set per rally,
    # timeline event and stamina transition. No caller-supplied event is edited.
    draft.__dict__[hash_field] = compute_hash(draft)
    return draft


def hash_check_deferred(instance) -> bool:
    """True once, for the outermost instance that ``create`` is validating."""
    marker = _deferred.get()
    if marker is None or marker[1] or type(instance) is not marker[0]:
        return False
    marker[1] = True
    return True
