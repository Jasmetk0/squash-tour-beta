"""Saved public publication read transport for the isolated Managed Gen II pilot."""

import re
from collections import OrderedDict
from contextlib import closing, contextmanager
from dataclasses import dataclass
from secrets import token_urlsafe
from time import monotonic

from starlette.datastructures import QueryParams

from beta_engine.api.gen2_managed_history import _names, _page
from beta_engine.api.gen2_saved_entries import (
    ShownEditions,
    published_entries,
    shown_entries,
)
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
)
from beta_engine.experiment_gen2 import strict_events
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import COMPACT_SNAPSHOT_BASE, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import FP_DOMAIN, L5Runtime
from beta_engine.experiment_gen2.saved_reader import enabled, load_shown, saved_reader

_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_MAX_ROWS = 30
_MAX_PUBLICATIONS = 10
_MAX_PUBLICATION_SCAN = 128
_PUBLICATION_SCAN_TOKEN = re.compile(r"[A-Za-z0-9_-]{32}")
_PUBLICATION_SCAN_TTL = 600
_MAX_PUBLICATION_SCAN_TOKENS = 128


class ViewerUnavailable(ValueError):
    """The selected public view is not available on the supported Viewer Branch."""


class ViewerContinuationExpired(ViewerUnavailable):
    """A bounded read ticket can no longer resume this Saved Viewer view."""


@dataclass(frozen=True, slots=True)
class _ScanCursor:
    scope: tuple[str, str, str, str]
    offset: int
    check_revision: str
    check_position: tuple[int, str]
    expires: float


class RankingHistoryScans:
    """Small per-app in-memory capability cache; never part of a Saved career."""

    def __init__(self):
        self._cursors: OrderedDict[str, _ScanCursor] = OrderedDict()

    @staticmethod
    def _scope(probe):
        return probe.run_id, probe.pointer_id, probe.head_id, probe.head_root

    def issue(self, probe, offset, revision_id, position):
        now = monotonic()
        for expired, cursor in tuple(self._cursors.items()):
            if cursor.expires <= now:
                del self._cursors[expired]
        token = token_urlsafe(24)
        while token in self._cursors:
            token = token_urlsafe(24)
        self._cursors[token] = _ScanCursor(
            self._scope(probe), offset, revision_id, position, now + _PUBLICATION_SCAN_TTL,
        )
        while len(self._cursors) > _MAX_PUBLICATION_SCAN_TOKENS:
            self._cursors.popitem(last=False)
        return token

    def resolve(self, probe, token):
        cursor = self._cursors.get(token)
        if cursor is None:
            raise ViewerContinuationExpired("Viewer ranking history continuation expired")
        if cursor.expires <= monotonic():
            del self._cursors[token]
            raise ViewerContinuationExpired("Viewer ranking history continuation expired")
        if cursor.scope != self._scope(probe):
            raise ViewerContinuationExpired("Viewer ranking history continuation expired")
        self._cursors.move_to_end(token)
        return cursor


def _parse_options(params, *, entries):
    allowed = {"revision_id", "offset", "limit"}
    if entries:
        allowed.add("edition_id")
    if set(params) - allowed or any(len(params.getlist(key)) != 1 for key in params):
        raise ValueError("Invalid Viewer selectors")
    revision, edition = params.get("revision_id"), params.get("edition_id")
    if ((revision is not None and not _ID.fullmatch(revision))
            or (edition is not None and not re.fullmatch(r"[A-Za-z0-9_.-]{3,80}", edition))):
        raise ValueError("Invalid Viewer identity")
    values = {}
    for key in ("offset", "limit"):
        if key in params:
            if not re.fullmatch(r"[0-9]{1,9}", params[key]):
                raise ValueError("Invalid Viewer page")
            values[key] = int(params[key])
    if not 1 <= values.get("limit", _MAX_ROWS) <= _MAX_ROWS:
        raise ValueError("Viewer page limit exceeded")
    result = {"revision_id": revision, **values}
    if entries:
        result["edition_id"] = edition
    return result


def parse_entry_options(params):
    return _parse_options(params, entries=True)


def parse_ranking_options(params):
    return _parse_options(params, entries=False)


