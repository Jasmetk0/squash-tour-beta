"""EXPERIMENT — DO NOT MERGE. Share equal deep-immutable decoded values (Gen II-L3).

A cold open strictly decodes every Saved component into frozen pydantic models.
The same value (a ranking week, a calendar, a sporting record of an unchanged
player) is decoded again for every place it occurs: after week 18 of a 32-player
season 13 632 ``CalendarRankingWeek`` objects hold 19 distinct values.

``share_values`` walks a decoded graph once, bottom-up, and replaces each nested
value by one canonical instance of an *exactly* equal value.

Exactness: two values are merged only if they have the same concrete type, the
same ``model_fields_set`` (which decides ``exclude_unset`` dumps) and pairwise
identical (already canonical) children; scalars compare by type and value, floats
by their exact bit pattern (``float.hex``), so ``0.0``/``-0.0`` and ``1``/``True``
never merge. Mutable containers (dict, list, set) and anything that is not a
frozen model or a tuple are kept as they are and never shared, so no caller can
observe aliasing through mutation. A model with private state is not merged
(its children still are).

Roots are never replaced: callers pass the top-level elements whose identity
other memos rely on (checkpoint events, Tour sequence elements, lifecycle and
health states); only values *inside* them are shared.

The canonical table lives for one call only, so it cannot grow across steps,
Runs or Branches; values of different Runs/Branches are only ever shared when
the caller passes them to the same call (the runtime never does).
"""

from __future__ import annotations

import sys

from pydantic import BaseModel

_SCALARS = (str, int, bool, type(None), bytes)
_EXACT_SCALARS = frozenset((str, int, bool, type(None), bytes, float))
_SCALAR_FALLBACK = (str, int, bool, type(None), bytes, float)


class _Pass:
    __slots__ = ("seen", "skip", "stats", "str_int_pairs", "table")

    def __init__(self, skip=frozenset()):
        self.skip = skip  # field names whose subtrees are left untouched (Gen II-L4 streaming)
        self.table = {}   # structural key -> canonical object
        self.str_int_pairs = {}  # exact (str, int) 2-tuple -> canonical 2-tuple
        self.seen = {}    # id(original) -> (original, canonical): visit each object once
        self.stats = {"visited": 0, "shared": 0}

    def key(self, value):
        tv = type(value)
        if tv is float:
            return (float, value.hex())
        if tv in _EXACT_SCALARS:
            return (tv, value)
        if isinstance(value, float):
            return (float, value.hex())
        if isinstance(value, _SCALARS):
            return (tv, value)
        return ("id", id(value))

    def _walk_general_tuple(self, value, root):
        items = []
        key_parts = []
        changed = False
        walk = self.walk
        key_fn = self.key
        for child in value:
            shared = walk(child)
            if shared is not child:
                changed = True
            items.append(shared)
            key_parts.append(key_fn(shared))
        canonical = tuple(items) if changed else value
        if root:
            return canonical
        return self.table.setdefault((tuple, tuple(key_parts)), canonical)

    def _walk_tuple(self, value, root):
        if root:
            return self._walk_general_tuple(value, True)
        if len(value) == 2:
            a, b = value
            if type(a) is str and type(b) is int:
                return self.str_int_pairs.setdefault(value, value)
        return self._walk_general_tuple(value, False)

    def _walk_model(self, value, root):
        fields = value.__dict__
        skip = self.skip
        walk = self.walk
        for name, child in fields.items():
            if name in skip:
                continue
            shared = walk(child)
            if shared is not child:
                fields[name] = shared  # equal deep-immutable value; frozen model internals
        if root or value.__pydantic_private__:
            return value
        if value.__pydantic_extra__ is not None:
            return value
        key_fn = self.key
        key = (
            type(value),
            frozenset(value.model_fields_set),
            tuple((name, key_fn(child)) for name, child in fields.items()),
        )
        return self.table.setdefault(key, value)

    def _canonicalize(self, value, tv, root):
        if tv is tuple:
            return self._walk_tuple(value, root)
        if isinstance(value, BaseModel) and value.model_config.get("frozen"):
            return self._walk_model(value, root)
        return value

    def walk(self, value, *, root=False):
        tv = type(value)
        if tv in _EXACT_SCALARS:
            return value
        if isinstance(value, _SCALAR_FALLBACK):
            return value
        vid = id(value)
        found = self.seen.get(vid)
        if found is not None and found[0] is value:
            return found[1]
        self.stats["visited"] += 1
        canonical = self._canonicalize(value, tv, root)
        if canonical is not value:
            self.stats["shared"] += 1
        self.seen[vid] = (value, canonical)
        return canonical


def share_values(roots):
    """Share equal values below every root of ``roots`` (roots keep their identity)."""
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(limit, 20000))
    try:
        state = _Pass()
        for root in roots:
            state.walk(root, root=True)
        return state.stats
    finally:
        sys.setrecursionlimit(limit)


class StreamShare:
    """Gen II-L4: share each streamed root's values as soon as it is decoded.

    One canonical table lives for one cold open (it holds only canonical values
    that the decoded roots reference anyway). ``seen`` is cleared after every
    root, so no ORIGINAL duplicate stays referenced once its root is shared.
    ``skip`` names fields never entered: a checkpoint event's ``accepted`` match
    records are unique values, and their match detail must stay evictable, so
    the table must not reference it.
    """

    def __init__(self, skip=frozenset({"accepted"})):
        self.state = _Pass(skip)

    def root(self, value):
        limit = sys.getrecursionlimit()
        sys.setrecursionlimit(max(limit, 20000))
        try:
            self.state.walk(value, root=True)
        finally:
            sys.setrecursionlimit(limit)
            self.state.seen.clear()
        return value

    @property
    def stats(self):
        return {
            **self.state.stats,
            "canonical_values": len(self.state.table) + len(self.state.str_int_pairs),
        }
