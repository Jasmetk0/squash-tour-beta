"""Restore compact Admin evidence from the authenticated L5 closed prefix.

This reader belongs to the dedicated Admin process. Preview, simulation,
Save and replay neither call it nor persist its cache. A cold inspection
streams played evidence by week. A growing prefix needs only the newly
closed payloads. The current ranking, rather than a cached contribution
status, decides which results count today.
"""

from __future__ import annotations

import gc
import json
import sys
import threading
from contextlib import contextmanager, nullcontext

from pydantic import BaseModel, StrictStr, ValidationError

from beta_engine.application.calendar_tour_evidence import (
    append_contributions,
    counted_sources,
    project_edition,
)
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.domain.tournaments.calendar_global_slots import (
    ClosedSlotRoster,
    GlobalSlot,
    completed_tournaments,
    global_replay_projection_scope,
    split_editions,
)
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.inspection_inputs import inspection_inputs
from beta_engine.domain.tournaments.native_cross_week import is_cross_week
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    G2IntegrityError,
)
from beta_engine.experiment_gen2.match_rng import active_match_rng
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
from beta_engine.experiment_gen2.runtime_l5 import _event_model, acc_fold
from beta_engine.experiment_gen2.saved_seasons import SavedSeasons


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


class _EventTag(BaseModel):
    schema_version: StrictStr


@contextmanager
def _week_allocations():
    """Avoid repeatedly tracing the still-live graph of a played week.

    A W52 Finals week alone can keep hundreds of thousands of tracked objects
    alive. Leave the collector running even on dense weeks. The threshold is
    process-wide, so only the main thread may change it, synchronously (no
    await), for stock CPython settings. The private worker policy is separate.
    """
    default = (700, 10, 10)
    larger = (524_288, 10, 10)
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:2] not in ((3, 11), (3, 12))
        or threading.current_thread() is not threading.main_thread()
        or not gc.isenabled()
        or gc.get_threshold() != default
    ):
        yield
        return
    try:
        gc.set_threshold(*larger)
        yield
    finally:
        # Pay any outstanding young collection here, after dropping the
        # projection scopes. Respect an intervening change of GC policy.
        try:
            if gc.get_threshold() == larger and gc.isenabled() and gc.get_count()[0] >= default[0]:
                gc.collect(0)
        finally:
            if gc.get_threshold() == larger:
                gc.set_threshold(*default)


@contextmanager
def _closed_week(*, private_process=False):
    """Never disable process-wide GC in the shared HTTP process."""
    defer = private_process and threading.active_count() == 1 and gc.isenabled()
    try:
        if defer:
            gc.disable()
        with _week_allocations(), global_replay_projection_scope(), inspection_inputs(closed_groups=True):
            yield
    finally:
        if defer:
            gc.enable()
            gc.collect(0)


def _decode_event(text, roster=None):
    # A canonical GlobalSlot starts with its large accepted array. This is
    # only a parsing hint. The slot validator must accept the entire object
    # and its literal version must be explicit, never supplied by a default.
    if text.startswith('{"accepted":'):
        try:
            slot = GlobalSlot.model_validate_json(text, context=roster)
        except ValidationError:
            pass  # The ordinary discriminator decides all other shapes.
        else:
            if "schema_version" not in slot.model_fields_set:
                raise ValueError("Missing closed slot schema_version")
            return slot
    tag = _EventTag.model_validate_json(text)
    model = _event_model({"schema_version": tag.schema_version})
    if model is CalendarNativeSportingWeek:
        return None
    return model.model_validate_json(text)


def _load(runtime, digest, roster):
    return _decode_event(_read(runtime, digest), roster)


def _event(runtime, digest, roster=None, *, load=_load):
    event = load(runtime, digest, roster)
    if event is None:
        return None
    if (event.run_id, event.branch_id) != (runtime.run_id, runtime.branch_id):
        raise G2IntegrityError("Closed competition event belongs to a different Run or Branch")
    return event