def parse_player_options(params):
    # Every page after the first and every exact selection identifies one
    # Saved revision explicitly. Never mix a new head with an old selection.
    player_id = params.get("player_id")
    page_params = QueryParams([(key, value) for key, value in params.multi_items()
                               if key != "player_id"])
    if len(params.getlist("player_id")) > 1:
        raise ValueError("Invalid Viewer player selector")
    options = _parse_options(page_params, entries=False)
    if player_id is not None:
        if (not 1 <= len(player_id) <= 128 or not player_id.isprintable()
                or "offset" in page_params or "limit" in page_params):
            raise ValueError("Invalid exact Viewer player selector")
    if (player_id is not None or options.get("offset", 0) > 0) and options["revision_id"] is None:
        raise ValueError("Viewer player selection requires a Saved revision")
    return {**options, "player_id": player_id}


def parse_ranking_history_options(params, *, continuation=None):
    allowed = {"revision_id", "before_revision_id", "limit"}
    if set(params) - allowed or any(len(params.getlist(key)) != 1 for key in params):
        raise ValueError("Invalid Viewer ranking history selectors")
    revision, before = params.get("revision_id"), params.get("before_revision_id")
    if (any(value is not None and not _ID.fullmatch(value) for value in (revision, before))
            or (before is not None and revision is None)
            or (continuation is not None and (revision is None or before is not None
                                               or not _PUBLICATION_SCAN_TOKEN.fullmatch(continuation)))):
        raise ValueError("A Viewer continuation must pin its Saved revision")
    limit = params.get("limit", str(_MAX_PUBLICATIONS))
    if not re.fullmatch(r"[0-9]{1,2}", limit) or not 1 <= int(limit) <= _MAX_PUBLICATIONS:
        raise ValueError("Viewer ranking history page limit exceeded")
    return {"revision_id": revision, "before_revision_id": before, "limit": int(limit), "continuation": continuation}


def viewer_publication(probe, edition_id):
    return (shown_entries if enabled() else published_entries)(probe, edition_id)


def _entry_page(probe, edition_id, offset, limit):
    if edition_id is None and enabled():
        # Only the open Admin tracks external writes between requests. A fresh
        # inspection connection must authenticate its own page of decisions.
        rows, publication = ShownEditions(probe, reuse=probe.store.writable), None
    else:
        rows, publication = viewer_publication(probe, edition_id)
    if edition_id is not None:
        names = _names(probe) if rows else {}
        rows = [{**row, "display_name": names.get(row["player_id"])}
                for row in sorted(rows, key=lambda row: (names.get(row["player_id"], "").casefold(),
                                                        row["player_id"]))]
    part, page = _page(len(rows), offset, limit)
    return {
        "schema_version": "gen2_managed_viewer_entries.v1",
        "run_id": probe.run_id,
        "viewer_branch_id": probe.pointer_id,
        "revision_id": probe.head_id,
        "edition_id": edition_id,
        "publication": publication,
        **page,
        "rows": rows[part],
    }


def _active_viewer_lineage(lineage):
    """Exclude superseded futures without deleting their Admin/audit history."""
    indices = {row[0]: i for i, row in enumerate(lineage)}
    i = 0
    while i < len(lineage):
        row = lineage[i]
        header = row[2]
        yield row
        if header["kind"] != "branch_restore_saved_revision":
            i += 1
            continue
        change = header["change_summary"]
        target = indices.get(change["target_saved_revision_id"])
        same_state = ("top", "components", "summary", "tour_fingerprint", "checkpoint_fingerprint")
        if (target is None or target <= i or header["steps"]
                or change["previous_head_revision_id"] != header["parent_revision_id"]
                or any(header[k] != lineage[target][2][k] for k in same_state)):
            raise G2IntegrityError("Viewer Restore does not bind its previous Saved target")
        i = target



def _sporting_run_id(opened) -> str:
    return getattr(opened, "sporting_run_id", None) or opened.run.run_id


