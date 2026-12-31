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
    dumped_bytes,
    model_writer,
)

_inputs = ContextVar("closed_inspection_inputs", default=None)


_GUARD_BYTES = hashlib.sha256().digest_size


class TerminalDigests:
    """Canonical digests of terminal results, keyed by their complete CURRENT content.

    One played Edition is fingerprinted by its last slot, by Preview and
    Execute of its confirmation and by Preview and Execute of the next
    publication. Unlike the guards of ``inspection_inputs`` this memo may
    outlive a command, so it never holds a match and never trusts an object or
    an identity: every use snapshots the whole event again and compares the SHA-256 of
    everything except the matches and of each match, in order. Any nested
    mutation, reorder, addition or removal misses and takes the ordinary full
    encoding. Both are digests of the exact canonical bytes, or for a match of
    the complete binary content that the ``guard`` of the caller writes.

    It is not a validation proof: all terminal, feeder and authority checks
    still run. Only fixed-size digests are retained, for a bounded number of
    Editions. ``verify`` recomputes every hit in full.

    The point awards of a finished Edition are a pure function of the same
    content, and so are the checks made while they are put together. They are
    kept under its digest and the guards of its matches, with a digest of each
    award, and only with guards that separate every type and value. A live career
    (``own_awards``) publishes the very events it has played, which keep their
    first calculation. It uses that as it does without this memo, because the
    comparison would read every match of every finished Edition once more.
    """

    def __init__(self, *, limit=128, verify=False, own_awards=False):
        self.limit = limit
        self.verify = verify
        self.own_awards = own_awards
        self.hits = self.misses = 0
        self._entries = OrderedDict()
        self._awards = OrderedDict()  # complete content -> (awards, their guards)

    def __len__(self):
        return len(self._entries)

    def clear(self):
        self._entries.clear()
        self._awards.clear()

    def awards(self, key, build):
        """``build()`` for the event whose complete current content has this key."""
        awards, guards = self._awards.get(key, (None, None))
        if awards is None or tuple(map(_canonical_guard, awards)) != guards:
            awards = tuple(build())
            guards = tuple(map(_canonical_guard, awards))
            self._awards[key] = (awards, guards)
        elif self.verify and tuple(map(_canonical_guard, build())) != guards:
            raise ValueError("Remembered awards differ from their complete rebuild")
        self._awards.move_to_end(key)
        while len(self._awards) > self.limit:
            self._awards.popitem(last=False)
        return awards

    @staticmethod
    def key(data):
        return hashlib.sha256(canonical_bytes(data)).digest()

    def find(self, key, matches, guard):
        """``(event digest, digest of each match, their guards)`` for equal content, or None."""
        known = self._entries.get(key)
        if known is None or len(known[1]) != len(matches):
            self.misses += 1
            return None
        for row, expected in zip(matches, known[2]):
            if guard(row) != expected:
                self.misses += 1
                return None
        self._entries.move_to_end(key)
        self.hits += 1
        return known

    def remember(self, key, digest, rows, guards):
        self._entries[key] = (digest, rows, guards)
        self._entries.move_to_end(key)
        while len(self._entries) > self.limit:
            self._entries.popitem(last=False)


class DrawPlans:
    """Draw plans across commands, keyed by the complete CURRENT content they are built from.

    A plan is a pure function of its binding and Draw, and every command builds
    the plans of the open Editions again. This memo keeps the digests of both
    exact canonical inputs, the plan and the digest of the plan itself. A use
    digests all three again: any changed input misses, and a plan that was
    changed in memory is never returned but built again. The topology that a
    check of a frozen plan derives from its source text is kept the same way.
    It is not a proof for anything else: progress, results and authorities are
    checked as before. ``verify`` builds every hit again and compares.

    The decoded records of the last frozen slot are kept as well, with their
    canonical texts. A roster with any record changed in memory is not returned.
    """

    def __init__(self, *, limit=128, verify=False):
        self.limit = limit
        self.verify = verify
        self.hits = self.misses = 0
        self._entries = OrderedDict()
        self._roster = None  # (canonical text of each record, the decoded records)

    def __len__(self):
        return len(self._entries)

    def roster(self, count, write):
        """``(texts, records)`` of the last roster of this size, or None. ``write`` reads the records again."""
        known = self._roster
        if known is None or len(known[0]) != count or write(known[1]) != known[0]:
            return None
        return known

    def remember_roster(self, texts, players):
        self._roster = (texts, players)

    def plan(self, binding, draw, build):
        return self._reused((_canonical_guard(binding), _canonical_guard(draw)), lambda: (build(draw),))[0]

    def source_facts(self, source_text, expected_fingerprint, build):
        return self._reused((hashlib.sha256(source_text.encode()).digest(), expected_fingerprint), build)

    def _reused(self, key, build):
        """The built tuple: one model and plain immutable values."""
        known, expected = self._entries.get(key, (None, None))
        if known is not None and _canonical_guard(known[0]) == expected:
            if self.verify and ((again := build())[1:] != known[1:] or _canonical_guard(again[0]) != expected):
                raise ValueError("Remembered Draw plan differs from its complete rebuild")
            self.hits += 1
            self._entries.move_to_end(key)
            return known
        self.misses += 1
        built = build()
        if isinstance(built[0], BaseModel):
            self._entries[key] = built, _canonical_guard(built[0])
            self._entries.move_to_end(key)
            while len(self._entries) > self.limit:
                self._entries.popitem(last=False)
        return built


