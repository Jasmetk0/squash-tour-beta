"""Bounded evidence from the effect calculation of one serial L5 command.

The simulator and effect validators remain authoritative. Reuse touches only
the two canonical JSON encodings of the resulting GlobalSlot. The ordinary
serializer handles unobserved, partial, altered or incompatible events.
"""

from __future__ import annotations

import hashlib
from typing import NamedTuple

from pydantic_core import to_json

from beta_engine.domain.canonical_records import canonical_bytes, join_object
from beta_engine.domain.matches.models import MatchResult
from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

# Bound the extra retained canonical text and mutation guards together.
_MAX_BYTES = 128 * 1024 * 1024


def _plain_field(cls, name, annotation):
    field = cls.model_fields.get(name)
    decorators = cls.__pydantic_decorators__
    return (
        field is not None
        and field.annotation == annotation
        and field.exclude is None
        and getattr(field, "exclude_if", None) is None
        and field.serialization_alias is None
        and not cls.model_computed_fields
        and not decorators.model_serializers
        and not decorators.field_serializers
    )


def _compose(value, name, encoded):
    fields = value.model_dump(mode="json", exclude={name})
    if name in fields or not set(fields) <= set(type(value).model_fields):
        return None
    members = {key: canonical_bytes(field) for key, field in fields.items()}
    members[name] = encoded
    return join_object(members)


def _current(value):
    # Compare complete current JSON-mode values. MatchResult contains mutable
    # sets, scores and logs even though the surrounding match is frozen.
    return to_json(value, by_alias=False, inf_nan_mode="constants")


class _Entry(NamedTuple):
    match: CalendarContinuationMatch
    guard: bytes
    encoded: bytes


def _authenticates(match, encoded):
    digest = hashlib.sha256(encoded).hexdigest()
    return bool(match.effects) and all(effect.result_fingerprint == digest for effect in match.effects)


class SlotEncoding:
    """One Execute only. A miss always uses the ordinary model serializer."""

    def __init__(self, owner, stats):
        self.owner = owner
        self.stats = stats
        self.remaining = _MAX_BYTES
        self.entries = {}

    def clear(self):
        self.entries.clear()
        self.owner = None
        self.remaining = 0

    def capture(self, match, observed):
        # The detached dump is the same snapshot used to hash the effects.
        # Reading the live result here could pair an intervening mutation
        # with an earlier canonical text.
        body, encoded = observed
        if self.owner is None or type(match) is not CalendarContinuationMatch or type(match.result) is not MatchResult:
            return
        if (match.run_id, match.branch_id) != (self.owner.run_id, self.owner.branch_id):
            return
        if type(encoded) is not bytes or len(encoded) > self.remaining or not _authenticates(match, encoded):
            return
        try:
            guard = _current(body)
        except (ValueError, TypeError):
            return
        size = len(encoded) + len(guard)
        if size <= self.remaining and id(match) not in self.entries:
            self.entries[id(match)] = _Entry(match, guard, encoded)
            self.remaining -= size

    def _match(self, match):
        entry = self.entries.get(id(match))
        if entry is None or entry.match is not match:
            return None
        if (match.run_id, match.branch_id) != (self.owner.run_id, self.owner.branch_id):
            return None
        if type(match.result) is not MatchResult or _current(match.result) != entry.guard:
            return None
        if not _authenticates(match, entry.encoded):
            return None
        return _compose(match, "result", entry.encoded)

    def compose(self, owner, event):
        if owner is not self.owner or type(event) is not GlobalSlot or not self.entries:
            return None
        if (event.run_id, event.branch_id) != (owner.run_id, owner.branch_id):
            return None
        if type(event.accepted) is not tuple or not event.accepted:
            return None
        if not _plain_field(GlobalSlot, "accepted", tuple[CalendarContinuationMatch, ...]):
            return None
        if not _plain_field(CalendarContinuationMatch, "result", MatchResult):
            return None
        try:
            return self._slot(event)
        except (TypeError, ValueError):
            return None

    def _slot(self, event):
        parts = []
        for match in event.accepted:
            encoded = self._match(match)
            if encoded is None:
                return None
            parts.append(encoded)
        raw = _compose(event, "accepted", b"[" + b",".join(parts) + b"]")
        if raw is None:
            return None
        self.stats["composed_slots"] = self.stats.get("composed_slots", 0) + 1
        self.stats["reused_results"] = self.stats.get("reused_results", 0) + len(parts)
        return raw.decode("utf-8")
