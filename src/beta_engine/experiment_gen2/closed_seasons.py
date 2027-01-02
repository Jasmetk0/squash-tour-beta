"""Closed Editions of a long career on demand, for the dedicated L5 Admin.

The ordinary inspection projects every closed Edition before the Admin can
show anything, so its first answer grows with each played tournament. This
opt-in reader answers with the open Editions and a catalogue of the closed
ones, those of the current season included. Their matches are read when an
operator opens an Edition or a season, by the same strict projection. Preview, simulation, Save and replay use none
of it, and nothing here is persisted.
"""

import json
import os
import weakref
from contextlib import closing, contextmanager, nullcontext

from beta_engine.experiment_gen2 import archive_facts
from beta_engine.application.calendar_tour_evidence import (
    append_contributions,
    counted_sources,
)
from beta_engine.experiment_gen2 import inspection_workers as workers
from beta_engine.experiment_gen2 import sealed_matches
from beta_engine.experiment_gen2.edition_inspection import (
    EditionInspection,
    _closed_week,
    _decode_event,
    _directory,
    _event,
    _project_tail,
    _Projection,
    _read,
    _row,
    _scan,
    sporting_scope,
)
from beta_engine.experiment_gen2.history_lookup import read_all, read_unknown, slot_editions, without_other_matches
from beta_engine.experiment_gen2.l5store import u_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

FLAG = "SQUASH_GEN2_HISTORY_ON_DEMAND"
_MATCH = "match:"
_TRANSITION_STATE = frozenset(("ranking", "lifecycle", "health_states", "sporting", "ages"))


def enabled():
    return os.environ.get(FLAG) == "1"


def _owners(keys, ids):
    """Requested Editions with a match in a segment. Match IDs begin with their Edition."""
    owners = set()
    for key in keys:
        if key.startswith(_MATCH):
            match_id = key[len(_MATCH):]
            cut = match_id.rfind(":")
            while cut > 0:
                if match_id[:cut] in ids:
                    owners.add(match_id[:cut])
                    break
                cut = match_id.rfind(":", 0, cut)
    return owners


def _editions(keys):
    return {key[len(_MATCH):].partition(":")[0] for key in keys if key.startswith(_MATCH)}


_WEEK = object()  # a proven row that is known to be the marker between two weeks


class _Slots:
    """The events of some segments that matter for the requested Editions.

    Left out are played slots of other Editions, and the matches of other
    Editions. Every row is still read against its digest. Week boundaries and all
    other event shapes stay, and so does each slot of a requested Edition. The
    exact fingerprint of the played Edition is checked afterwards, and an Edition
    with a missing slot has no row here, so the complete closed prefix decides.
    A slot of another Edition is not validated here, also if it is invalid and
    names a requested one somewhere (``verify`` still decodes each that does).

    A row is only proven by its stored bytes, without unpacking its text again, where
    this open career already knows what that text is about (archive_facts.py): from
    the strict validation of past Finals, or because it was read here before.
    """

    def __init__(self, runtime, ids, digests):
        from beta_engine.experiment_gen2.archive_facts import archive_facts

        self.runtime, self.ids, self.digests = runtime, ids, digests
        self.facts = archive_facts(runtime)

    def _known(self, digest):
        about = self.facts.editions(digest)
        return about is not None and about.isdisjoint(self.ids)

    def _bodies(self):
        if self.facts is not None:
            return read_unknown(self.runtime, self.digests, self._known, self.facts, raw=True)
        return read_all(self.runtime.sink, self.digests, raw=True)

    def __iter__(self):
        names = tuple(u_text(eid) for eid in self.ids)
        # Match IDs begin with their Edition.
        fields = tuple(f'"match_id":{name[:-1]}:' for name in names)
        with closing(self._bodies()) as bodies:
            for digest, body in bodies if self.facts is not None else zip(self.digests, bodies, strict=True):
                if body is None:
                    if not self.facts.editions(digest):
                        yield _WEEK
                elif not body.startswith(b'{"accepted":'):
                    yield digest, body.decode()
                else:
                    about = slot_editions(body)
                    if self.facts is not None:
                        self.facts.learn_editions(digest, about)
                    if about is None or self.facts is not None and self.facts.verify:
                        wanted = any(name.encode() in body for name in names)
                    else:
                        wanted = not about.isdisjoint(self.ids)
                    if wanted:
                        text = body.decode()
                        del body  # both can exceed 100 MB
                        text = without_other_matches(text, fields)
                        yield digest, text

    def load(self, _, item, roster):
        if item is _WEEK:
            return None
        digest, text = item
        event = _decode_event(text, roster)
        if event is None and self.facts is not None:
            self.facts.learn_editions(digest, frozenset())
        return event