@contextmanager
def _viewer_probe(opened, store, head, target, *, compact_owner=None):
    """The visible revision ``target`` of the lineage under ``head``, for one page."""
    run, branch = _sporting_run_id(opened), opened.run.branch_id
    sporting_branch = compact_owner or branch
    career = getattr(opened, "career", None)

    def designated(probe):
        saved_viewer = probe.payload["run"]["viewer_branch_id"]
        if saved_viewer == branch:
            return
        # A compact base binds its selected pointer to this local opening
        # Branch while retaining the source's immutable sporting payload.
        if compact_owner is not None:
            retained = store.db.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (saved_viewer,)).fetchone()
            if retained is None:
                return
        raise ViewerUnavailable("The designated Viewer Branch is not registered")

    if (career is not None and (career.run_id, career.pointer_id, career.branch_id) == (run, branch, sporting_branch)
            and (career.head_id, career.head_root) == head and not career.store.db.in_transaction):
        # The open Admin career already holds this HEAD, or keeps a reader of the revision.
        # Its unsaved Draft never answers: then the reader loads the Saved HEAD.
        designated(career)
        with saved_reader(career, sporting_branch, branch, target) as probe:
            yield probe
        return
    pointer = {"pointer": branch} if compact_owner is not None else {}
    with closing(L5Runtime(store, run, sporting_branch, **pointer)) as current:
        # Every page is a new load. The last one, or the open Admin, has decoded nearly the same events.
        owner = strict_events.career_of(opened, run)
        current.decoded_before = strict_events.kept(owner)
        strict_events.forget()  # a load that fails leaves nothing to the next page
        load_shown(current, head)
        strict_events.keep(owner, current)
        designated(current)
        if target == head:
            yield current
            return
        with closing(L5Runtime(store, run, sporting_branch, **pointer)) as historical:
            historical.decoded_before = strict_events.kept(owner)
            historical.borrows_heap = current.borrows_heap  # its close leaves the kept events alone
            load_shown(historical, target, ancestor=True)
            yield historical


def _saved_view(opened, revision_id, project, *, with_lineage=False):
    """Use only the catalogue-backed, currently designated Saved Viewer Branch.

    The pilot registers only its opening Branch. If a distinct Viewer Branch
    ever appears, refuse rather than guessing that the opening Branch still
    owns public reads. Historical revisions cannot establish Viewer authority.
    """
    run, branch = _sporting_run_id(opened), opened.run.branch_id
    with closing(L5Store.inspection_reader(opened.path, run, opened.file_identity)) as store:
        store.db.execute("BEGIN")
        try:
            head = store.branch_head(run, branch)
            lineage = store.authenticated_lineage(run, branch, expected_head=head)
            if any(row[2]["branch_id"] != branch for row in lineage):
                raise ViewerUnavailable("The managed Viewer Branch lineage is not supported")
            root = lineage[-1][2]
            compact_owner = root["sporting_branch_id"] if root["kind"] == COMPACT_SNAPSHOT_BASE else None
            visible = tuple(_active_viewer_lineage(lineage))
            target_index = next((i for i, row in enumerate(visible) if row[0] == (revision_id or head[0])), None)
            if target_index is None:
                raise ViewerUnavailable("Saved view unavailable")
            target = visible[target_index]
            args = (visible, target_index) if with_lineage else ()
            with _viewer_probe(opened, store, head, target[:2], compact_owner=compact_owner) as probe:
                result = project(probe, *args)
        finally:
            store.db.execute("ROLLBACK")  # End the read snapshot, not an Admin Draft.
        store.assert_same_file()
        if store.branch_head(run, branch) != head:
            raise G2ConflictError("Viewer publication changed during the read")
    return result


def viewer_entries(opened, *, revision_id=None, edition_id=None, offset=0, limit=_MAX_ROWS):
    return _saved_view(opened, revision_id, lambda probe: _entry_page(probe, edition_id, offset, limit))


