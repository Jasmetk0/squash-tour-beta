"""Experimental K-27: exact Health history from an authenticated L5 Saved revision."""

from __future__ import annotations

import hashlib

from beta_engine.experiment_gen2.l2 import HEALTH_KEY
from beta_engine.experiment_gen2.l5store import ClosedSeq
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError

CLOSING_POLICY = "g2.l5.closing.health-one.v1"
SEQ = "health.states"


def saved_digests(runtime):
    """Bind the physical closed segments to the Saved manifest's complete accumulator."""
    from beta_engine.experiment_gen2.runtime_l5 import acc_fold

    header, store = runtime.header, runtime.store
    manifest = store.get_json(header["components"][HEALTH_KEY])
    part = manifest["seqs"][SEQ]
    summary = store.get_json(header["summary"])
    data = summary["closed"][SEQ]
    closed = ClosedSeq(SEQ, data["base"], data["pages"], data["tail"])
    if part["closed_root"] != closed.root or part["base"] != closed.base:
        raise G2IntegrityError("Health segments disagree with the Saved manifest")
    # Also authenticate each frozen page's sequence identity.
    for digest in closed.pages:
        page = store.get_json(digest)
        if page.get("kind") != "g2.l5.page.v1" or page.get("seq") != SEQ:
            raise G2IntegrityError("Closed Health page has a foreign identity")
    prefix = closed.element_digests(store)
    if acc_fold(GENESIS, prefix) != part["closed_acc"]:
        raise G2IntegrityError("Closed Health does not reproduce its Saved accumulator")
    if len(prefix) + len(part["window"]) != part["count"] or acc_fold(part["closed_acc"], part["window"]) != part["acc"]:
        raise G2IntegrityError("Saved Health window does not extend its closed prefix")
    return prefix + part["window"]


def read_week(runtime, ordinal, digest):
    from beta_engine.infrastructure.db.player_health_state import _parse_health_json

    value = _parse_health_json(runtime.store.get_blob(digest))
    if (value.run_id, value.branch_id, value.week.ordinal) != (runtime.run_id, runtime.branch_id, ordinal):
        raise G2IntegrityError("Health week has a foreign Run, Branch or ordinal")
    return value


def audit_saved(runtime):
    """Rebuild the production list hash from authenticated bytes at native week boundaries."""
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek

    weeks = {e.advance.target_week.ordinal: e for e in runtime.saved.events if isinstance(e, CalendarNativeSportingWeek)}
    digests = saved_digests(runtime)
    state = hashlib.sha256(b"[")
    for ordinal, digest in enumerate(digests):
        text = runtime.store.get_blob(digest)
        if ordinal:
            state.update(b",")
        state.update(text.encode())
        entry = weeks.pop(ordinal, None)
        if entry is not None:
            prefix = state.copy()
            prefix.update(b"]")
            if entry.health_fingerprint != digest or entry.health_history_fingerprint != prefix.hexdigest():
                raise G2IntegrityError("Health bytes differ from the native checkpoint proof")
    if weeks:
        raise G2IntegrityError("Native checkpoint binds a missing Health week")
    state.update(b"]")
    return state.hexdigest()