def _sealed_texts(sink, digests, ids, missing):
    """Like ``_mentioning``, up to the last match in ``missing``.

    A slot known to belong to other Editions is not read again. ``missing``
    are the matches that the segment keys promise. They only end the reading:
    the confirmed fingerprint is that of all matches, or strict decoding decides.
    """
    wanted = [digest for digest in digests if sealed_matches.may_concern(digest, ids)]
    with closing(read_all(sink, wanted)) as texts:
        for digest, text in zip(wanted, texts):
            owners = sealed_matches.remember(digest, text) if text.startswith('{"accepted":') else None
            if owners is None or not owners.isdisjoint(ids):
                yield text
                if not missing:
                    return


def _sealed_rows(runtime, ids, parts, promised):
    """The rows of confirmed canonical Editions by their fingerprint, or None where only strict decoding decides."""
    if any(json.loads(_read(runtime, digest))["edition"]["schema_version"] != "calendar_tournament_edition.v4"
           for digest in ids.values()):
        return None
    fields = tuple(f'"match_id":{u_text(eid)[:-1]}:' for eid in ids)

    missing = set(promised)

    def load(_, text, roster):
        event = sealed_matches.load_slot(text, fields, roster, _decode_event)
        missing.difference_update(match.match_id for match in getattr(event, "accepted", ()))
        return event

    projection = _Projection(runtime, ids)
    digests = [digest for _, values in parts for digest in values]
    try:
        with paused_cyclic_gc(), closing(_sealed_texts(runtime.sink, digests, ids, missing)) as texts:
            _scan(projection, texts, load=load)
    except (ValueError, AttributeError):
        return None
    return projection.rows


def _selected_rows(runtime, ids, events, *, season_sources=None):
    """Rows found through segment keys. A key is a hint: a missing row proves nothing."""
    parts, whole, promised = [], True, []
    for start, values, keys in workers._keyed_segments(runtime, events):
        owners = _owners(keys, ids)
        if not owners:
            continue
        if start:
            with sporting_scope(runtime):
                if _event(runtime, values[0]) is not None:
                    return {}  # Not a week boundary, so the segment cannot be read alone.
        parts.append((start, values))
        whole = whole and len(_editions(keys)) == len(owners)
        promised += [key[len(_MATCH):] for key in keys if _owners((key,), ids)]
    if not parts:
        return {}
    sealed = _sealed_rows(runtime, ids, parts, promised) if len(ids) == 1 and sealed_matches.mode() else None
    if sealed and sealed_matches.mode() == "1":
        return sealed
    rows = _strict_rows(runtime, ids, parts, whole, few=len(promised) < workers.FEW_MATCHES)
    if sealed and sealed != rows:
        raise G2IntegrityError("Sealed matches differ from their strict decoding")
    if season_sources is not None and len(ids) > 1 and rows:
        # Record the full set of inputs the parent must verify on reuse,
        # including those read on separate connections.
        season_sources.extend(digest for _, values in parts for digest in values)
    return rows