def _week(runtime, digests, *, load=_load):
    events = []
    roster = ClosedSlotRoster()
    for digest in digests:
        event = _event(runtime, digest, roster, load=load)
        if event is None and events:
            break
        if event is not None:
            events.append(event)
    return events


def _identities(runtime, authorities):
    ids = {}
    for digest in authorities:
        eid = json.loads(_read(runtime, digest))["edition"]["edition_id"]
        if eid in ids:
            raise G2IntegrityError("Duplicate closed Edition")
        ids[eid] = digest
    return ids


def _row(evidence, results):
    return json.dumps(evidence, separators=(",", ":"), ensure_ascii=False), results


class _Projection:
    """Collect only compact evidence. Leave the slot and match models in their week."""

    def __init__(self, runtime, ids):
        self.runtime = runtime
        self.ids = ids
        self.rows = {}

    def add(self, events, slots):
        for event in events:
            eid = event.tournament_id
            if eid in self.ids:
                self._record(eid, event, slots)

    def _record(self, eid, event, slots):
        if eid in self.rows:
            raise G2IntegrityError("Duplicated closed tournament evidence")
        authority = CalendarEditionAuthority.model_validate_json(_read(self.runtime, self.ids[eid]))
        if not authority.result_confirmed or authority.edition.edition_id != eid:
            raise G2IntegrityError("Closed Edition is not confirmed or has a different identity")
        evidence, results = project_edition(authority, event, slots)
        self.rows[eid] = _row(evidence, results)

    def join_split(self):
        """Closed Editions with their first slots in the archive and their last ones in the window."""
        ids = {eid for eid in split_editions(self.runtime.cp.events) if eid in self.ids and eid not in self.rows}
        if not ids:
            return
        from beta_engine.experiment_gen2.inspection_workers import _keyed_segments

        events = _directory(self.runtime, "cp.events")
        for eid in sorted(ids):
            mark = f"match:{eid}:"
            with sporting_scope(self.runtime), _closed_week(), active_writer(
                    configured_writer(self.runtime.sink.store)):
                archived = (_event(self.runtime, digest) for _, values, keys in _keyed_segments(self.runtime, events)
                            if any(key.startswith(mark) for key in keys) for digest in values)
                slots = [e for e in (*archived, *self.runtime.cp.events) if isinstance(e, GlobalSlot)
                         and any(a.edition.edition_id == eid for a in e.authorities)]
                self.add(completed_tournaments(slots, edition_ids=(eid,)), slots)

    def finish(self):
        # The last open Edition may keep already confirmed matches in the active window.
        if len(self.rows) != len(self.ids):
            with global_replay_projection_scope():
                self.add(self.runtime.cp.tournaments, self.runtime.cp.events)
        if len(self.rows) != len(self.ids):
            self.join_split()
        if self.rows.keys() != self.ids.keys():
            raise G2IntegrityError("Closed Edition has no authenticated terminal evidence")
        return {eid: self.rows[eid] for eid in self.ids}


def archived_only(runtime, ids):
    """Without the Editions which are not complete in the archive."""
    split = split_editions(runtime.cp.events)
    return {eid: digest for eid, digest in ids.items() if eid not in split} if split else ids


def sporting_stream(runtime):
    """The stream whose arithmetic a career was played with, or None for the ordinary functions."""
    return getattr(runtime, "stream", None) or world_stream(getattr(runtime, "world", None))


def sporting_scope(runtime):
    """Validate closed events of a career with its own arithmetic. Every reader of them needs it."""
    stream = sporting_stream(runtime)
    return nullcontext() if stream is None else active_match_rng(stream=stream)


def _scan(projection, events, *, require_boundary=False, private_process=False, load=_load):
    """Project every week of ``events``: digests, or whatever ``load`` decodes from authenticated texts."""
    with sporting_scope(projection.runtime):
        return _scan_weeks(projection, events, require_boundary=require_boundary,
                           private_process=private_process, load=load)