def _player_page(probe, *, player_id, offset, limit):
    """Project public identities at the authenticated Saved lifecycle boundary.

    The prospect source can include future births; only lifecycle membership
    authorizes a row. Do not recover identities from receipts or use a live
    roster, and never serialize sporting records into the public response.
    """
    from beta_engine.application.viewer_people_read_model import _prospect_identity

    world, state, cp = probe.world, probe.signed, probe.cp
    life = probe.lifecycle.get(state.week.ordinal)
    owner = (probe.run_id, probe.pointer_id)
    if (world is None or life is None or life.week != state.week or cp.week != state.week
            or (world.run_id, world.branch_id) != owner
            or (life.run_id, life.branch_id) != owner
            or (cp.run_id, cp.branch_id) != owner
            or life.source_initial_world_fingerprint != world.fingerprint
            or cp.source_initial_world_fingerprint != life.source_initial_world_fingerprint
            or state.lifecycle_fingerprint != life.fingerprint):
        raise G2IntegrityError("Viewer population does not bind the Saved Week")
    ids = tuple(p.player_id for p in life.players)
    sporting = tuple(p.player_id for p in cp.players)
    if ids != tuple(sorted(set(ids))) or ids != sporting:
        raise G2IntegrityError("Viewer lifecycle and sporting populations differ")

    initial = {p.player_id: (p.name, p.country_code) for p in world.players}
    prospects = _prospect_identity(probe.source)
    if len(initial) != len(world.players) or initial.keys() & prospects.keys():
        raise G2IntegrityError("Viewer population has conflicting identities")
    identities = {**initial, **prospects}
    if not set(ids).issubset(identities):
        raise G2IntegrityError("Viewer population lacks its Saved identity")
    selected = life.players
    if player_id is not None:
        selected = tuple(p for p in selected if p.player_id == player_id)
        if not selected:
            raise ViewerUnavailable("Saved player unavailable")
    part, page = _page(len(selected), offset, limit)
    rows = []
    for player in selected[part]:
        name, country = identities[player.player_id]
        if not isinstance(name, str) or not name or not isinstance(country, str) or len(country.strip()) != 3:
            raise G2IntegrityError("Invalid Saved public identity")
        entry = getattr(player, "tour_entry_week", None)
        rows.append({
            "player_id": player.player_id, "display_name": name,
            "country_code": country.strip().upper(), "age": player.age, "status": player.status,
            "tour_entry_season_index": entry.season_index if entry is not None else None,
            "tour_entry_week": entry.week if entry is not None else None,
        })
    return {
        "schema_version": "gen2_managed_viewer_players.v1",
        "run_id": probe.run_id,
        "viewer_branch_id": probe.pointer_id,
        "revision_id": probe.head_id,
        "week": {"season_index": state.week.season_index, "week": state.week.week},
        "player_id": player_id,
        **page,
        "rows": rows,
    }


def viewer_players(opened, *, revision_id=None, player_id=None, offset=0, limit=_MAX_ROWS):
    return _saved_view(opened, revision_id, lambda probe: _player_page(
        probe, player_id=player_id, offset=offset, limit=limit,
    ))


def viewer_ranking(opened, *, revision_id=None, offset=0, limit=_MAX_ROWS):
    def project(probe):
        # The signed active window always retains its current weekly Official
        # Ranking. Closing Rankings and unpublished results are not a fallback.
        snapshot = probe.signed.rankings[-1] if probe.signed.rankings else None
        rows = snapshot.rows if snapshot is not None else ()
        part, page = _page(len(rows), offset, limit)
        names = _names(probe) if rows[part] else {}
        return {
            "schema_version": "gen2_managed_viewer_ranking.v1",
            "run_id": probe.run_id,
            "viewer_branch_id": probe.pointer_id,
            "revision_id": probe.head_id,
            "ranking_week": ({"season_index": snapshot.week.season_index, "week": snapshot.week.week}
                             if snapshot is not None else None),
            **page,
            "rows": [{"rank": row.rank, "player_id": row.player_id, "display_name": names.get(row.player_id),
                      "points": row.points} for row in rows[part]],
        }

    return _saved_view(opened, revision_id, project)

def _ranking_manifest_position(probe, header):
    manifest = probe.store.get_json(header["components"][TOUR_KEY])
    if not isinstance(manifest, dict) or not isinstance(manifest.get("frame"), dict):
        raise G2IntegrityError("Invalid Viewer ranking manifest")
    frame = manifest["frame"]
    if (manifest["kind"] != FP_DOMAIN["tour"] or frame["run_id"] != probe.run_id
            or frame["branch_id"] != probe.branch_id):
        raise G2IntegrityError("Foreign Viewer ranking manifest")
    week = frame["week"]
    if not isinstance(week, dict):
        raise G2IntegrityError("Invalid Viewer ranking Week")
    season, number = week["season_index"], week["week"]
    if type(season) is not int or type(number) is not int:
        raise G2IntegrityError("Invalid Viewer ranking Week")
    ordinal = probe.clock.ordinal(season, number)
    tail = manifest["seqs"]["tour.rankings"]["window"]
    if not isinstance(tail, list) or not tail or not isinstance(tail[-1], str):
        raise G2IntegrityError("Missing Saved weekly ranking")
    return ordinal, tail[-1]