def _strict_rows(runtime, ids, parts, whole, *, few):
    rows = workers.segment_rows(runtime, ids, parts) if whole and not few else None
    if rows is not None:
        return rows
    projection = _Projection(runtime, ids)
    digests = [digest for _, values in parts for digest in values]
    # The decoded slots are acyclic, and one Edition has only a few of them: do not trace them again and again.
    pause = paused_cyclic_gc() if len(ids) == 1 else nullcontext()
    if whole:
        with pause, closing(read_all(runtime.sink, digests)) as texts:
            _scan(projection, texts, load=lambda _, text, roster: _decode_event(text, roster))
    else:
        slots = _Slots(runtime, ids, digests)
        with pause, closing(iter(slots)) as events:
            _scan(projection, events, load=slots.load)
    return projection.rows


def _absent(ids, rows):
    return {eid: digest for eid, digest in ids.items() if eid not in rows}


def _window_events(runtime, wanted):
    events = runtime.windows["cp.events"]
    for event, digest in zip(events.objs, events.digests, strict=True):
        owners = {a.edition.edition_id for a in getattr(event, "authorities", ())}
        owners.update(m.edition_id for m in getattr(event, "scheduled", ()))
        owners.add(getattr(event, "tournament_id", None))
        selected = owners.intersection(wanted)
        if selected:
            yield digest, selected


def _window_digests(runtime, wanted):
    """Use the authenticated window, never a new encoding of a live object."""
    editions = runtime.windows["tour.editions"]
    for row, digest in zip(editions.objs, editions.digests, strict=True):
        if row.edition.edition_id in wanted:
            yield digest
    for digest, _ in _window_events(runtime, wanted):
        yield digest


def verify_window_sources(runtime, tournaments):
    """Recheck the window rows used by these completed tournaments.

    Projection still receives every original event. A shared slot is
    proved as a whole. A Draft may hold a previous week's saved slots
    alongside new rows. Its unfinished live tail cannot belong to a
    closed week and is outside this selection.
    """
    if not tournaments or getattr(runtime, "store", None) is None:
        return
    facts = archive_facts.archive_facts(runtime)
    for digest in _window_digests(runtime, {t.tournament_id for t in tournaments}):
        if digest in runtime.sink.pending:
            _read(runtime, digest)
        elif facts is None:
            archive_facts.prove_row(runtime.store, digest, None)
        else:
            facts.prove_row(runtime.store, digest)


def _window_rows(runtime, ids):
    projection = _Projection(runtime, ids)
    # Without the other tournaments of the window: each would be fingerprinted again for every click.
    with _closed_week(), active_writer(configured_writer(runtime.sink.store)):
        tournaments = runtime.cp.tournaments_for(ids)
        verify_window_sources(runtime, tournaments)
        projection.add(tournaments, runtime.cp.events)
    return projection.rows


def _held_rows(runtime, ids, season_sources):
    """Only reuse a mixed selection if every held Edition has proven event bodies."""
    with archive_facts.record_reads(runtime.store) as reads:
        rows = _window_rows(runtime, ids)
    required = set(ids.values())
    covered = set()
    for digest, owners in _window_events(runtime, ids):
        required.add(digest)
        covered.update(owners)
    if (rows.keys() == ids.keys() == covered and required <= reads.keys()
            and not any(t.tournament_id in ids for t in runtime.cp.competition_root.tournaments)):
        season_sources.extend(reads)
    else:
        season_sources.clear()
    return rows


def _project(runtime, ids, events, *, season_sources=None):
    """Strict evidence of exactly these closed Editions, in their given order."""
    if not ids:
        return {}
    rows = _selected_rows(runtime, ids, events, season_sources=season_sources)
    missing = _absent(ids, rows)
    if missing:
        # A closed Edition can keep its matches in the active window, as long
        # as an overlapping cross-week Edition is still open.
        held = _held_rows(runtime, missing, season_sources) if season_sources else _window_rows(runtime, missing)
        rows = {**rows, **held}
        missing = _absent(ids, rows)
    if missing:
        # The complete closed prefix decides, as in a full inspection.
        if season_sources is not None:
            season_sources.clear()
        rows = {**rows, **_project_tail(runtime, tuple(missing.values()), events)}
    return {eid: rows[eid] for eid in ids}


