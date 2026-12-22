"""Value reuse limited to one private inspection week or one L5 slot command."""

import hashlib
from contextlib import contextmanager
from contextvars import ContextVar

from pydantic import BaseModel
from pydantic_core import to_json

from beta_engine.domain.canonical_records import (
    _no_custom_serialization,
    canonical_bytes,
)

_inputs = ContextVar("closed_inspection_inputs", default=None)


@contextmanager
def inspection_inputs(*, match_guard_budget=None, closed_groups=False):
    cache = {"active": True}
    if match_guard_budget is not None:
        cache["remaining"] = match_guard_budget
    if closed_groups:
        cache.update(group_bytes={}, group_remaining=32 * 1024 * 1024)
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


@contextmanager
def saved_load_inputs(*, draws=128):
    """The same reuse for one Saved load, which meets every Draw of its window.

    Keeps up to ``draws`` distinct Draw plans and feeder sources, no Match guards.
    """
    with inspection_inputs(match_guard_budget=0):
        _inputs.get().update(plan_limit=draws, feeder_limit=draws)
        yield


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
    if len(cache) < cache.get("plan_limit", 16):
        cache[key] = (plan, _snapshot(plan) if isinstance(plan, BaseModel) else None)
    return plan


def verified_feeder_source(source_text, expected_fingerprint, build):
    """Reuse only private source facts derived from the exact serialized Draw.

    Every enclosing feeder validation still compares its own topology and
    calendar, and all actual-match checks still run. A mutated nested source
    changes the complete JSON key; a changed claimed digest misses too.
    Never retain the caller's mutable source model, or any result outside
    this existing, disposable inspection/command scope.
    """
    cache = _current()
    if cache is None:
        return build()
    entries = cache.setdefault("feeder_sources", {})
    key = (source_text, expected_fingerprint)
    if key in entries:
        return entries[key]
    facts = build()
    # UTF-8 needs at most four bytes per character. Bound the exact input
    # keys conservatively and the number of derived private topologies.
    size = 4 * (len(source_text) + len(expected_fingerprint))
    remaining = cache.get("feeder_source_key_budget", 4 * 1024 * 1024)
    if len(entries) < cache.get("feeder_limit", 8) and size <= remaining:
        entries[key] = facts
        cache["feeder_source_key_budget"] = remaining - size
    return facts


def _dump_guard(record, data):
    """Bind the guard to the very dump used for the canonical digest.

    The closed reader owns these parsed records. Capturing their JSON-mode
    tree avoids walking the rally, stamina and timeline models a second
    time. Every reuse still snapshots the current nested model independently.
    """
    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
    )

    if (type(record) is CalendarContinuationMatch
            and not type(record).model_config.get("serialize_by_alias")
            and _no_custom_serialization(type(record))):
        return to_json(data, by_alias=False, inf_nan_mode="constants")
    return _snapshot(record)


def group_match_digest(record):
    """Remember canonical played rows only while projecting this closed week."""
    cache = _current()
    if cache is None or "group_bytes" not in cache:
        return None
    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
    )

    if type(record) is not CalendarContinuationMatch:
        return None  # Walkovers and other schemas keep their own fingerprint.
    verified = match_digest(record)
    if verified is not None:
        return verified
    data = record.model_dump(mode="json")
    raw = canonical_bytes(data)
    if len(raw) <= cache["group_remaining"]:
        guard = _dump_guard(record, data)
        size = len(raw) + len(guard)
        if size <= cache["group_remaining"]:
            cache["group_remaining"] -= size
            cache["group_bytes"][id(record)] = (record, guard, raw)
    return hashlib.sha256(raw).hexdigest()


def group_tournament_digest(event):
    """Same ordered match array as the whole model dump, never a proof by ID."""
    cache = _current()
    if cache is None or "group_bytes" not in cache:
        return None
    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
    )

    field = type(event).model_fields["matches"]
    if (
        field.annotation != tuple[CalendarContinuationMatch, ...]
        or field.exclude is not None
        or field.exclude_if is not None
        or not _no_custom_serialization(type(event))
        or not _no_custom_serialization(CalendarContinuationMatch)
        or any(type(row) is not CalendarContinuationMatch for row in event.matches)
    ):
        return None

    def write(digest):
        for index, row in enumerate(event.matches):
            if index:
                digest.update(b",")
            saved = cache["group_bytes"].pop(id(row), None)
            if saved is not None and saved[0] is row:
                if _snapshot(row) != saved[1]:
                    raise ValueError("Match changed during group verification")
                digest.update(saved[2])
            else:
                digest.update(canonical_bytes(row.model_dump(mode="json")))

    return _stream_event(event, write)


def _hash_matches(digest, records, remaining):
    """Stream canonical array bytes. Keep exact mutation guards for the award builder."""
    verified = {}
    for index, row in enumerate(records):
        if index:
            digest.update(b",")
        data = row.model_dump(mode="json")
        raw = canonical_bytes(data)
        digest.update(raw)
        # A miss leaves the award builder's ordinary full fingerprint path.
        if remaining is None or remaining > 0:
            guard = _dump_guard(row, data)
            if remaining is not None:
                if len(guard) > remaining:
                    continue
                remaining -= len(guard)
            verified[id(row)] = (row, guard, hashlib.sha256(raw).hexdigest())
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
    remaining = cache.get("remaining")
    verified = {}

    def write(digest):
        nonlocal verified, remaining
        verified, remaining = _hash_matches(digest, event.matches, remaining)

    result = _stream_event(event, write)
    cache.setdefault("matches", {}).update(verified)
    if remaining is not None:
        cache["remaining"] = remaining
    return result


def _stream_event(event, write_matches):
    data = event.model_dump(mode="json", exclude={"matches"})
    digest = hashlib.sha256(b"{")
    for index, key in enumerate(sorted(data.keys() | {"matches"})):
        if index:
            digest.update(b",")
        digest.update(canonical_bytes(key) + b":")
        if key == "matches":
            digest.update(b"[")
            write_matches(digest)
            digest.update(b"]")
        else:
            digest.update(canonical_bytes(data[key]))
    digest.update(b"}")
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
