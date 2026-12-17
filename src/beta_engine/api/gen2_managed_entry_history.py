"""Historic Entry list links, grounded in an active Saved slot receipt."""

import re

from beta_engine.api.gen2_managed_viewer import _ID, ViewerUnavailable, _saved_view
from beta_engine.api.gen2_saved_entries import published_entries
from beta_engine.domain.tournaments.entry_portfolio import EntryPortfolioResult
from beta_engine.experiment_gen2 import native_entry_portfolio, native_qmain
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

_EDITION = re.compile(r"[A-Za-z0-9_.-]{3,80}")
_DECIDE = re.compile(r"native-portfolio:decide:([0-9]{1,9}):([1-8])")
_MAX_ROWS = 10
_MAX_HEADERS = 128
_MAX_STEPS = 128


def parse_entry_history_options(params):
    allowed = {"revision_id", "before_revision_id", "edition_id", "limit"}
    if set(params) - allowed or any(len(params.getlist(key)) != 1 for key in params):
        raise ValueError("Invalid Viewer Entry history selectors")
    revision, before = params.get("revision_id"), params.get("before_revision_id")
    edition = params.get("edition_id", "")
    if (not _EDITION.fullmatch(edition)
            or any(value is not None and not _ID.fullmatch(value) for value in (revision, before))
            or (before is not None and revision is None)):
        raise ValueError("A Viewer continuation must pin its Edition and Saved publication")
    limit = params.get("limit", str(_MAX_ROWS))
    if not re.fullmatch(r"[0-9]{1,2}", limit) or not 1 <= int(limit) <= _MAX_ROWS:
        raise ValueError("Viewer Entry history page limit exceeded")
    return {"edition_id": edition, "revision_id": revision, "before_revision_id": before, "limit": int(limit)}


def _entry_step(probe, edition, request):
    command = request.get("command")
    if command is None:  # Other signed commands (e.g. Edition drafting).
        return None
    if not isinstance(command, dict) or not isinstance(command.get("command_id"), str):
        raise G2IntegrityError("Invalid Saved Viewer command")
    command_id = command["command_id"]
    match = _DECIDE.fullmatch(command_id)
    if not match:
        return None
    week, slot = map(int, match.groups())
    data = command.get("data")
    if (not isinstance(data, dict) or command.get("action") != "resolve-live-entry" or data.get("schema_version") not in
            (native_entry_portfolio.SCHEMA, *native_entry_portfolio.FORECAST_SCHEMAS)
            or (data.get("stage"), data.get("ordinal"), data.get("edition_id")) != ("decide", slot, None)):
        raise G2IntegrityError("Mismatched Saved Viewer Entry decision")
    dates = edition.dates()
    if (not dates["main_open"].ordinal <= week <= dates["qualification_close"].ordinal
            or slot > edition.decision_slots_per_week):
        return None
    pilot = probe.native_qmain
    receipt = native_entry_portfolio.receipt(probe, command_id)
    entry = receipt.result.get("entry") if receipt else None
    if (not receipt or receipt.request != request or not isinstance(entry, dict)
            or (entry.get("portfolio"), entry.get("stage"), entry.get("week"), entry.get("ordinal"))
            != (pilot.fingerprint, "decide", week, slot)):
        raise G2IntegrityError("Missing or unrelated Saved Viewer Entry receipt")
    EntryPortfolioResult.model_validate_json(u_text(entry["portfolio_result"]))
    return week, slot


def viewer_entry_history(opened, *, edition_id, revision_id=None, before_revision_id=None, limit=_MAX_ROWS):
    def project(probe, active, anchor):
        result = {
            "schema_version": "gen2_managed_viewer_entry_history.v1",
            "run_id": probe.run_id,
            "viewer_branch_id": probe.pointer_id,
            "revision_id": probe.head_id,
            "edition_id": edition_id,
            "next_before_revision_id": None,
            "history_limited": False,
            "rows": [],
        }
        # Preserve the identical empty response for nonexistent or not yet
        # public Editions. Never offer a configured but unannounced Edition.
        _, public = published_entries(probe, edition_id)
        if public is None:
            if before_revision_id is not None:
                raise ViewerUnavailable("Entry history continuation is unavailable")
            return result
        edition = native_qmain.owned_edition(probe.native_qmain, edition_id)
        first_week = edition.dates()["main_open"].ordinal

        scanned_headers = scanned_steps = 0

        def at(index):
            nonlocal scanned_headers, scanned_steps
            header = active[index][2]
            steps = header["steps"]
            if scanned_headers >= _MAX_HEADERS or scanned_steps + len(steps) > _MAX_STEPS:
                return False, None
            scanned_headers += 1
            scanned_steps += len(steps)
            # If one atomic Save includes several applicable commands, only
            # its final list was public. Do not synthesize intermediate views.
            for digest in reversed(steps):
                raw = probe.store.get_json(digest)
                if not isinstance(raw, dict):
                    raise G2IntegrityError("Invalid Saved Viewer step")
                if (position := _entry_step(probe, edition, raw)) is not None:
                    return True, position
            return True, None

        start = anchor
        previous = None
        if before_revision_id is not None:
            cursor = next((i for i in range(anchor, len(active)) if active[i][0] == before_revision_id), None)
            if cursor is None:
                raise ViewerUnavailable("Entry history continuation is outside this Saved view")
            processed, previous = at(cursor)
            if not processed or previous is None:
                raise ViewerUnavailable("Entry history continuation is not a publication")
            start = cursor + 1

        rows = result["rows"]
        for i in range(start, len(active)):
            processed, position = at(i)
            if not processed:
                result["history_limited"] = True
                break
            if position is None:
                continue
            if previous is not None and position >= previous:
                raise G2IntegrityError("Saved Viewer Entry publications are not monotone")
            previous = position
            week, slot = position
            calendar = probe.clock.position_at_ordinal(week)
            rows.append({"revision_id": active[i][0], "season_index": calendar.season_index,
                         "week": calendar.season_week, "slot": slot})
            if (week, slot) == (first_week, 1):
                return result
            if len(rows) == limit:
                if i + 1 < len(active):
                    result["next_before_revision_id"] = active[i][0]
                return result
        if rows and result["history_limited"]:
            result["next_before_revision_id"] = rows[-1]["revision_id"]
        return result

    return _saved_view(opened, revision_id, project, with_lineage=True)