def deferred_state(state):
    """Parts of the Tour window that the overview only counts, as a Pydantic ``exclude``.

    A mid-season window holds every ranking since the oldest open Entry and the
    complete results of its commands, both of which no overview shows.
    """
    if state is None:
        return None
    return {"receipts": True, "rankings": set(range(len(state.rankings) - 1))}


def brief_command(value):
    """A Preview or result without the complete new state of the career.

    An Entry decision holds every private application so far, and a week
    transition the whole next ranking and all player states. The operator sees
    the published lists and the new week in the next overview; the Preview
    fingerprint still covers all of it.
    """
    if not enabled() or not isinstance(value, dict):
        return value
    if isinstance(value.get("impact"), dict):
        return {**value, "impact": brief_command(value["impact"])}
    if isinstance(value.get("target_week"), dict) and isinstance(value.get("ranking"), dict):
        return {**{key: item for key, item in value.items() if key not in _TRANSITION_STATE}, "deferred": {
            "ranking_rows": len(value["ranking"].get("rows", ())),
        }}
    entry = value.get("entry")
    if not isinstance(entry, dict) or not isinstance(entry.get("portfolio_result"), dict):
        return value
    kept = {key: item for key, item in entry.items() if key not in ("portfolio_result", "resolution")}
    return {**value, "entry": {**kept, "deferred": {
        "applications": len(entry["portfolio_result"].get("applications", ())),
        "changed": len(entry["portfolio_result"].get("changed", ())),
    }}}


def saved_part(runtime, name, build, source):
    """A part of the overview that shows only Saved data, read once per ``source(runtime)``.

    No unsaved step can change it and few Saves do, but each of them is followed
    by an overview. A changed source or a write by any other process ends its
    validity. Callers never change the value.
    """
    if not enabled():
        return build(runtime)
    source = (runtime.run_id, runtime.pointer_id, source(runtime),
              runtime.store.db.execute("PRAGMA data_version").fetchone()[0])
    if runtime.saved_parts is None or runtime.saved_parts[0] != source:
        runtime.saved_parts = source, {}
    parts = runtime.saved_parts[1]
    if name not in parts:
        parts[name] = build(runtime)
    return parts[name]


def _saved_authority(runtime, edition_id):
    segment = runtime._segment_element("tour.editions", "ed:" + edition_id)
    for digest in segment["elements"] if segment is not None else ():
        if json.loads(_read(runtime, digest))["edition"]["edition_id"] == edition_id:
            return digest
    raise G2IntegrityError("Confirmed Edition has no authenticated result")


def closed_edition(runtime, edition_id):
    """Strict evidence of one closed Edition of any opened Saved revision.

    The open career asks its own cache first, which survives a Save but no other
    write. A reader of an older revision has no such cache.
    """
    history = getattr(runtime, "closed_history", None)
    history = history() if history is not None else None
    if history is not None:
        text = history.evidence(runtime, edition_id)
        if text is not None:
            return json.loads(text)
    digest = _saved_authority(runtime, edition_id)
    return json.loads(_project(runtime, {edition_id: digest}, _directory(runtime, "cp.events"))[edition_id][0])