def _scan_weeks(projection, events, *, require_boundary, private_process, load):
    runtime = projection.runtime
    pending = iter(events)
    if require_boundary and _event(runtime, next(pending), load=load) is not None:
        return False
    # Spawned readers have their own store. Keep the optional writer local
    # to this scan, including the same strict verification and Python fallback.
    writer = configured_writer(runtime.sink.store)
    if getattr(getattr(runtime, "native_qmain", None), "cross_week", False):
        return _scan_cross_week(projection, pending, writer, private_process=private_process, load=load)
    while True:
        with _closed_week(private_process=private_process), active_writer(writer):
            week = _week(runtime, pending, load=load)
            if not week:
                return True
            direct = [e for e in week if not isinstance(e, GlobalSlot)]
            projection.add((*direct, *completed_tournaments(week)), week)
            del week, direct


def _scan_cross_week(projection, pending, writer, *, private_process, load=_load):
    """Retain only owner-bound cross-week chains; never split a frozen slot."""
    from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio
    from beta_engine.experiment_gen2.native_qmain import QMAIN_MIXED_COMPOSITIONS

    runtime = projection.runtime
    package = runtime.native_qmain
    portfolio = isinstance(package, EntryPortfolio)
    mixed = isinstance(package, QMAIN_MIXED_COMPOSITIONS)
    specs = package.editions if mixed or portfolio else (package,)
    cross_ids = {source.edition_id for source in specs if source.cross_week}
    ordinary_ids = projection.ids.keys() - cross_ids
    cross_slots = {}

    # Do not let loop variables (especially selected and complete) pin
    # a finished cross-week chain while decoding subsequent weeks.
    def project_week(week):
        for slot in week:
            sources = [a for a in slot.authorities if is_cross_week(a)] if isinstance(slot, GlobalSlot) else ()
            if not sources:
                continue
            if portfolio:
                owned = package.owns_shared_slot(slot)
            else:
                owned = len(sources) == 1 and (
                    len(slot.authorities) == 1 or (mixed and package.owns_shared_slot(slot))
                )
            if not owned:
                raise G2IntegrityError("Closed cross-week slot is outside its reviewed shared authority")
            for authority in sources:
                eid = authority.edition.edition_id
                if eid not in cross_ids:
                    raise G2IntegrityError("Closed cross-week slot belongs to a foreign Edition")
                if eid in projection.ids:
                    selected = cross_slots.setdefault(eid, [])
                    selected.append(slot)
                    schedule = authority.canonical_binding.schedule
                    if len(selected) > len(schedule.qualification) + len(schedule.main):
                        raise G2IntegrityError("Cross-week closed history exceeds its exact round count")
        for eid, selected in tuple(cross_slots.items()):
            complete = completed_tournaments(selected, edition_ids=(eid,))
            if complete:
                projection.add(complete, selected)
                del cross_slots[eid]
        direct = [e for e in week if not isinstance(e, GlobalSlot)]
        projection.add((*direct, *completed_tournaments(week, edition_ids=ordinary_ids)), week)

    while True:
        with _closed_week(private_process=private_process), active_writer(writer):
            week = _week(runtime, pending, load=load)
            if not week:
                if cross_slots:
                    if private_process:
                        # A physical close may cut through the feeder chain.
                        # Discard ALL partial results and verify serially.
                        return False
                    raise G2IntegrityError("Closed cross-week Edition lacks its complete Qualification/Main slot history")
                return True
            project_week(week)
            del week


def _project_tail(runtime, authorities, events):
    from beta_engine.experiment_gen2.inspection_workers import parallel_rows

    ids = _identities(runtime, authorities)
    projection = _Projection(runtime, archived_only(runtime, ids))  # the others join in finish()
    rows = parallel_rows(runtime, projection.ids, events)
    if rows is None:
        _scan(projection, events)
    else:
        projection.rows = rows
    projection.ids = ids
    return projection.finish()


