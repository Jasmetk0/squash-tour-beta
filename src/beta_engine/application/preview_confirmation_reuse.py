"""Hand a Preview's exact result to the writer that confirms it, on an identical snapshot.

An Admin reviews an operation (Preview) and then confirms it in a separate
request. Both requests authenticate the complete Saved lineage and live
sporting sources and derive the same deterministic review from them. When no
connection has committed anything in between, the confirming writer would
recompute, from byte-identical committed rows, exactly what its Preview has
just computed. At the 1,040-player W16 scale that repeated authentication is
tens of seconds per confirmation, and the Full Simulation start repeats it
while holding the SQLite writer lock.

Trust boundary
--------------
Reuse needs BOTH:

* the same operation key: Run, Branch, the operation kind and the exact
  canonical request the Preview reviewed; and
* a commit proof from :mod:`sqlite_commit_observer`: the token read before the
  Preview's read snapshot began equals the token read by the confirming
  writer while it holds ``BEGIN IMMEDIATE``. Equal tokens mean no connection
  of any process committed between them, so the writer's snapshot is the very
  committed state the Preview authenticated.

The value is never persisted, signed or exposed, and is used at most once:
``take`` removes it whether or not it matches. A different request, any
commit (including another Preview's or a WAL checkpoint), a replaced file, a
non-file database, a restart, an error or a missing Preview all leave nothing
to reuse, and the caller runs its complete original path. The writer keeps
every check that reads its own transaction (scope, pending parent, receipts,
the post-write re-read and replay) and every guard of its own write.
"""

from __future__ import annotations

import json
import threading
from collections import OrderedDict

from beta_engine.infrastructure.db.sqlite_commit_observer import commit_token

_LIMIT = 2
_lock = threading.Lock()


def _engine(repository):
    return getattr(getattr(repository, "_session_factory", None), "kw", {}).get("bind")


def observe(repository):
    """Commit token to read BEFORE a Preview's read transaction begins."""
    return commit_token(_engine(repository))


def operation_key(kind, run_id, branch_id, request):
    return (kind, run_id, branch_id, json.dumps(request, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def _store(repository):
    store = getattr(repository, "_preview_confirmation_values", None)
    if store is None:
        store = repository._preview_confirmation_values = OrderedDict()
    return store


def remember(repository, key, token, value):
    """Offer ``value`` (computed in a snapshot begun after ``token``) once."""
    if token is None:
        return
    with _lock:
        store = _store(repository)
        # One offer per Run/Branch/kind: a newer Preview replaces an older one.
        for old in [k for k in store if k[:3] == key[:3]]:
            del store[old]
        store[key] = (token, value)
        while len(store) > _LIMIT:
            store.popitem(last=False)


def discard(repository, kind, run_id, branch_id):
    """Drop any offer for this Run/Branch/kind (it can no longer be confirmed)."""
    with _lock:
        store = _store(repository)
        for old in [k for k in store if k[:3] == (kind, run_id, branch_id)]:
            del store[old]


def take(repository, key):
    """The offered value for ``key``, or None. Call ONLY holding BEGIN IMMEDIATE.

    The caller's writer transaction must already hold the SQLite write lock,
    so nothing can commit after the token read here; otherwise equality would
    not describe the caller's snapshot.
    """
    with _lock:
        store = _store(repository)
        entry = store.pop(key, None)
        for old in [k for k in store if k[:3] == key[:3]]:
            del store[old]
    if entry is None:
        return None
    token, value = entry
    now = observe(repository)
    if now is None or now != token:
        return None
    return value
