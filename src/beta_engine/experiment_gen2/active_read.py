"""Private experimental Admin reads, never mounted on a Viewer or stock server."""
import asyncio
from collections import OrderedDict
from contextlib import suppress
import json

from fastapi import HTTPException, Query
from fastapi.responses import JSONResponse

from beta_engine.application.calendar_tour_evidence import append_contributions, counted_sources
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2 import inspection_workers as workers
from beta_engine.experiment_gen2 import inspection_transfer, snapshot_scan
from beta_engine.experiment_gen2.finals_ahead import give_way
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


def _version(rt):
    return rt.store.db.execute("PRAGMA data_version").fetchone()[0]


def _snapshot(rt, version):
    rt._check_head()
    db = rt.store.db
    tail = db.execute(
        "SELECT seq, base_root, link FROM l5_drafts WHERE branch_id=? ORDER BY seq DESC LIMIT 1",
        (rt.pointer_id,),
    ).fetchone()
    expected = (len(rt.pending), rt.head_root, rt.draft_link) if rt.pending else None
    if db.in_transaction or tail != expected or _version(rt) != version:
        raise G2ConflictError("Reopen the Admin after an external write")
    return canonical_hash([rt.run_id, rt.pointer_id, rt.branch_id, rt.head_id, rt.head_root,
                           rt.draft_version, rt.draft_link, rt.cp_fp, rt.tour_fingerprint,
                           db.total_changes])


def _require_same(rt, version, token):
    if token != _snapshot(rt, version):
        raise G2ConflictError("Stale Admin snapshot, reload active state")


def _identity(rt, token):
    return {"schema_version": "gen2_admin_read.v2", "snapshot": token,
            "run_id": rt.run_id, "branch_id": rt.pointer_id,
            "saved_head_revision_id": rt.head_id, "draft_version": rt.draft_version,
            "checkpoint_fingerprint": rt.cp_fp, "tour_fingerprint": rt.tour_fingerprint}


def _reply(rt, version, token, scope, data):
    body = {**_identity(rt, token), "verification": scope,
            "complete_edition_history": scope == "all_edition_evidence",
            "full_replay_performed": False, "data": data}
    response = JSONResponse(body, headers={"Cache-Control": "no-store"})
    _require_same(rt, version, token)
    return response


def _next_best_n(rt, view):
    """Offer the change only at a clean versioned publication boundary."""
    origin = rt.summary.get("facts", {}).get("native_creation", {})
    if not view["saved"] or not origin.get("ranking_review", {}).get("official_changes"):
        return None
    target = rt.state.week.ordinal + 1
    if view.get("pending_auto_entry") or any(p.effective_week.ordinal == target
                                             for p in (*rt.state.policies, *rt.state.ranking_amendments)):
        return None
    from beta_engine.domain.tournaments.calendar_tour import effective_policy

    return effective_policy(rt.state, rt.state.week).ranking.best_n


def _active(view):
    state = view["state"]
    keys = ("saved", "run_calendar", "next_slot", "transition_blockers",
            "season_transition_blockers", "pending_opening_entry", "players",
            "post_birth_competition_supported", "sporting_saved")
    result = {k: view[k] for k in keys if k in view}
    result["week"] = state["week"]
    result["live_editions"] = [
        {"edition_id": a["edition"]["edition_id"], "week": a["edition"]["week"],
         "name": a["edition"]["name"], "confirmed": a["result_confirmed"],
         "has_result": bool(a.get("tournament_fingerprint"))}
        for a in state["editions"]
    ]
    result["leaders"] = [
        {key: row.get(key) for key in ("player_id", "rank", "points")}
        for row in state["rankings"][-1]["rows"][:20]
    ] if state["rankings"] else []
    return result


def _entry_action(data):
    entry = data.get("pending_opening_entry")
    if not entry or entry.get("supported") is False:
        return
    from beta_engine.experiment_gen2 import fax_finals_entry, fax_week_two
    from beta_engine.domain.tournaments.opening_main import REGULAR_SCOPE

    ready = dict(entry)
    if entry.get("command_id") == fax_finals_entry.COMMAND:
        ready["command_data"] = fax_finals_entry.SCOPE
    elif entry.get("week") == 2:
        ready.setdefault("command_id", "resolve-simultaneous-week-two")
        ready.setdefault("supported", True)
        ready["command_data"] = fax_week_two.SCOPE
    elif entry.get("command_id"):
        ready["command_data"] = REGULAR_SCOPE
    data["pending_opening_entry"] = ready