class ClosedSeasons(EditionInspection):
    """The Admin cache of one runtime, holding only the Editions asked for so far."""

    def __init__(self):
        super().__init__()
        self.catalog = {}  # edition ID: (authority digest, public row), in closing order
        self.offered = []  # (authority, projection) of Editions that just left the live Tour
        self.last_proof = None  # one Edition projected from this exact persisted event prefix
        self.last_season = None  # at most one complete selection of archived segments

    def offer(self, authority, projection):
        """The projection that the last overview made from the live objects of one Edition."""
        self.offered.append((authority, projection))

    def _adopt(self, runtime, catalog):
        """Rows of offered Editions that this very career has just closed.

        The closed authority names the exact fingerprint of the matches, which
        the projection was checked against. So an equal digest means an equal
        row. The overview may adopt it immediately. Opening a detail still
        needs proof that the archived matches are readable.
        """
        rows = {}
        for authority, (evidence, results) in self.offered:
            eid = authority.edition.edition_id
            if (authority.result_confirmed and eid in catalog and eid not in self.catalog
                    and runtime.digest_of(authority) == catalog[eid][0]):
                rows[eid] = _row(evidence, results)
        return rows

    def _read_catalog(self, runtime, editions, known):
        catalog = dict(known)
        for digest in editions[len(known):]:
            edition = json.loads(_read(runtime, digest))["edition"]
            eid = edition["edition_id"]
            if eid in catalog:
                raise G2IntegrityError("Duplicate closed Edition")
            catalog[eid] = digest, {"edition_id": eid, "name": edition["name"], "week": edition["week"]}
        return catalog

    def _synchronize(self, runtime, version):
        """Follow the closed directories. Rows survive only an append by this Admin."""
        try:
            self._follow(runtime, version)
        finally:
            self.offered = []  # only the overview that no longer showed them may adopt them

    def _current_prefix(self, runtime):
        return (runtime.closed["tour.editions"].base == len(self.editions)
                and runtime.closed["cp.events"].base == len(self.events))

    def _follow(self, runtime, version):
        same = self._same_source(runtime, version)
        if same and self._current_prefix(runtime):
            return
        editions = _directory(runtime, "tour.editions")
        events = _directory(runtime, "cp.events")
        extends = same and self._extends(editions, events)
        catalog = self._read_catalog(runtime, editions, self.catalog if extends else {})
        adopted = self._adopt(runtime, catalog) if extends else {}
        rows = {**self.rows, **adopted} if extends else {}
        self.install(runtime, version, editions, events, rows)
        self.catalog = catalog
        self.last_proof = None
        self.last_season = None

    def _season(self, season_index):
        return [eid for eid, (_, row) in self.catalog.items() if row["week"]["season_index"] == season_index]

    def _single(self, runtime, eid, *, checked=()):
        """Only this one persisted projection can be reused in either direction.

        Live offers and Draft projections can populate the overview without
        ever reading a stored slot. Even after Save they are not proofs.
        A season's other Editions must never become inputs to a single page.
        """
        if self.last_proof is not None and self.last_proof[0] == eid:
            _, row, reads = self.last_proof
            archive_facts.prove_reads(runtime.store, reads, already_read=checked)
        else:
            with archive_facts.record_reads(runtime.store) as reads:
                row = _project(runtime, {eid: self.catalog[eid][0]}, self.events)[eid]
            self.last_proof = eid, row, reads
        return row

    def _archived_season(self, runtime, ids):
        """Reuse only a proven selection at this exact Saved position.

        Strict segments may be complemented by held slots in the signed
        window. The parent proves every body before reuse, inflating any
        it has not verified itself. A full-prefix fallback never qualifies.
        """
        facts = archive_facts.archive_facts(runtime)
        if (facts is None or facts.verify or runtime.cp is not runtime.saved or runtime.state is not runtime.signed
                or runtime.cp_fp != runtime.header["checkpoint_fingerprint"]
                or runtime.tour_fingerprint != runtime.header["tour_fingerprint"]):
            return _project(runtime, ids, self.events)
        key = runtime.head_id, runtime.head_root, tuple(ids.items())
        if self.last_season is not None and self.last_season[0] == key:
            _, rows, sources = self.last_season
            if _directory(runtime, "cp.events") != self.events:
                raise G2IntegrityError("Closed events differ from the open history")
            for digest in sources:
                facts.prove_row(runtime.store, digest)
            return rows
        events = []
        rows = _project(runtime, ids, self.events, season_sources=events)
        self.last_season = (key, rows, tuple(dict.fromkeys((*ids.values(), *events)))) if events else None
        return rows

    def _load(self, runtime, wanted):
        if getattr(runtime, "store", None) is None:
            missing = {eid: self.catalog[eid][0] for eid in wanted if eid not in self.rows}
            if missing:
                self.rows.update(_project(runtime, missing, self.events))
            return
        # A physical read fault can appear after the catalogue was built.
        if _directory(runtime, "tour.editions") != self.editions:
            raise G2IntegrityError("Closed Editions differ from the open catalogue")
        ids = {eid: self.catalog[eid][0] for eid in wanted}
        if getattr(runtime.sink, "pending", None) or getattr(runtime, "pending", None):
            # A Draft may mix pending and persisted bodies.
            self.rows.update(_project(runtime, ids, self.events))
        elif len(wanted) == 1:
            self.rows[wanted[0]] = self._single(runtime, wanted[0])
        elif wanted:
            self.rows.update(self._archived_season(runtime, ids))

    def _refresh(self, runtime, version):
        self._synchronize(runtime, version)
        runtime.closed_history = weakref.ref(self)  # the Admin owns it and frees it before a Restore

    def evidence(self, runtime, edition_id):
        """Verified evidence text of one closed Edition, or ``None`` when this cache cannot answer.

        Only an Admin request may read a new catalogue. Until then a Saved page
        depends on its own Edition alone, even after this Admin appended data.
        """
        with self._unchanged(runtime) as version:
            if (not self._same_source(runtime, version) or not self._current_prefix(runtime)
                    or getattr(runtime.sink, "pending", None) or edition_id not in self.catalog):
                return None
            with archive_facts.record_reads(runtime.store) as checked:
                if (_saved_authority(runtime, edition_id) != self.catalog[edition_id][0]
                        or _directory(runtime, "cp.events") != self.events):
                    raise G2IntegrityError("Saved Edition differs from the open history")
            return self._single(runtime, edition_id, checked=checked)[0]

    def _compact(self, runtime, wanted):
        counted = counted_sources(runtime.state)
        evidence, contributions = {}, {}
        for eid in wanted:
            text, results = self.rows[eid]
            evidence[eid] = json.loads(text)
            append_contributions(contributions, results, runtime.state.week, counted)
        return evidence, contributions

    def _combine(self, runtime, view):
        if self.catalog.keys() & view["edition_evidence"].keys():
            raise G2IntegrityError("Edition is present in both closed and live history")
        seasons = {}
        for _, row in self.catalog.values():
            seasons.setdefault(row["week"]["season_index"], []).append(row)
        return {
            **view,
            "deferred_history": {
                "schema_version": "gen2_deferred_history.v2",
                "seasons": [{"season_index": index, "editions": rows} for index, rows in sorted(seasons.items())],
                # Evidence and point contributions of this view leave all these Editions out.
                "complete": not seasons,
                # The state of this view leaves these out; see deferred_state.
                "receipts": len(runtime.state.receipts),
                "earlier_rankings": max(0, len(runtime.state.rankings) - 1),
            },
        }

    @contextmanager
    def _unchanged(self, runtime):
        db = runtime.store.db
        if db.in_transaction:
            raise G2ConflictError("Cannot publish uncommitted Edition evidence")
        version = db.execute("PRAGMA data_version").fetchone()[0]
        yield version
        if db.execute("PRAGMA data_version").fetchone()[0] != version:
            self.source = None
            raise G2ConflictError("Saved history changed while reading Edition evidence")
        runtime._check_head()

    def detail(self, runtime, *, edition_id=None, season_index=None):
        """Verified evidence of one closed Edition or season, or ``None`` outside the history."""
        with self._unchanged(runtime) as version:
            self._synchronize(runtime, version)
            wanted = ([edition_id] if edition_id in self.catalog else []) if season_index is None else (
                self._season(season_index))
            if not wanted:
                return None
            self._load(runtime, wanted)
            evidence, contributions = self._compact(runtime, wanted)
        return {
            "schema_version": "gen2_closed_history.v1",
            "run_id": runtime.run_id,
            "branch_id": runtime.pointer_id,
            "saved_head_revision_id": runtime.head_id,
            "draft_version": runtime.draft_version,
            "checkpoint_fingerprint": runtime.cp_fp,
            "tour_fingerprint": runtime.tour_fingerprint,
            "editions": [self.catalog[eid][1] for eid in wanted],
            "edition_evidence": evidence,
            "contributions": contributions,
        }