class CheckedPlans:
    """Which contents of a binding and its Draw are known to build their plan.

    An Edition only checks that its plan can be built and does not use the plan.
    A load decodes every past Edition several times and holds far more of them
    than plans fit in memory. This keeps 64 bytes for each instead: the digests
    of both complete canonical inputs. A use digests both again, so any changed
    input is checked as before. A failure is never kept. ``verify`` builds every
    plan as before and fails if a known content does not build.
    """

    def __init__(self, *, limit=1 << 16, verify=False):
        self.limit = limit
        self.verify = verify
        self.hits = self.misses = 0
        self._known = OrderedDict()

    def __len__(self):
        return len(self._known)

    def check(self, binding, draw, build):
        key = _canonical_guard(binding) + _canonical_guard(draw)
        if key in self._known:
            self.hits += 1
            if self.verify:
                build(draw)
            return
        self.misses += 1
        build(draw)
        if _canonical_guard(binding) + _canonical_guard(draw) == key:  # still what was built
            self._known[key] = None
            while len(self._known) > self.limit:
                self._known.popitem(last=False)


@contextmanager
def inspection_inputs(*, match_guard_budget=None, closed_groups=False, terminal_digests=None,
                      match_guard=None, draw_plans=None, draws=None, checked_plans=None):
    """``match_guard(match)`` may give a digest of its complete current content, or None.

    ``draws`` is how many distinct Draw plans and feeder sources the scope itself may keep.
    ``checked_plans`` is a tuple with the ``CheckedPlans`` or None. Without it a nested scope
    uses those of the scope around it.
    """
    outer, cache = _current(), {"active": True}
    if checked_plans is None and outer is not None:
        checked_plans = (outer.get("checked_plans"),)
    if checked_plans and checked_plans[0] is not None:
        cache["checked_plans"] = checked_plans[0]
    if draws is not None:
        cache.update(plan_limit=draws, feeder_limit=draws)
    if draw_plans is not None:
        cache["draw_plans"] = draw_plans
    if match_guard is not None:
        cache["match_guard"] = match_guard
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


def _plain_result(event):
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


def _canonical_guard(value):
    """The digest of the complete current canonical value guards itself.

    Unlike ``to_json`` text it also separates NaN, infinities and None inside
    models. Without the compiled model encoder this is the ordinary full dump.
    """
    return hashlib.sha256(dumped_bytes(value)).digest()


def _match_guard(record):
    """The digest of the complete current match, always calculated from the match itself."""
    guard = (_current() or {}).get("match_guard")
    return (guard(record) if guard is not None else None) or _canonical_guard(record)


def _current():
    cache = _inputs.get()
    return cache if cache and cache.get("active") else None


@contextmanager
def saved_load_inputs(*, draws=128, checked_plans=None):
    """The same reuse for one Saved load, which meets every Draw of its window.

    Keeps up to ``draws`` distinct Draw plans and feeder sources, no Match guards.
    """
    with inspection_inputs(match_guard_budget=0, draws=draws, checked_plans=(checked_plans,)):
        yield


def active_draw_plans():
    """The ``DrawPlans`` of this scope, or None."""
    cache = _current()
    return cache.get("draw_plans") if cache is not None else None


def verified_plan(binding, draw, build):
    cache = _current()
    if cache is None:
        return build(draw)
    if "draw_plans" in cache:
        return cache["draw_plans"].plan(binding, draw, build)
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