def _history_mode(rt):
    if rt.pending or rt.sink.pending or rt.closed["cp.events"].base < 24 or workers._workers() < 2:
        return "serial"
    segments = rt.closed["cp.events"].segments(rt.sink)
    return "parallel" if sum(1 for _ in segments) >= 3 else "serial"


def _catalog_row(rt, digest):
    authority = history.CalendarEditionAuthority.model_validate_json(history._read(rt, digest))
    ed = authority.edition
    if not authority.result_confirmed:
        raise G2IntegrityError("Non-terminal closed authority")
    return {"edition_id": ed.edition_id, "name": ed.name, "week": ed.week.model_dump(mode="json"),
            "result_confirmed": True, "played_evidence_verified": False}


def _locate(rt, eid, digest):
    """The index can locate an authentic segment, never prove the absence of a match."""
    authority = history.CalendarEditionAuthority.model_validate_json(history._read(rt, digest))
    if not authority.canonical_binding or authority.edition.edition_id != eid:
        raise G2ConflictError("Use full inspection for a noncanonical edition")
    plan = authority.canonical_binding.plan(authority.draw)
    if not plan.topology.plans:
        raise G2IntegrityError("No played tournament plan")
    key = "match:" + plan.topology.plans[0].match_id
    segment = rt._segment_element("cp.events", key)
    if segment is None:
        raise G2ConflictError("Use full inspection for cross-window evidence")
    events = history._directory(rt, "cp.events")
    start, values = segment["start"], tuple(segment["elements"])
    if not values or start < 0 or events[start:start + len(values)] != values:
        raise G2IntegrityError("Changed event segment")
    return start, values


async def _dispatch(source, parts, count):
    task = asyncio.create_task(asyncio.to_thread(workers.run_segments, source, parts, count))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # Keep reader admission until the thread stops, even if cancellation
        # is requested again or the worker fails during the drain. asyncio.wait
        # observes completion without propagating the worker's exception.
        while not task.done():
            with suppress(asyncio.CancelledError):
                await asyncio.wait((task,))
        if not task.cancelled():
            task.exception()
        raise


async def _lookup(rt, eid, digest, version, token):
    start, values = _locate(rt, eid, digest)
    give_way(rt.store)
    if not rt.pending and not rt.sink.pending and workers._workers() >= 2:
        source = workers._Source(rt.store.path, rt.run_id, rt.branch_id,
                                 rt.store.file_identity, {eid: digest})
        result = await _dispatch(source, [(start, values)], 1)
        _require_same(rt, version, token)
        if result is not None:
            if eid not in result:
                raise G2ConflictError("Incomplete segment, use full inspection")
            return result[eid]
    projection = history._Projection(rt, {eid: digest})
    complete = await snapshot_scan.scan(
        projection, values, lambda: _require_same(rt, version, token), require_boundary=start > 0,
    )
    if not complete or eid not in projection.rows:
        raise G2ConflictError("Incomplete segment, use full inspection")
    return projection.rows[eid]


def _verified_rows(rt, reader, version):
    if (reader._same_source(rt, version) and len(reader.editions) == rt.closed["tour.editions"].base
            and len(reader.events) == rt.closed["cp.events"].base):
        return reader.rows
    return None


def _check_complete(rt, view):
    # The live projection can omit events that have not yet been played. A
    # confirmed live authority must always have its own evidence, independently
    # of the projection of all earlier, closed authorities.
    evidence = view["edition_evidence"]
    live = {a.edition.edition_id for a in rt.state.editions}
    confirmed = {a.edition.edition_id for a in rt.state.editions if a.result_confirmed}
    if not confirmed.issubset(evidence):
        raise G2IntegrityError("Confirmed live edition has no evidence")
    if len(evidence.keys() - live) != rt.closed["tour.editions"].base:
        raise G2IntegrityError("Incomplete closed edition coverage")
    return view