def _local_writes(runtime):
    # A pure projection can also run over an in-memory sequence with no store.
    store = getattr(runtime, "store", None)
    return store.db.total_changes if store is not None else None


class EditionInspection:
    """One cache per Admin lifetime, invalidated on restore or external SQLite writes."""

    def __init__(self):
        self.saved_seasons = SavedSeasons()
        self.source = self.version = self.local_writes = None
        self.scanning = None
        self.editions = self.events = ()
        self.rows = {}

    def _same_source(self, runtime, version):
        return (self.source is runtime.closed and version == self.version
                and self.local_writes == _local_writes(runtime))

    @contextmanager
    def append_scope(self, runtime):
        """Only successful local ledger appends may carry an immutable prefix forward.

        SQLite data_version excludes writes by this very connection. In particular
        do not acknowledge an earlier unexpected change or a transaction failure.
        """
        db = runtime.store.db
        trusted = not db.in_transaction and self._same_source(runtime, self.version)
        scan, self.scanning = self.scanning, None
        observed = scan is not None and scan.matches(runtime)
        seasons = self.saved_seasons
        completed, held = False, not db.in_transaction and seasons.holds(runtime)
        try:
            yield
            completed = True
        finally:
            # Failed appends must not restore a scan or acknowledge local writes.
            if completed and not db.in_transaction:
                if held:
                    seasons.carry(runtime)
                if observed:
                    scan.changes = db.total_changes
                    self.scanning = scan
                if trusted and self.source is runtime.closed:
                    self.local_writes = db.total_changes

    def install(self, runtime, version, editions, events, rows):
        self.editions, self.events, self.rows = editions, events, rows
        self.source, self.version = runtime.closed, version
        self.local_writes = _local_writes(runtime)

    def _extends(self, editions, events):
        return editions[:len(self.editions)] == self.editions and events[:len(self.events)] == self.events

    def _extend(self, runtime, editions, events):
        # L5 never closes the events of a still open Edition. A closed one may
        # end in the window, and was then joined when it closed. Previously
        # projected editions can therefore be skipped in both sequences.
        tail = _project_tail(runtime, editions[len(self.editions):], events[len(self.events):])
        if self.rows.keys() & tail.keys():
            raise G2IntegrityError("Closed Edition collides with an earlier one")
        return {**self.rows, **tail}

    def _refresh(self, runtime, version):
        same = self._same_source(runtime, version)
        if (same and runtime.closed["tour.editions"].base == len(self.editions)
                and runtime.closed["cp.events"].base == len(self.events)):
            return
        editions = _directory(runtime, "tour.editions")
        events = _directory(runtime, "cp.events")
        if same and self._extends(editions, events):
            rows = self._extend(runtime, editions, events)
        else:
            rows = _project_tail(runtime, editions, events)
        self.install(runtime, version, editions, events, rows)

    def attach(self, runtime, view):
        has_editions = runtime.closed["tour.editions"].base
        if not has_editions and "saved_completed_seasons" not in view:
            return view
        db = runtime.store.db
        if db.in_transaction:
            raise G2ConflictError("Cannot publish uncommitted Edition evidence")
        version = db.execute("PRAGMA data_version").fetchone()[0]
        if has_editions:
            self._refresh(runtime, version)
            result = self._combine(runtime, view)
        else:
            result = dict(view)
        if "saved_completed_seasons" in view:
            result["saved_completed_seasons"] = self.saved_seasons.project(
                runtime, view["saved_completed_seasons"]
            )
        if db.execute("PRAGMA data_version").fetchone()[0] != version:
            self.source = None
            raise G2ConflictError("Saved history changed while reading Edition evidence")
        runtime._check_head()
        return result

    def _combine(self, runtime, view):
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
