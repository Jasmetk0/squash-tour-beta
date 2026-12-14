"""Value reuse limited to private, decoded history within one inspection week."""

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib

from beta_engine.domain.canonical_records import canonical_bytes, join_object

_inputs = ContextVar("closed_inspection_inputs", default=None)


@contextmanager
def inspection_inputs():
    cache = {}
    token = _inputs.set(cache)
    try:
        yield
    finally:
        cache.clear()
        _inputs.reset(token)


def verified_plan(binding, draw, build):
    cache = _inputs.get()
    if cache is None:
        return build(draw)
    # Scope owns all models. Include the complete current input, including
    # mutable nested event data, rather than a claimed digest or edition ID.
    key = (binding.model_dump_json(), draw.model_dump_json())
    if key in cache:
        return cache[key]
    plan = build(draw)
    if len(cache) < 16:
        cache[key] = plan
    return plan


def tournament_digest(event):
    """Hash the ordinary projection once, retaining only individual match digests.

    The caller owns a freshly constructed frozen event and all decoded records
    for this single week. The second consumer is the award builder for exactly
    those same objects. Never reuse an ID or digest from a stored record.
    """
    cache = _inputs.get()
    if cache is None:
        return None
    data = event.model_dump(mode="json", exclude={"matches"})
    fields = {k: canonical_bytes(v) for k, v in data.items()}
    encoded = []
    matches = cache.setdefault("matches", {})
    for row in event.matches:
        raw = canonical_bytes(row.model_dump(mode="json"))
        encoded.append(raw)
        matches[id(row)] = (row, hashlib.sha256(raw).hexdigest())
    fields["matches"] = b"[" + b",".join(encoded) + b"]"
    return hashlib.sha256(join_object(fields)).hexdigest()


def match_digest(record):
    cache = _inputs.get()
    if cache is None:
        return None
    hit = cache.get("matches", {}).get(id(record))
    return hit[1] if hit is not None and hit[0] is record else None
