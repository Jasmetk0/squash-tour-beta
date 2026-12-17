"""Saved public Entry read transport for the isolated Managed Gen II pilot."""

import re
from contextlib import closing

from beta_engine.api.gen2_managed_history import _names, _page
from beta_engine.api.gen2_saved_entries import published_entries
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_MAX_ROWS = 30


class ViewerUnavailable(ValueError):
    """The selected public view is not available on the supported Viewer Branch."""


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


def _entry_page(probe, edition_id, offset, limit):
    rows, publication = published_entries(probe, edition_id)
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



def _saved_view(opened, revision_id, project):
    """Use only the catalogue-backed, currently designated Saved Viewer Branch.

    The pilot registers only its opening Branch. If a distinct Viewer Branch
    ever appears, refuse rather than guessing that the opening Branch still
    owns public reads. Historical revisions cannot establish Viewer authority.
    """
    run, branch = opened.run.run_id, opened.run.branch_id
    with closing(L5Store.inspection_reader(opened.path, run, opened.file_identity)) as store:
        store.db.execute("BEGIN")
        try:
            head = store.branch_head(run, branch)
            lineage = store.authenticated_lineage(run, branch, expected_head=head)
            if any(row[2]["branch_id"] != branch for row in lineage):
                raise ViewerUnavailable("The managed Viewer Branch lineage is not supported")
            visible = tuple(_active_viewer_lineage(lineage))
            target = next((row for row in visible if row[0] == (revision_id or head[0])), None)
            if target is None:
                raise ViewerUnavailable("Saved view unavailable")
            with closing(L5Runtime(store, run, branch)) as current:
                current._load_head(semantic=True, head=head)
                if current.payload["run"]["viewer_branch_id"] != branch:
                    raise ViewerUnavailable("The designated Viewer Branch is not registered")
                if target[:2] == head:
                    result = project(current)
                else:
                    with closing(L5Runtime(store, run, branch)) as historical:
                        historical._load_head(semantic=True, head=target[:2])
                        result = project(historical)
        finally:
            store.db.execute("ROLLBACK")  # End the read snapshot, not an Admin Draft.
        store.assert_same_file()
        if store.branch_head(run, branch) != head:
            raise G2ConflictError("Viewer publication changed during the read")
    return result


def viewer_entries(opened, *, revision_id=None, edition_id=None, offset=0, limit=_MAX_ROWS):
    return _saved_view(opened, revision_id, lambda probe: _entry_page(probe, edition_id, offset, limit))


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