def _publication_row(probe, revision, position):
    ordinal, digest = position
    snapshot = CalendarOfficialRankingSnapshot.model_validate_json(probe.store.get_blob(digest))
    if ((snapshot.run_id, snapshot.branch_id) != (probe.run_id, probe.branch_id)
            or probe.clock.ordinal(snapshot.week.season_index, snapshot.week.week) != ordinal):
        raise G2IntegrityError("Viewer ranking publication does not match its Saved Week")
    return {"revision_id": revision, "season_index": snapshot.week.season_index, "week": snapshot.week.week}


def viewer_ranking_history(opened, *, revision_id=None, before_revision_id=None, limit=_MAX_PUBLICATIONS,
                           continuation=None, scans=None):
    """Offer one canonical earliest Saved revision per actually published Week."""
    if continuation is not None and (scans is None or revision_id is None or before_revision_id is not None):
        raise ViewerContinuationExpired("Viewer ranking history continuation expired")

    def project(probe, active, anchor):
        # The authenticated chain supplied by _saved_view is newest-first and
        # skips each abandoned Restore future. Validate every scanned edge; a
        # reversion (or differing signed weekly ranking within a Week) is not
        # ordinary native play and must not become a public navigation link.
        def at(index):
            return _ranking_manifest_position(probe, active[index][2])

        def check(newer, older):
            if newer[0] < older[0] or (newer[0] == older[0] and newer[1] != older[1]):
                raise G2IntegrityError("Viewer ranking history is not monotone")

        i = anchor
        if continuation is not None:
            resume = scans.resolve(probe, continuation)
            i = anchor + resume.offset
            if resume.offset <= 0 or i >= len(active) or active[i][0] != resume.check_revision:
                raise ViewerContinuationExpired("Viewer ranking history continuation expired")
            following = at(i)
            if following != resume.check_position:
                raise G2IntegrityError("Viewer ranking scan proof no longer matches its Saved position")
        elif before_revision_id is not None:
            i = next((j for j in range(anchor, len(active)) if active[j][0] == before_revision_id), None)
            if i is None:
                raise ViewerUnavailable("Ranking continuation is outside this Saved view")
            previous = at(i)
            i += 1
            if i >= len(active):
                raise ViewerUnavailable("Ranking continuation has no earlier publication")
            following = at(i)
            check(previous, following)
            if previous[0] == following[0]:
                raise ViewerUnavailable("Ranking continuation must use a publication boundary")
        else:
            following = at(i)
            current = probe.signed.rankings[-1]
            if probe.clock.ordinal(current.week.season_index, current.week.week) != following[0]:
                raise G2IntegrityError("Viewer ranking anchor does not match its Saved Week")

        start = i
        scanned, rows = (2 if before_revision_id is not None else 1), []
        while i < len(active):
            here = following
            if i + 1 == len(active):
                following = None
            else:
                if scanned >= _MAX_PUBLICATION_SCAN:
                    break
                following = at(i + 1)
                scanned += 1
                check(here, following)
            if following is None or here[0] != following[0]:
                rows.append(_publication_row(probe, active[i][0], here))
            i += 1
            if len(rows) == limit:
                break
        remaining = i < len(active)
        limited = remaining and len(rows) < limit and scanned >= _MAX_PUBLICATION_SCAN
        # A ticket records the first not-yet-consumed row, whose preceding
        # edges this request actually verified. It never names that row publicly.
        resume_token = (scans.issue(probe, i - anchor, active[i][0], following)
                        if scans is not None and limited and i > start else None)
        return {
            "schema_version": "gen2_managed_viewer_ranking_history.v1",
            "run_id": probe.run_id,
            "viewer_branch_id": probe.pointer_id,
            "revision_id": probe.head_id,
            "next_before_revision_id": rows[-1]["revision_id"] if rows and remaining else None,
            "history_limited": limited,
            "scan_continuation": resume_token,
            "rows": rows,
        }

    return _saved_view(opened, revision_id, project, with_lineage=True)