class ActiveRead:
    """One bounded private cache per Admin lifetime. No snapshot shared between branches."""

    def __init__(self, rt):
        self.version = _version(rt)
        self.lock = asyncio.Lock()
        self.token = None
        self.cache = OrderedDict()
        self.saved_rows = None

    async def detail(self, rt, reader, token, index):
        async with self.lock:
            return await self._detail(rt, reader, token, index)

    async def page(self, rt, reader, token, indices):
        """Share work only within the requested page. Preserve detail and cache semantics."""
        async with self.lock:
            self._position(rt, token)
            missing = tuple(i for i in indices if i not in self.cache)
            if missing:
                give_way(rt.store)  # before any reader counts the free memory
            if (len(missing) > 1 and not rt.pending and not rt.sink.pending
                    and workers._workers() >= 2 and _verified_rows(rt, reader, self.version) is None):
                ready = await _shared_rows(rt, self.version, token, missing)
                _require_same(rt, self.version, token)
                self._remember(ready)
            return [await self._detail(rt, reader, token, i) for i in indices]

    def _remember(self, items):
        self.cache.update(items)
        while len(self.cache) > 24:
            self.cache.popitem(last=False)

    def _position(self, rt, token):
        _require_same(rt, self.version, token)
        if token != self.token:
            self.token = token
            self.cache.clear()

    async def _detail(self, rt, reader, token, index):
        self._position(rt, token)
        if index in self.cache:
            return self.cache[index]
        editions = history._directory(rt, "tour.editions")
        if index >= len(editions):
            raise HTTPException(404, "Outside closed history")
        digest = editions[index]
        eid = _catalog_row(rt, digest)["edition_id"]
        full = _verified_rows(rt, reader, self.version)
        if full is not None:
            value = full[eid]
        else:
            value = await _lookup(rt, eid, digest, self.version, token)
        _require_same(rt, self.version, token)
        self._remember({index: (eid, value)})
        return eid, value

    async def full(self, rt, reader, token, inspect):
        async with self.lock:
            _require_same(rt, self.version, token)
            if _verified_rows(rt, reader, self.version) is None:
                await _preload(rt, reader, self.version, token, self)
            _require_same(rt, self.version, token)
            return _check_complete(rt, reader.attach(rt, inspect(rt)))


async def _parallel_prefix(rt, ids, events):
    if rt.pending or rt.sink.pending or len(events) < 24:
        return None
    give_way(rt.store)
    count = workers._workers()
    if count < 2:
        return None
    parts = workers._segments(rt, events)
    if len(parts) < 3:
        return None
    source = workers._Source(rt.store.path, rt.run_id, rt.branch_id, rt.store.file_identity, ids)
    return await _dispatch(source, parts, count)


async def _closed_rows(rt, reader, session, token, ids, editions, events):
    """A superseded read can never install a response or seed the regular cache."""
    version = session.version
    prior, session.saved_rows = session.saved_rows, None
    if prior is not None:
        rows = await prior.verify(rt, token, editions, events, lambda: _require_same(rt, version, token))
        if rows is not None:
            return rows

    if not ids or rt.pending or rt.sink.pending or len(events) < 24:
        return await _parallel_prefix(rt, ids, events)
    with inspection_transfer.observe(reader, rt) as scan:
        rows = await _parallel_prefix(rt, ids, events)
        current = _snapshot(rt, version)
        if current == token:
            return rows
        # Missing workers or a projection needing live checkpoint evidence
        # cannot establish that all rows depend solely on these closed inputs.
        if (reader.scanning is scan and rows is not None and rows.keys() == ids.keys()
                and scan.saved_child(rt)):
            session.saved_rows = inspection_transfer.SavedRows(scan, current, editions, events, rows)
        raise G2ConflictError("Stale Admin snapshot, reload active state")


async def _preload(rt, reader, version, token, session):
    """Populate only from a complete, still-current scan. Never retry a failed pool inline."""
    editions = history._directory(rt, "tour.editions")
    events = history._directory(rt, "cp.events")
    extend = reader._same_source(rt, version) and reader._extends(editions, events)
    prefix = reader.rows if extend else {}
    new_editions = editions[len(reader.editions):] if extend else editions
    tail = events[len(reader.events):] if extend else events
    projection = history._Projection(rt, history._identities(rt, new_editions))

    if extend:
        session.saved_rows = None
        rows = None
    else:
        rows = await _closed_rows(rt, reader, session, token, projection.ids, editions, events)
    _require_same(rt, version, token)
    if rows is None:
        await snapshot_scan.scan(projection, tail, lambda: _require_same(rt, version, token))
    else:
        projection.rows = rows
    ordered = projection.finish()
    if prefix.keys() & ordered.keys():
        raise G2IntegrityError("Closed Edition collides with an earlier one")
    _require_same(rt, version, token)
    reader.install(rt, version, editions, events, {**prefix, **ordered})


