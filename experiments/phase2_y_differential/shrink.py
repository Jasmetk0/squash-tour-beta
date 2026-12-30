"""Deterministic, signature-preserving delta debugging for synthetic Y scenarios.

The caller supplies the dependency validator and the immutable execution context
(builds, profiles, RNG, comparator, fault and limits). A trial is one fresh pair.
This search preserves the failure property, not necessarily the simulated match.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import closing
from copy import deepcopy
from pathlib import Path


_NON_RESULTS = ("NOT RUN", "UNSUPPORTED", "INFRA ERROR", "INCONCLUSIVE")
_CACHE_ID = 0x59334431  # Y3D1


def _digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def _deletions(n: int) -> Iterator[tuple[int, int]]:
    """Try suffixes first at each granularity, including single deletions."""
    parts = 1
    while n:
        for i in reversed(range(parts)):
            yield i * n // parts, (i + 1) * n // parts
        if parts == n:
            break
        parts = min(n, parts * 2)


def _edits(current: dict, indices: list[int]) -> Iterator[tuple[dict, list[int], dict]]:
    ops = current["operations"]
    for start, end in _deletions(len(ops)):
        trial = dict(current, operations=ops[:start] + ops[end:])
        delta = {
            "field": "operations",
            "original_indices": indices[start:end],
            "values": ops[start:end],
        }
        yield trial, indices[:start] + indices[end:], delta
    for count in range(2, current.get("players", 2)):
        delta = {"field": "players", "before": current["players"], "after": count}
        yield dict(current, players=count), indices, delta


class _Stop(Exception):
    """The search must not claim minimality after these interruptions."""


def _check_cache(db: sqlite3.Connection, *, fresh: bool) -> None:
    if fresh:
        db.execute(f"PRAGMA application_id={_CACHE_ID}")
        db.execute(
            "CREATE TABLE decisions (id TEXT PRIMARY KEY, verdict TEXT NOT NULL)"
        )
    elif db.execute("PRAGMA application_id").fetchone()[0] != _CACHE_ID:
        raise sqlite3.DatabaseError("Unrecognized cache")


class _Search:
    def __init__(self, base: dict, evaluate: Callable, valid: Callable, budget: int):
        self.current = deepcopy(base)
        self.valid = valid
        self.evaluate = evaluate
        self.budget = budget
        self.attempts = 0
        self.hits = 0
        self.skipped = 0
        self.rejected = Counter()
        self.removed = []
        self.signature = None
        self.scope = None

    def observe(self, trial: dict) -> tuple[str, object]:
        self.attempts += 1
        result = self.evaluate(deepcopy(trial))
        if not isinstance(result, dict):
            raise _Stop("invalid_result")
        status = result.get("status")
        signature = result.get("signature")
        if status == "FAIL" and isinstance(signature, (dict, list, str)) and signature:
            try:
                _digest(signature)
            except (TypeError, ValueError) as exc:
                raise _Stop("invalid_result") from exc
            return status, deepcopy(signature)
        if status == "PASS" and signature is None:
            return status, None
        if status in _NON_RESULTS:
            raise _Stop(status)
        raise _Stop("invalid_result")

    def matches(self, trial: dict) -> bool:
        status, signature = self.observe(trial)
        # Exact JSON also distinguishes True from 1, unlike Python equality.
        return status == "FAIL" and _digest(signature) == _digest(self.signature)

    def start(self, context: dict) -> None:
        if not self.valid(deepcopy(self.current)):
            raise _Stop("invalid_source")
        if self.budget < 4:
            raise _Stop("budget")
        status, self.signature = self.observe(self.current)
        if status != "FAIL":
            raise _Stop("no_failure")
        if not self.matches(self.current):
            raise _Stop("unstable_source")
        self.scope = _digest(["shrink.v1", context, self.current, self.signature])

    def decision(self, db: sqlite3.Connection, trial: dict) -> str:
        key = _digest([self.scope, trial])
        row = db.execute(
            "SELECT verdict FROM decisions WHERE id = ?", (key,)
        ).fetchone()
        if row:
            self.hits += 1
            return row[0]
        # Reserve one confirmation of a candidate and two fresh final pairs.
        if self.attempts + 4 > self.budget:
            return "budget"
        status, signature = self.observe(trial)
        if status == "PASS":
            verdict = "PASS"
        elif _digest(signature) != _digest(self.signature):
            verdict = "different_failure"
        elif self.matches(trial):
            verdict = "same_failure"
        else:
            raise _Stop("unstable_trial")
        # Commit per finished decision. Restart reconstructs the path in order.
        with db:
            db.execute("INSERT INTO decisions VALUES (?, ?)", (key, verdict))
        return verdict

    def reduce(self, db: sqlite3.Connection) -> str:
        indices = list(range(len(self.current["operations"])))
        while True:
            for trial, kept, delta in _edits(self.current, indices):
                if not self.valid(deepcopy(trial)):
                    self.skipped += 1
                    continue
                verdict = self.decision(db, trial)
                if verdict == "budget":
                    return "budget"
                if verdict in ("PASS", "different_failure"):
                    self.rejected[verdict] += 1
                    continue
                if verdict != "same_failure":
                    raise _Stop("invalid_cache")
                self.current, indices = trial, kept
                self.removed.append(delta)
                break  # Restart the passes, including after a population change.
            else:
                return "exhausted"

    def finish(self, db: sqlite3.Connection) -> None:
        for _ in range(2):
            if not self.matches(self.current):
                # Prevent a stale accepted trial from surviving another resume.
                key = _digest([self.scope, self.current])
                with db:
                    db.execute(
                        "UPDATE decisions SET verdict='unstable' WHERE id=?", (key,)
                    )
                raise _Stop("unstable_final")


def minimize(
    scenario: dict,
    *,
    context: dict,
    evaluate: Callable[[dict], dict],
    valid: Callable[[dict], bool],
    cache: Path,
    budget: int,
) -> dict:
    """Return a JSON report. FAIL means the witness reproduced, even if partial.

    Supply a private cache directory. Budget counts fresh evaluate calls in this
    invocation. Four cover the two initial and two final observations. At least
    six permit testing a new candidate. Repeating reconstructs past decisions
    but never substitutes cached results for initial or final observations.
    """
    started = time.perf_counter()
    search = _Search(scenario, evaluate, valid, budget)
    status = "INCONCLUSIVE"
    try:
        search.start(context)
        cache.mkdir(parents=True, exist_ok=True)
        path = cache / "shrink-v1.sqlite3"
        if path.is_symlink() or cache.is_symlink():
            raise OSError("Private cache required")
        fresh = not path.exists()
        with closing(sqlite3.connect(path)) as db:
            _check_cache(db, fresh=fresh)
            reason = search.reduce(db)
            search.finish(db)
        status = "FAIL"
    except _Stop as exc:
        reason = str(exc)
        if reason in _NON_RESULTS:
            status = reason
    except (OSError, sqlite3.Error) as exc:
        reason = type(exc).__name__
        status = "INFRA ERROR"
    return {
        "scenario": search.current,
        "signature": search.signature,
        "status": status,
        "stop_reason": reason,
        "complete": status == "FAIL" and reason == "exhausted",
        "scope_sha256": search.scope,
        "attempts": search.attempts,
        "elapsed_s": time.perf_counter() - started,
        "cache_hits": search.hits,
        "invalid_skips": search.skipped,
        "rejected": dict(search.rejected),
        "removed": search.removed,
    }
