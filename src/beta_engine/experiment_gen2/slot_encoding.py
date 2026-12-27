"""Bounded evidence from the effect calculation of one serial L5 command.

The simulator and effect validators remain authoritative. Reuse touches only
the two canonical JSON encodings of the resulting GlobalSlot. The ordinary
serializer handles unobserved, partial, altered or incompatible events.
"""

from __future__ import annotations

import hashlib
from typing import NamedTuple

from pydantic_core import to_json

from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.matches.models import MatchResult
from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2.l5hash import utf8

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


def _object_parts(value, name, chunks):
    """Emit canonical members without copying the nested match or result bytes."""
    fields = value.model_dump(mode="json", exclude={name})
    if name in fields or not set(fields) <= set(type(value).model_fields):
        return None
    # The canonical writer already sorts object keys. Serialize the two
    # contiguous key ranges with one call each instead of crossing the
    # Python/native boundary for every field name and value. Keep the
    # independently authenticated nested chunks untouched. A read-only view
    # removes the outer braces without copying a potentially large roster.
    before = {key: item for key, item in fields.items() if key < name}
    after = {key: item for key, item in fields.items() if key > name}
    parts = [b"{"]
    if before:
        parts.extend((memoryview(canonical_bytes(before))[1:-1], b","))
    parts.extend((canonical_bytes(name), b":"))
    parts.extend(chunks)
    if after:
        parts.extend((b",", memoryview(canonical_bytes(after))[1:-1]))
    parts.append(b"}")
    return parts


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

    def __init__(self, owner, stats, *, source=None):
        self.source = source
        self.owner = owner
        self.stats = stats
        self.remaining = _MAX_BYTES
        self.entries = {}
        self.checkpoint_event = None
        self.checkpoint_text = None

    def clear(self):
        self.entries.clear()
        self.checkpoint_event = None
        self.checkpoint_text = None
        self.owner = None
        self.source = None
        self.remaining = 0

    def _owns(self, item):
        return self.owner is not None and (
            item.run_id, item.branch_id
        ) == (self.owner.run_id, self.owner.branch_id)

    def note_checkpoint(self, event, text):
        # The complete event, including all non-result fields, has to agree
        # with the independently produced ledger bytes before journalling.
        if self.checkpoint_event is not None or type(event) is not GlobalSlot:
            return
        # A partial slot, single match, walkover or byte-budget miss may not have
        # any cached results. Bind the actual successor independently of reuse.
        if self.source is None or event is self.source or not self._owns(event):
            return
        if (event.week, event.number) != (self.source.week, self.source.number):
            return
        self.checkpoint_event = event
        self.checkpoint_text = text

    def agrees(self, digest, text):
        """Is this the content that entered the checkpoint? ``text`` is what ``digest`` stands for, if known."""
        if self.checkpoint_text is None:
            return False
        if text is None:
            return hashlib.sha256(utf8(self.checkpoint_text)).hexdigest() == digest
        if type(text) is not type(self.checkpoint_text):
            return utf8(text) == utf8(self.checkpoint_text)
        if text != self.checkpoint_text:
            return False
        self.checkpoint_text = text  # tens of megabytes, held once
        return True

    def capture(self, match, observed):
        # The detached dump is the same snapshot used to hash the effects.
        # Reading the live result here could pair an intervening mutation
        # with an earlier canonical text.
        body, encoded = observed
        if type(match) is not CalendarContinuationMatch or type(match.result) is not MatchResult:
            return
        if not self._owns(match):
            return
        if type(encoded) is not bytes or len(encoded) > self.remaining:
            return
        if not _authenticates(match, encoded):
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
        if not self._owns(match):
            return None
        if type(match.result) is not MatchResult or _current(match.result) != entry.guard:
            return None
        if not _authenticates(match, entry.encoded):
            return None
        return _object_parts(match, "result", (entry.encoded,))

    def _supports(self, event):
        if type(event) is not GlobalSlot or not self._owns(event):
            return False
        if type(event.accepted) is not tuple or not event.accepted:
            return False
        return _plain_field(GlobalSlot, "accepted", tuple[CalendarContinuationMatch, ...]) and _plain_field(
            CalendarContinuationMatch, "result", MatchResult
        )

    def compose(self, owner, event):
        if owner is not self.owner or not self.entries:
            return None
        if not self._supports(event):
            return None
        try:
            return self._slot(event)
        except (TypeError, ValueError):
            return None

    def _slot(self, event):
        array = [b"["]
        for index, match in enumerate(event.accepted):
            parts = self._match(match)
            if parts is None:
                return None
            if index:
                array.append(b",")
            array.extend(parts)
        array.append(b"]")
        chunks = _object_parts(event, "accepted", array)
        if chunks is None:
            return None
        # Materialize the complete JSON once per independent checkpoint / ledger pass.
        text = b"".join(chunks).decode("utf-8")
        self.stats["composed_slots"] = self.stats.get("composed_slots", 0) + 1
        self.stats["reused_results"] = self.stats.get("reused_results", 0) + len(event.accepted)
        return text
