"""Value reuse limited to one private inspection week or one L5 slot command."""

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib

from pydantic import BaseModel
from pydantic_core import to_json

from beta_engine.domain.canonical_records import canonical_bytes

_inputs = ContextVar("closed_inspection_inputs", default=None)


@contextmanager
def inspection_inputs(*, match_guard_budget=None):
    cache = {"active": True}
    if match_guard_budget is not None:
        cache["remaining"] = match_guard_budget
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


def _hash_matches(digest, records, remaining):
    """Stream canonical array bytes. Keep exact mutation guards for the award builder."""
    verified = {}
    digest.update(b"[")
    for index, row in enumerate(records):
        if index:
            digest.update(b",")
        raw = canonical_bytes(row.model_dump(mode="json"))
        digest.update(raw)
        # A miss leaves the award builder's ordinary full fingerprint path.
        if remaining is None or remaining > 0:
            guard = _snapshot(row)
            if remaining is not None:
                if len(guard) > remaining:
                    continue
                remaining -= len(guard)
            verified[id(row)] = (row, guard, hashlib.sha256(raw).hexdigest())
    digest.update(b"]")
    return verified, remaining


def tournament_digest(event):
    """Stream the same sorted JSON as canonical_hash without joining an entire draw.

    Only make the per-match digests visible after the complete event has been
    encoded. They belong to this private scope and every reuse
    still checks the current nested value against the exact captured bytes.
    """
    cache = _current()
    if cache is None:
        return None
    data = event.model_dump(mode="json", exclude={"matches"})
    verified = {}
    remaining = cache.get("remaining")
    digest = hashlib.sha256(b"{")
    for index, key in enumerate(sorted(data.keys() | {"matches"})):
        if index:
            digest.update(b",")
        digest.update(canonical_bytes(key) + b":")
        if key == "matches":
            verified, remaining = _hash_matches(digest, event.matches, remaining)
        else:
            digest.update(canonical_bytes(data[key]))
    digest.update(b"}")
    cache.setdefault("matches", {}).update(verified)
    if remaining is not None:
        cache["remaining"] = remaining
    return digest.hexdigest()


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
