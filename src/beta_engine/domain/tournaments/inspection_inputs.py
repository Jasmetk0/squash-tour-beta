"""Value reuse limited to one private inspection week or one L5 slot command."""

import hashlib
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar

from pydantic import BaseModel
from pydantic_core import to_json

from beta_engine.domain.canonical_records import (
    _no_custom_serialization,
    canonical_bytes,
)

_inputs = ContextVar("closed_inspection_inputs", default=None)


_HASHED_GUARD_BYTES = hashlib.sha256().digest_size


class TerminalDigests:
    """Canonical digests of terminal results, keyed by their complete CURRENT content.

    One played Edition is fingerprinted by its last slot, by Preview and
    Execute of its confirmation and by Preview and Execute of the next
    publication. Unlike the guards of ``inspection_inputs`` this memo may
    outlive a command, so it never holds, or trusts, an object or an identity:
    every use snapshots the whole event again and compares the SHA-256 of
    everything except the matches and of each match, in order. Any nested
    mutation, reorder, addition or removal misses and takes the ordinary full
    encoding. JSON-mode text is injective on the dumped values (see
    ``canonical_records``), so equal content has equal canonical bytes.

    It is not a validation proof: all terminal, feeder, authority and award
    checks still run. Only fixed-size digests are retained, for a bounded
    number of Editions. ``verify`` recomputes every hit in full.
    """

    def __init__(self, *, limit=128, verify=False):
        self.limit = limit
        self.verify = verify
        self.hits = self.misses = 0
        self._entries = OrderedDict()

    def __len__(self):
        return len(self._entries)

    def clear(self):
        self._entries.clear()

    @staticmethod
    def accepts(event):
        """Only the exact production result with ordinary generated serializers."""
        from beta_engine.domain.players.calendar_continuation_match import (
            CalendarContinuationMatch,
        )
        from beta_engine.domain.tournaments.native_canonical_knockout import (
            NativeCanonicalTournamentResult,
        )

        return (
            type(event) is NativeCanonicalTournamentResult
            and _no_custom_serialization(NativeCanonicalTournamentResult)
            and not CalendarContinuationMatch.model_config.get("serialize_by_alias")
            and _no_custom_serialization(CalendarContinuationMatch)
            and type(event.matches) is tuple
            and all(type(row) is CalendarContinuationMatch for row in event.matches)
        )

    @staticmethod
    def key(data):
        return hashlib.sha256(canonical_bytes(data)).digest()

    def find(self, key, matches):
        """``(event digest, per-match (guard, digest))`` for equal content, or None."""
        known = self._entries.get(key)
        if known is None or len(known[1]) != len(matches):
            self.misses += 1
            return None
        for row, (guard, _) in zip(matches, known[1]):
            if _hashed_snapshot(row) != guard:
                self.misses += 1
                return None
        self._entries.move_to_end(key)
        self.hits += 1
        return known

    def remember(self, key, digest, rows):
        self._entries[key] = (digest, rows)
        self._entries.move_to_end(key)
        while len(self._entries) > self.limit:
            self._entries.popitem(last=False)


@contextmanager
def inspection_inputs(*, match_guard_budget=None, closed_groups=False, terminal_digests=None):
    cache = {"active": True}
    if terminal_digests is not None:
        cache["terminal_digests"] = terminal_digests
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


def _hashed_snapshot(value):
    return hashlib.sha256(_snapshot(value)).digest()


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
    if len(entries) < 8 and size <= remaining:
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


def _hash_matches(digest, records, remaining, hashed=None):
    """Stream canonical array bytes. Keep exact mutation guards for the award builder.

    With ``hashed`` (a list) every guard is the SHA-256 of the same snapshot
    bytes, collected for all rows, so large draws keep all their guards.
    """
    verified = {}
    for index, row in enumerate(records):
        if index:
            digest.update(b",")
        data = row.model_dump(mode="json")
        raw = canonical_bytes(data)
        digest.update(raw)
        # A miss leaves the award builder's ordinary full fingerprint path.
        if hashed is not None:
            guard = hashlib.sha256(_dump_guard(row, data)).digest()
            hashed.append((guard, hashlib.sha256(raw).hexdigest()))
        elif remaining is None or remaining > 0:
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
    memo = cache.get("terminal_digests")
    if memo is not None and memo.accepts(event):
        return _terminal_digest(event, cache, memo)
    remaining = cache.get("remaining")
    verified = {}

    def write(digest):
        nonlocal verified, remaining
        verified, remaining = _hash_matches(digest, event.matches, remaining)

    result = _stream_event(event, write)
    cache.setdefault("matches", {}).update(verified)
    cache.get("hashed_guards", set()).difference_update(verified)
    if remaining is not None:
        cache["remaining"] = remaining
    return result


def _terminal_digest(event, cache, memo):
    """``tournament_digest`` with whole-content reuse across commands."""
    data = event.model_dump(mode="json", exclude={"matches"})
    key = memo.key(data)
    known = memo.find(key, event.matches)
    if known is None or memo.verify:
        rows = []
        result = _stream_event(
            event, lambda digest: _hash_matches(digest, event.matches, None, rows), data=data)
        rows = tuple(rows)
        if known is not None and known != (result, rows):
            raise ValueError("Remembered terminal digest differs from its complete encoding")
        memo.remember(key, result, rows)
    else:
        result, rows = known
    remaining = cache.get("remaining")
    verified = {}
    for row, (guard, digest) in zip(event.matches, rows):
        if remaining is not None:
            if _HASHED_GUARD_BYTES > remaining:
                break
            remaining -= _HASHED_GUARD_BYTES
        verified[id(row)] = (row, guard, digest)
    cache.setdefault("matches", {}).update(verified)
    cache.setdefault("hashed_guards", set()).update(verified)
    if remaining is not None:
        cache["remaining"] = remaining
    return result


def _stream_event(event, write_matches, *, data=None):
    if data is None:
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
    snapshot = _hashed_snapshot if id(record) in cache.get("hashed_guards", ()) else _snapshot
    if snapshot(record) != hit[1]:
        raise ValueError("Match changed during tournament verification")
    return hit[2]
