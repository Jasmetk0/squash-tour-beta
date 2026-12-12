"""EXPERIMENT — DO NOT MERGE. Reconstruct a season on a legacy Saved Run, read-only.

No new marker, attestation, snapshot, draft recovery or replay anchor. A
projection is never returned by the archival or Official ranking readers.
"""

from __future__ import annotations

from beta_engine.domain.rankings.calendar_official import CalendarRankingWeek
from beta_engine.domain.rankings.calendar_season_closing import calculate_calendar_season_closing
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourReceipt,
    CalendarTourTransition,
    effective_policy,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from beta_engine.experiment_gen2.saved_rankings import _History, _Sequence
from beta_engine.experiment_gen2.season_archive import KEY, _players, _results
from beta_engine.experiment_gen2.season_results import _project


def _find_transition(reader, header, command_id, action):
    """The first step must operate on an existing, complete outgoing Save."""
    seen = set()
    while header["parent_revision_id"] is not None:
        rid = header["revision_id"]
        if rid in seen:
            raise G2IntegrityError("Cycle in Saved season history")
        seen.add(rid)
        if header["steps"]:
            request = reader.get_json(header["steps"][0])
            command = request["command"]
            if command["command_id"] == command_id:
                if (command["action"] != action
                        or command["expected_saved_head"] != header["parent_revision_id"]):
                    raise G2IntegrityError("Transition does not use this Saved predecessor")
                return header, request
        header = reader.read_header(header["run_id"], header["parent_revision_id"], header["parent_root"])
    raise ValueError("No complete outgoing Save immediately before the recorded transition")


def _from_saved(reader, source, season, head, publication_week=None):
    history = _History(reader, head)
    directory = reader.get_json(head["summary"])
    if KEY in directory:
        raise ValueError("Run opted into archived rankings. Use the archive reader")
    width = history.clock.weeks_per_year
    if publication_week is not None and (type(publication_week) is not int or not 2 <= publication_week <= width):
        raise ValueError("An in-season publication needs a preceding week on this calendar")
    completed = publication_week - 1 if publication_week is not None else width
    last = history.clock.ordinal(season, completed)
    if not history.first <= last < history.last:
        if publication_week is not None:
            raise ValueError("No Saved publication for this week")
        raise ValueError("No Saved Season Transition for this season")
    out, incoming = history.snapshot(last), history.snapshot(last + 1)
    link = CalendarTourTransition.model_validate_json(
        reader.get_blob(history.transitions.digest(last - history.first)))
    action = "transition" if publication_week is not None else "season-transition"
    successor, request = _find_transition(reader, head, link.command_id, action)
    base = successor["parent_revision_id"], successor["parent_root"]
    rt = L5Runtime(reader, source.run_id, source.branch_id, pointer=source.pointer_id)
    try:
        # Read the exact pre-transition revision, never the active Working Draft.
        rt._replay = True
        rt._load_head(semantic=False, head=base)
        command = request["command"]
        if (rt.cp.week.ordinal != last or rt.state.week != rt.cp.week or rt.state.rankings[-1] != out
                or effective_policy(rt.state, rt.cp.week).ranking != out.policy
                or rt.cp_fp != command["expected_checkpoint_fingerprint"]
                or rt.tour_fingerprint != command["expected_tour_fingerprint"]):
            raise G2IntegrityError("Projection cannot establish the exact outgoing state")
        index = rt.receipts_total()
        receipts = _Sequence(reader, "tour.receipts", directory, history.tour)
        receipt = CalendarTourReceipt.model_validate_json(reader.get_blob(receipts.digest(index)))
        if (receipt.command_id != link.command_id or receipt.request != request
                or receipt.result["impact"]["ranking_fingerprint"] != incoming.fingerprint
                or "season_closure" in receipt.result["impact"]):
            raise G2IntegrityError("Projection differs from the accepted transition")
        results = tuple(_results(rt))
        current = [r for r in results if r.completed_week.season_index == season and r.ranked]
        if any(r.completed_week.week > completed for r in current):
            raise G2IntegrityError("A future result is present at the requested cut")
        facts = {
            "run_id": source.run_id, "branch_id": source.branch_id, "season_index": season,
            "receipt_index": index, "outgoing_policy": out.policy.model_dump(mode="json"),
            "ranked_editions": len({r.edition_id for r in current}), "awards": len(current),
            "awarded_points": sum(r.points for r in current),
            "last_week_awards": sum(r.completed_week.week == width for r in current),
        }
        basis = {
            "mode": "reconstructed_from_saved_transition", "outgoing_revision": base[0],
            "outgoing_root": base[1], "transition_revision": successor["revision_id"],
            "command_id": link.command_id, "last_official": out.fingerprint,
            "next_official": incoming.fingerprint,
        }
        if publication_week is not None:
            facts["outgoing_policy"] = incoming.policy.model_dump(mode="json")
            basis["mode"] = "official_opening_publication"
            return _project(reader, rt.header, facts, incoming.model_dump(mode="json"),
                            reconstruction=basis, publication_week=publication_week)
        ranking = calculate_calendar_season_closing(
            calendar=rt.clock, completed_week=CalendarRankingWeek(season_index=season, week=width),
            policy=out.policy, players=_players(rt), results=results, previous=out,
        )
        return _project(reader, rt.header, facts, ranking, reconstruction=basis)
    finally:
        rt.close()


def _read(store, source, season_index, publication_week):
    if type(season_index) is not int or season_index < 0:
        raise ValueError("Invalid season index")
    if source.run_id != store.run_id:
        raise G2IntegrityError("Foreign Run")
    store.assert_same_file()
    reader = store.fresh_reader()
    try:
        reader.db.execute("BEGIN")
        if reader.branch_head(source.run_id, source.pointer_id) != (source.revision_id, source.root):
            raise G2ConflictError("Saved season projection HEAD moved")
        header = reader.read_header(source.run_id, source.revision_id, source.root)
        if (header["branch_id"], header["sporting_branch_id"]) != (source.pointer_id, source.branch_id):
            raise G2IntegrityError("Foreign Branch")
        result = _from_saved(reader, source, season_index, header, publication_week)
        reader.assert_same_file()
        return result
    finally:
        reader.close()


def reconstruct_season_results(store, source, season_index):
    """Explicit legacy projection. A broken or missing archive never triggers this automatically."""
    return _read(store, source, season_index, None)


def read_published_results(store, source, season_index, publication_week):
    """Return the opening ranking and only the results through the preceding Saved week."""
    if type(publication_week) is not int:
        raise ValueError("Invalid publication week")
    return _read(store, source, season_index, publication_week)