def _group_requested(rt, indices):
    """Match only requested, independently confirmed authorities with identical event ranges."""
    editions = history._directory(rt, "tour.editions")
    groups, seen = {}, set()
    for index in indices:
        digest = editions[index]
        eid = _catalog_row(rt, digest)["edition_id"]
        if eid in seen:
            raise G2IntegrityError("Duplicate requested edition")
        seen.add(eid)
        locator = _locate(rt, eid, digest)
        groups.setdefault(locator, {})[eid] = (index, digest)
    return groups


async def _shared_rows(rt, version, token, indices):
    """Verify each shared segment once. Retain nothing from a failed batch."""
    ready = {}
    for part, requested in _group_requested(rt, indices).items():
        if len(requested) < 2 or workers._workers() < 2:
            continue
        ids = {eid: digest for eid, (_, digest) in requested.items()}
        source = workers._Source(rt.store.path, rt.run_id, rt.branch_id, rt.store.file_identity, ids)
        rows = await _dispatch(source, [part], 1)
        _require_same(rt, version, token)
        if rows is None:
            continue  # Ordinary per-item lookup handles unavailable workers.
        if rows.keys() != ids.keys():
            raise G2ConflictError("Incomplete segment, use full inspection")
        for eid, (index, _) in requested.items():
            ready[index] = (eid, rows[eid])
    return ready


def _page(total, start, size, items):
    stop = min(total, start + size)
    return {"from": start, "next": stop if stop < total else None,
            "closed_editions": total, "items": items}


def mount(app, prefix, inspect, conflict):
    route = prefix + "/v2"

    @app.get(route + "/active")
    async def active():
        rt, session = app.state.gen2, app.state.active_read
        try:
            token = _snapshot(rt, session.version)
            view = inspect(rt)
            data = _active(view)
            if (best_n := _next_best_n(rt, view)) is not None:
                data["current_best_n"] = best_n
            _entry_action(data)
            data["history_mode"] = _history_mode(rt)
            data["cooperative_history"] = True
            data["closed_edition_count"] = rt.closed["tour.editions"].base
            return _reply(rt, session.version, token, "active_window_only", data)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(route + "/history")
    async def catalog(snapshot: str, start: int = Query(0, ge=0), size: int = Query(20, ge=1, le=50)):
        rt, session = app.state.gen2, app.state.active_read
        try:
            _require_same(rt, session.version, snapshot)
            editions = history._directory(rt, "tour.editions")
            items = [_catalog_row(rt, d) for d in editions[start:start + size]]
            return _reply(rt, session.version, snapshot, "closed_authorities_only",
                          _page(len(editions), start, size, items))
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(route + "/history/{index}")
    async def details(snapshot: str, index: int):
        if index < 0:
            raise HTTPException(404, "Outside closed history")
        rt, session = app.state.gen2, app.state.active_read
        try:
            eid, (text, _) = await session.detail(rt, app.state.edition_history, snapshot, index)
            return _reply(rt, session.version, snapshot, "one_closed_edition",
                          {"index": index, "edition_id": eid, "evidence": json.loads(text)})
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(route + "/players/{player_id}/contributions")
    async def contributions(player_id: str, snapshot: str, start: int = Query(0, ge=0),
                            size: int = Query(1, ge=1, le=4)):
        rt, session = app.state.gen2, app.state.active_read
        try:
            _require_same(rt, session.version, snapshot)
            total = rt.closed["tour.editions"].base
            counted, results = counted_sources(rt.state), {}
            # Keep the work bound independent of URL values, including the offset.
            indices = tuple(start + k for k in range(4) if k < size and start + k < total)
            items = await session.page(rt, app.state.edition_history, snapshot, indices)
            for _, (_, rows) in items:
                append_contributions(results, rows, rt.state.week, counted)
            return _reply(rt, session.version, snapshot, "closed_edition_page",
                          _page(total, start, size, results.get(player_id, [])))
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(route + "/verified")
    async def verified(snapshot: str):
        rt, session = app.state.gen2, app.state.active_read
        try:
            complete = await session.full(rt, app.state.edition_history, snapshot, inspect)
            return _reply(rt, session.version, snapshot, "all_edition_evidence", complete)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc
