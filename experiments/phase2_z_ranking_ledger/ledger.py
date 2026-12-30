"""Z2 B: single-owner, process-local rolling selection. No replay authority."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from heapq import heapify, heappop, heappush

from beta_engine.domain.rankings.calendar_official import (
    calculate_calendar_official_ranking as stock,
)

from . import batch


@dataclass(frozen=True, slots=True)
class _Window:
    scope: tuple
    target: int
    tip: str
    sizes: tuple[int, int]
    sources: tuple[bytes, bytes]
    by_player: tuple[tuple[str, tuple[int, ...]], ...]
    expiry: tuple[tuple[int, int], ...]
    retired: tuple[str, ...]


def _seal(window):
    # Private damage detector only. The live records and the exact sorted
    # permutation are checked separately, even if this seal matches.
    return sha256(ascii(window).encode()).digest()


def _prefix(records, stop):
    """Compare old raw order as well as payload. Never retain expired objects."""
    digest = sha256()
    prefix = digest.digest() if stop == 0 else None
    for i, record in enumerate(records, 1):
        # JSON strings escape line breaks, so records cannot straddle a delimiter.
        digest.update(record.model_dump_json().encode())
        digest.update(b"\n")
        if i == stop:
            prefix = digest.digest()
    return prefix, digest.digest()


def _strict_result(r):
    # A model_copy(update=...) bypasses Pydantic checks. Even equal Python
    # numbers may differ in type. Unsupported shapes stay entirely on stock.
    return (
        type(r) is batch.Result
        and type(r.completed_week) is batch.Week
        and type(r.first_publication_week) is batch.Week
        and type(r.qualification_points) is int and type(r.main_points) is int
        and (r.validity_weeks is None or type(r.validity_weeks) is int)
        and type(r.ranked) is bool
        and type(r.player_id) is str and type(r.edition_id) is str
        and type(r.source_fingerprint) is str and type(r.terminal_status) is str
    )


def _scope(p):
    return p.run_id, p.branch_id, tuple(p.run_calendar.to_metadata().items()), p.policy.model_dump_json()


def _boundary(p, old, prefixes):
    if old is None:
        return "cold"
    if _scope(p) != old.scope:
        return "scope-calendar-policy"
    if p.previous is None or old.target + 1 != p.target or p.previous.fingerprint != old.tip:
        return "previous"
    if None in prefixes:
        return "removed"
    if prefixes != old.sources:
        return "corrected-reordered-source"
    return "advance"


def _expiry(p, j):
    r = p.results[j]
    duration = p.run_calendar.weeks_per_year if r.validity_weeks is None else r.validity_weeks
    return batch._ordinal(p.run_calendar, r.first_publication_week) + duration, j


def _seed(p):
    by_player = {
        p.players[i].player_id: tuple(sorted(group, key=lambda j: batch.order_key(p, j)))
        for i, group in enumerate(p.groups) if group
    }
    queue = [_expiry(p, j) for j in p.completed]
    heapify(queue)
    return by_player, queue


def _advance(p, old):
    queue = list(old.expiry)
    expired = set()
    while queue and queue[0][0] <= p.target:
        expired.add(heappop(queue)[1])
    by_player = dict(old.by_player)
    if expired:
        for pid in {p.results[j].player_id for j in expired}:
            remaining = tuple(j for j in by_player[pid] if j not in expired)
            if remaining:
                by_player[pid] = remaining
            else:
                del by_player[pid]
    additions = {}
    for j in range(old.sizes[0], len(p.results)):
        if j in p.completed:
            additions.setdefault(p.results[j].player_id, []).append(j)
            heappush(queue, _expiry(p, j))
    # Timsort can exploit the existing sorted run. Other players keep their
    # complete ordered index, including awards that did not fit last week's N.
    for pid, arriving in additions.items():
        merged = by_player.get(pid, ()) + tuple(arriving)
        by_player[pid] = tuple(sorted(merged, key=lambda j: batch.order_key(p, j)))
    return by_player, queue, len(expired)


def _verify(p, by_player, queue):
    """Check current data independently of prefix/fingerprint/cache identity."""
    if len(queue) != len(p.completed) or set(queue) != {_expiry(p, j) for j in p.completed}:
        return False
    if any(queue[(i - 1) // 2] > queue[i] for i in range(1, len(queue))):
        return False
    if len(by_player) != sum(bool(g) for g in p.groups):
        return False
    for i, expected in enumerate(p.groups):
        if not expected:
            continue
        actual = by_player[p.players[i].player_id]
        if len(actual) != len(expected) or set(actual) != set(expected):
            return False
        previous = None
        for j in actual:
            if type(j) is not int:
                return False
            key = batch.order_key(p, j)
            if previous is not None and key <= previous:
                return False
            previous = key
    return True


def _ordered(p, by_player):
    return batch.rank_selected(p, (
        (i, by_player.get(p.players[i].player_id, ())[:max(0, p.policy.best_n - len(p.zeros[i]))])
        for i in p.eligible
    ))


class Ledger:
    """One linear series only. Call invalidate on Restore, Fork or revision changes."""

    def __init__(self, fingerprint=batch.fingerprint):
        self.fingerprint = fingerprint
        self.invalidate()

    def invalidate(self):
        self._window = None
        self._seal = None
        self.reason = "empty"
        self.delta = {}

    def __call__(self, **kwargs):
        old, seal = self._window, self._seal
        # A cancelled/failed command cannot leave a previous or partial window.
        self.invalidate()
        try:
            return self._step(kwargs, old, seal)
        except BaseException:
            self.invalidate()
            raise

    def _step(self, kwargs, old, seal):
        try:
            if old is not None and (type(old) is not _Window or _seal(old) != seal):
                raise ValueError("damaged window")
            p = batch.prepare(**kwargs)
            if any(not _strict_result(r) for r in p.results):
                raise TypeError("unknown result representation")
            sizes = old.sizes if old else (0, 0)
            rp, rh = _prefix(p.results, sizes[0])
            zp, zh = _prefix(p.disciplinary_zeros, sizes[1])
            reason = _boundary(p, old, (rp, zp))
            expired = 0
            if reason == "advance":
                by_player, queue, expired = _advance(p, old)
                if not _verify(p, by_player, queue):
                    raise ValueError("unverified active index")
            else:
                by_player, queue = _seed(p)
        except Exception:
            # Only stock decides whether a malformed input is acceptable and
            # which public validation exception wins. Do not retain this step.
            self.reason = "unusable-input-or-index"
            return stock(**kwargs)

        if reason == "advance":
            snapshot = batch.materialize(p, _ordered(p, by_player), self.fingerprint)
        else:
            snapshot = stock(**kwargs)
        retired = {r.player_id for r in p.players if r.retired}
        current = len(p.results), len(p.disciplinary_zeros)
        self.reason = reason
        self.delta = {"active": len(queue), "retired": len(retired)}
        if reason == "advance":
            self.delta.update(
                appended=current[0] - sizes[0], expired=expired,
                zeros_appended=current[1] - sizes[1], newly_retired=len(retired.difference(old.retired)),
            )
        # Even a valid I1 return value need not be stringifiable, for example
        # two 4,300-digit awards whose sum crosses Python's integer text limit.
        # An optional cache must not add a new public failure in that case.
        try:
            window = _Window(
                _scope(p), p.target, snapshot.fingerprint, current, (rh, zh),
                tuple(by_player.items()), tuple(queue), tuple(sorted(retired)),
            )
            self._seal = _seal(window)
            self._window = window
        except (ValueError, TypeError, OverflowError):
            self.invalidate()
            self.reason = "uncacheable-tip"
        return snapshot