def check_plan(binding, draw, build):
    """Raise what ``verified_plan`` raises, for a caller that does not use the plan."""
    checked = (_current() or {}).get("checked_plans")
    if checked is None:
        verified_plan(binding, draw, build)
    else:
        checked.check(binding, draw, lambda current: verified_plan(binding, current, build))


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
    if "draw_plans" in cache:
        return cache["draw_plans"].source_facts(source_text, expected_fingerprint, build)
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
        sealed = getattr(row, "sealed_bytes", None)
        if sealed is not None:  # its stored canonical text, see experiment_gen2/sealed_matches.py
            digest.update(sealed)
            continue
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


def _digest_matches(digest, records):
    """Stream the same array bytes and return the digest of every row."""
    rows = []
    for index, row in enumerate(records):
        if index:
            digest.update(b",")
        raw = dumped_bytes(row)
        digest.update(raw)
        rows.append(hashlib.sha256(raw).digest())
    return tuple(rows)


def tournament_digest(event):
    """Stream the same sorted JSON as canonical_hash without joining an entire draw.

    Only make the per-match digests visible after the complete event has been
    encoded. They belong to this private scope and every reuse
    still checks the current nested value against the exact captured bytes.
    """
    cache = _current()
    if cache is None:
        return None
    # What a memo keeps may be used by a later command. Every use compares the
    # complete current matches, also without the compiled encoder.
    if (model_writer() is not None or cache.get("terminal_digests") is not None) and _plain_result(event):
        return _exact_tournament_digest(event, cache)
    remaining = cache.get("remaining")
    verified = {}

    def write(digest):
        nonlocal verified, remaining
        verified, remaining = _hash_matches(digest, event.matches, remaining)

    result = _stream_event(event, write)
    cache.setdefault("matches", {}).update(verified)
    cache.get("exact_guards", set()).difference_update(verified)
    if remaining is not None:
        cache["remaining"] = remaining
    return result


def terminal_awards(event, digest):
    """``event.ranking_awards``, where ``digest`` is the fingerprint the caller has just read from it."""
    cache = _current() or {}
    memo = cache.get("terminal_digests")
    if memo is None or not _plain_result(event) or (memo.own_awards and "ranking_awards" in vars(event)):
        return event.ranking_awards
    # Like the calculation itself, read the rest of the event and compare every
    # match again after the digest was read. Equal texts can still come from
    # values of other types, so awards are kept only where every match has a
    # guard of its complete content.
    key = hashlib.sha256(digest.encode())
    key.update(memo.key(event.model_dump(mode="json", exclude={"matches"})))
    for row in event.matches:
        text = match_digest(row)
        guard = cache["matches"][id(row)][1] if text is not None else None
        if guard is None or id(row) not in cache.get("exact_guards", ()) or guard.hex() == text:
            return event.ranking_awards
        key.update(guard)
    # The property keeps its first result on the event. Awards that somebody has
    # changed there must not come back as a new calculation.
    awards = memo.awards(key.digest(), lambda: type(event).ranking_awards.func(event))
    if memo.own_awards:
        vars(event)["ranking_awards"] = awards  # where the property keeps its result
    return awards


def _exact_tournament_digest(event, cache):
    """``tournament_digest`` with 32-byte guards and optional reuse across commands."""
    memo = cache.get("terminal_digests")
    data = event.model_dump(mode="json", exclude={"matches"})
    known = None
    if memo is not None:
        key = memo.key(data)
        known = memo.find(key, event.matches, _match_guard)
    if known is None or memo.verify:
        rows = ()
        # A guard is another reading than the text. Only a match that is the same
        # before and after it has a digest that belongs to its guard.
        guards = tuple(map(_match_guard, event.matches)) if "match_guard" in cache else None

        def write(digest):
            nonlocal rows
            rows = _digest_matches(digest, event.matches)

        result = _stream_event(event, write, data=data)
        if known is not None and known[:2] != (result, rows):
            raise ValueError("Remembered terminal digest differs from its complete encoding")
        if guards is None:
            guards = rows
        elif tuple(map(_match_guard, event.matches)) != guards:
            raise ValueError("Match changed during tournament verification")
        if memo is not None:
            memo.remember(key, result, rows, guards)
    else:
        result, rows, guards = known
    remaining = cache.get("remaining")
    if remaining is not None:
        rows = rows[:remaining // _GUARD_BYTES]
        cache["remaining"] = remaining - _GUARD_BYTES * len(rows)
    verified = {id(row): (row, guard, digest.hex())
                for row, guard, digest in zip(event.matches, guards, rows)}
    cache.setdefault("matches", {}).update(verified)
    cache.setdefault("exact_guards", set()).update(verified)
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
    snapshot = _match_guard if id(record) in cache.get("exact_guards", ()) else _snapshot
    if snapshot(record) != hit[1]:
        raise ValueError("Match changed during tournament verification")
    return hit[2]
