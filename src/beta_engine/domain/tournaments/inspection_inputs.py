"""Value reuse limited to private, decoded history within one inspection week."""

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib

from pydantic import BaseModel
from pydantic_core import to_json

from beta_engine.domain.canonical_records import canonical_bytes, join_object

_inputs = ContextVar("closed_inspection_inputs", default=None)


@contextmanager
def inspection_inputs():
    cache = {"active": True}
    token = _inputs.set(cache)
    try:
        yield
    finally:
        cache.clear()
        _inputs.reset(token)


def _snapshot(value):
    """Match nested content, including mutable values inside frozen models."""
    if isinstance(value, BaseModel):
        return to_json(value, by_alias=False, inf_nan_mode="constants")
    return canonical_bytes(value.model_dump(mode="json"))


def _current():
    cache = _inputs.get()
    return cache if cache and cache.get("active") else None


def verified_plan(binding, draw, build):
    cache = _current()
    if cache is None:
        return build(draw)
    # Scope owns all models. Include the complete current input, including
    # mutable nested event data, rather than a claimed digest or edition ID.
    key = (binding.model_dump_json(), draw.model_dump_json())
    if key in cache:
        plan, expected = cache[key]
        if expected is None or expected == _snapshot(plan):
            return plan
    plan = build(draw)
    if len(cache) < 16:
        cache[key] = (plan, _snapshot(plan) if isinstance(plan, BaseModel) else None)
    return plan


def tournament_digest(event):
    """Hash the ordinary projection once, checking a fresh value snapshot before reuse.

    The caller owns a freshly constructed frozen event and all decoded records
    for this single week. The second consumer is the award builder for exactly
    those same objects. Never reuse an ID or digest from a stored record.
    """
    cache = _current()
    if cache is None:
        return None
    data = event.model_dump(mode="json", exclude={"matches"})
    fields = {k: canonical_bytes(v) for k, v in data.items()}
    encoded = []
    matches = cache.setdefault("matches", {})
    for row in event.matches:
        raw = canonical_bytes(row.model_dump(mode="json"))
        encoded.append(raw)
        matches[id(row)] = (row, _snapshot(row), hashlib.sha256(raw).hexdigest())
    fields["matches"] = b"[" + b",".join(encoded) + b"]"
    return hashlib.sha256(join_object(fields)).hexdigest()


def match_digest(record):
    cache = _current()
    if cache is None:
        return None
    hit = cache.get("matches", {}).get(id(record))
    if hit is None or hit[0] is not record:
        return None
    if _snapshot(record) != hit[1]:
        raise ValueError("Match changed during tournament verification")
    return hit[2]
