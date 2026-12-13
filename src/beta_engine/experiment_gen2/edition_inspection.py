"""Restore compact Admin evidence from the authenticated L5 closed prefix.

This reader belongs to the dedicated Admin process. Preview, simulation,
Save and replay neither call it nor persist its cache. A cold inspection
streams played evidence by week. A growing prefix needs only the newly
closed payloads. The current ranking, rather than a cached contribution
status, decides which results count today.
"""

from __future__ import annotations

import json

from beta_engine.application.calendar_tour_evidence import (
    append_contributions,
    counted_sources,
    project_edition,
)
from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalSlot,
    completed_tournaments,
    global_replay_projection_scope,
)
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import GENESIS, G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _event_model, acc_fold


def _directory(runtime, name):
    """Check all segment boundaries and the fold bound into the active window."""
    closed, window = runtime.closed[name], runtime.windows[name]
    digests = closed.element_digests(runtime.sink)
    if window.base != len(digests) or acc_fold(GENESIS, digests) != window.acc:
        raise G2IntegrityError(f"Closed {name} differs from the active history")
    return tuple(digests)


def _read(runtime, digest):
    text = runtime.sink.get_blob(digest)
    # The store verifies persisted blobs on inflation. During a draft the
    # closing segment and its elements can exist only in the pending sink.
    if digest in runtime.sink.pending and digest_text(text) != digest:
        raise G2IntegrityError("Closed draft evidence differs from its digest")
    return text


def _weeks(runtime, digests):
    events = []
    for digest in digests:
        text = _read(runtime, digest)
        model = _event_model(json.loads(text))
        if model is CalendarNativeSportingWeek:
            if events:
                yield events
                events = []
            continue
        event = model.model_validate_json(text)
        if (event.run_id, event.branch_id) != (runtime.run_id, runtime.branch_id):
            raise G2IntegrityError("Closed competition event belongs to a different Run or Branch")
        events.append(event)
    if events:
        yield events


def _project(runtime, ids, projected, events, slots):
    for event in events:
        eid = event.tournament_id
        if eid not in ids:
            continue
        if eid in projected:
            raise G2IntegrityError("Duplicated closed tournament evidence")
        authority = CalendarEditionAuthority.model_validate_json(_read(runtime, ids[eid]))
        if not authority.result_confirmed or authority.edition.edition_id != eid:
            raise G2IntegrityError("Closed Edition is not confirmed or has a different identity")
        evidence, results = project_edition(authority, event, slots)
        # No model with matches, rally logs, player rosters or draws is kept.
        projected[eid] = (json.dumps(evidence, separators=(",", ":"), ensure_ascii=False), results)


def _project_tail(runtime, authorities, events):
    ids = {}
    for digest in authorities:
        eid = json.loads(_read(runtime, digest))["edition"]["edition_id"]
        if eid in ids:
            raise G2IntegrityError("Duplicate closed Edition")
        ids[eid] = digest
    projected = {}
    for week in _weeks(runtime, events):
        with global_replay_projection_scope():
            direct = [e for e in week if not isinstance(e, GlobalSlot)]
            _project(runtime, ids, projected, (*direct, *completed_tournaments(week)), week)
    # A confirmed prefix can close before the week's final open Edition.
    # Its matches then still live in the active window or the migration root.
    if len(projected) != len(ids):
        with global_replay_projection_scope():
            _project(runtime, ids, projected, runtime.cp.tournaments, runtime.cp.events)
    if projected.keys() != ids.keys():
        raise G2IntegrityError("Closed Edition has no authenticated terminal evidence")
    return {eid: projected[eid] for eid in ids}


class EditionInspection:
    """One cache per Admin lifetime, invalidated on restore or external SQLite writes."""

    def __init__(self):
        self.source = self.version = None
        self.editions = self.events = ()
        self.rows = {}

    def _refresh(self, runtime, version):
        same = self.source is runtime.closed and version == self.version
        if same and runtime.closed["tour.editions"].base == len(self.editions):
            return
        editions = _directory(runtime, "tour.editions")
        events = _directory(runtime, "cp.events")
        extending = (same and editions[:len(self.editions)] == self.editions
                     and events[:len(self.events)] == self.events)
        if extending:
            # L5 never closes the events of a still open Edition. Previously
            # projected editions can therefore be skipped in both sequences.
            tail = _project_tail(runtime, editions[len(self.editions):], events[len(self.events):])
            if self.rows.keys() & tail.keys():
                raise G2IntegrityError("Closed Edition collides with an earlier one")
            rows = {**self.rows, **tail}
        else:
            rows = _project_tail(runtime, editions, events)
        self.editions, self.events, self.rows = editions, events, rows
        self.source, self.version = runtime.closed, version

    def attach(self, runtime, view):
        if not runtime.closed["tour.editions"].base:
            return view
        db = runtime.store.db
        version = db.execute("PRAGMA data_version").fetchone()[0]
        self._refresh(runtime, version)
        if db.execute("PRAGMA data_version").fetchone()[0] != version:
            raise G2ConflictError("Saved history changed while reading Edition evidence")
        runtime._check_head()
        if self.rows.keys() & view["edition_evidence"].keys():
            raise G2IntegrityError("Edition is present in both closed and live history")
        counted = counted_sources(runtime.state)
        evidence, contributions = {}, {}
        for eid, (text, results) in self.rows.items():
            evidence[eid] = json.loads(text)
            append_contributions(contributions, results, runtime.state.week, counted)
        for pid, live in view["contributions"].items():
            contributions.setdefault(pid, []).extend(live)
        return {**view, "edition_evidence": {**evidence, **view["edition_evidence"]},
                "contributions": contributions}
