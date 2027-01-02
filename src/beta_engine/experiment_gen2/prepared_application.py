"""Opt-in: one confirmed Execute applies the exact application its Preview prepared.

Entry decisions, automatic Draws and result confirmations are pure functions of
the clean Saved head. Preview already computes their complete planned Tour and
impact; Execute then computed both again. This module hands that private result
over instead, under the rules the runtime already uses for prepared slots,
transitions and the W61 Finals confirmation:

* The impact must be the very object inside the Preview tuple that Execute is
  confirming (``candidate is impact``), so an exposed, replaced, stale or
  foreign review can never select it. The confirmed Preview fingerprint covers
  the complete impact.
* The same command, Tour and Edition objects, HEAD, draft and SQLite change
  counters are required, and the HEAD is read again. Otherwise the ordinary
  complete computation runs.
* The impact and every planned Edition are hashed again. A changed private
  preparation fails closed.
* It is consumed once. A replay (audit, draft recovery) never reads or writes
  it. The accepted Tour keeps its complete validation in ``_accept``.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import os
from dataclasses import dataclass

from beta_engine.domain.canonical_records import dumped_bytes
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.ledger import G2ConflictError

FLAG = "SQUASH_GEN2_PREPARED_APPLICATION_REUSE"
TOUR_SCHEMA = "calendar_tour_authority.v5"


@dataclass(frozen=True)
class Prepared:
    command: str
    state: object
    authority: object
    position: tuple
    planned: object
    planned_digest: str
    impact: dict
    impact_digest: str


def _mode():
    mode = os.environ.get(FLAG)
    return mode if mode in {"1", "verify"} else None


def eligible(rt, command):
    if command.action == "confirm-result":
        return True
    if command.action != "resolve-live-entry":
        return False
    from beta_engine.experiment_gen2.native_entry_lock import SCHEMA as LOCK
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        EntryPortfolio,
        is_portfolio,
    )

    return (is_portfolio(command) and command.data.get("schema_version") != LOCK
            and isinstance(rt.native_qmain, EntryPortfolio))


def _position(rt):
    """Counters only invalidate reuse. They never authenticate history.

    A moved HEAD is always a conflict here. ``_check_head`` of a directly opened
    L2 runtime would reload it, and the caller would then apply a plan made for
    the former HEAD on top of the new one.
    """
    rt.store.assert_same_file()
    if tuple(rt.store.branch_head(rt.run_id, rt.pointer_id)) != (rt.head_id, rt.head_root):
        raise G2ConflictError("Branch HEAD changed while an application was prepared")
    db = rt.store.db
    return (db, rt.run_id, rt.pointer_id, rt.branch_id, rt.head_id, rt.head_root, rt.draft_link,
            rt.draft_version, rt.cp_fp, rt.tour_fingerprint, db.total_changes,
            db.execute("PRAGMA data_version").fetchone()[0])


def _planned_digest(state, planned):
    """Hash the Editions this command changed; None if it changed anything else."""
    if planned is state:
        return "unchanged"
    if type(planned) is not type(state):
        return None
    for name in type(state).model_fields:
        before, after = getattr(state, name), getattr(planned, name)
        if name != "editions" and before is not after and not (name == "slot_cursor" and before == after):
            return None
    known = {id(row) for row in state.editions}
    digest = hashlib.sha256()
    for row in planned.editions:
        raw = (b"same:" + str(id(row)).encode() if id(row) in known
               else b"new:" + dumped_bytes(row))
        digest.update(len(raw).to_bytes(8, "big") + raw)
    return digest.hexdigest()


def _reusable(rt, prepared, state, authority, command, kwargs):
    impact, successor = kwargs.get("transition_candidate") or (None, None)
    if (prepared is None or impact is not prepared.impact or successor is not None
            or state is not prepared.state or state is not rt.state or authority is not prepared.authority
            or command.model_dump_json() != prepared.command or prepared.position != _position(rt)):
        return False
    if (canonical_hash(prepared.impact) != prepared.impact_digest
            or _planned_digest(state, prepared.planned) != prepared.planned_digest):
        raise G2ConflictError("The reviewed private application changed before its confirmation")
    return True


def _apply(rt, original, session, ctx, state, authority, command, **kwargs):
    if kwargs.get("persist") is False:
        rt._prepared_application = None
        position = _position(rt)
        planned, impact = original(session, ctx, state, authority, command, **kwargs)
        planned_digest = _planned_digest(state, planned)
        if planned_digest is not None and position == _position(rt):
            rt._prepared_application = Prepared(
                command.model_dump_json(), state, authority, position,
                planned, planned_digest, impact, canonical_hash(impact))
        return planned, impact
    prepared, rt._prepared_application = rt._prepared_application, None
    if not _reusable(rt, prepared, state, authority, command, kwargs):
        return original(session, ctx, state, authority, command, **kwargs)
    if _mode() == "verify":
        planned, impact = original(session, ctx, state, authority, command, **kwargs)
        if planned != prepared.planned or canonical_hash(impact) != prepared.impact_digest:
            raise G2ConflictError("The reviewed application differs from its complete recomputation")
    return prepared.planned, prepared.impact


def share_application(rt, service, command):
    """This service with the hand-over in front of its application, or the service itself."""
    if (_mode() is None or getattr(rt, "_replay", False) or rt.pending
            or getattr(rt, "_finals_execution", None) is not None
            or getattr(rt.state, "schema_version", None) != TOUR_SCHEMA or not eligible(rt, command)):
        return service
    # On a copy: bound to itself the service would be a cycle that refers to the runtime,
    # and the heap is frozen after each step with everything that such a cycle holds.
    shared = copy.copy(service)
    shared._apply = functools.partial(_apply, rt, service._apply)
    return shared
