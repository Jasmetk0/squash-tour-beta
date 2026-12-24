"""Paged Entry lists of the current Saved position, for the Admin.

The ordinary career view only carries Editions whose week is not over. This
module reads the others: a page of Editions with their counts, or a page of one
Edition's applications. Both use the same authenticated reads as the career
view, so a page is verified in full before any part of it is returned, and
nothing is stored or remembered between two reads.
"""

from beta_engine.application.calendar_tour_season_summary import native_tour_identities
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError

MAX_EDITIONS = 50
MAX_APPLICATIONS = 200


def _pilot(rt):
    if not isinstance(rt.native_qmain, portfolio.EntryPortfolio):
        raise ValueError("This career has no automatic Entry portfolio")
    return rt.native_qmain


def _rows(rt, specs):
    """One public row per Edition with its complete verified list, in the order of ``specs``."""
    inspection = portfolio.inspect_saved_entries(rt, include_applications=True, editions=specs)
    found = {row["edition_id"]: row for row in inspection.public["edition_lists"]}
    rows = []
    for spec in specs:
        row = found.get(spec.edition_id)
        if row is None:
            continue
        if row["draw_outcome"] is None and spec.week.ordinal < rt.signed.week.ordinal:
            raise G2IntegrityError("A past Edition lacks its Saved Draw")
        applications = row["applications"]
        rows.append(({
            "edition_id": spec.edition_id, "name": spec.name,
            "season_index": spec.week.season_index, "week": spec.week.week,
            "main": sum(app["origin"] == "main" for app in applications),
            "qualification": sum(app["origin"] == "qualification" for app in applications),
            "draw_outcome": row["draw_outcome"],
        }, applications))
    return rows


def past_page(rt, *, season=None, before=None, limit=20):
    """Editions of earlier weeks, newest first; ``before`` is the last Edition of the previous page."""
    if not 1 <= limit <= MAX_EDITIONS:
        raise ValueError("Entry list page limit exceeded")
    past = sorted((spec for spec in portfolio.past_editions(_pilot(rt), rt.signed.week.ordinal)
                   if season is None or spec.week.season_index == season),
                  key=lambda spec: (spec.week.ordinal, spec.edition_id), reverse=True)
    start = 0
    if before is not None:
        start = next((i for i, spec in enumerate(past, 1) if spec.edition_id == before), None)
        if start is None:
            raise ValueError("Entry list cursor is outside these past Editions")
    page = past[start:start + limit]
    rows = [row for row, _ in _rows(rt, page)] if page else []
    if len(rows) != len(page):
        raise G2IntegrityError("A past Edition lacks its Saved Draw")
    return {
        "season_index": season, "total_count": len(past), "offset": start, "editions": rows,
        "next_before_edition_id": page[-1].edition_id if start + len(page) < len(past) else None,
    }


def edition_page(rt, edition_id, *, offset=0, limit=MAX_APPLICATIONS):
    """One announced Edition's applications by display name; private priorities never show."""
    if not 1 <= limit <= MAX_APPLICATIONS:
        raise ValueError("Entry application page limit exceeded")
    specs = tuple(spec for spec in _pilot(rt).editions if spec.edition_id == edition_id)
    rows = _rows(rt, specs) if specs else []
    if not rows:
        raise ValueError("This Edition has no published Entry list")
    (row, applications), = rows
    if offset < 0 or offset > len(applications) or (applications and offset == len(applications)):
        raise ValueError("Entry application offset is outside this list")
    names = {pid: player.name for pid, player in native_tour_identities(rt.signed, rt.world).items()} if applications else {}
    ordered = sorted(applications, key=lambda app: (names.get(app["player_id"], "").casefold(), app["player_id"]))
    end = min(len(ordered), offset + limit)
    return {
        "edition": row, "offset": offset, "total_count": len(ordered),
        "next_offset": end if end < len(ordered) else None,
        "applications": [{**app, "display_name": names.get(app["player_id"])} for app in ordered[offset:end]],
    }
