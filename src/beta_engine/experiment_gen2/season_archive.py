"""EXPERIMENT — DO NOT MERGE. Outgoing-policy archive for opt-in L5 migrations.

Only a real Season Transition can stage a marker. Publication of W1 continues
to use the original Official ranking path. This archive is not an Entry source.
"""

from __future__ import annotations

import json

from beta_engine.domain.rankings.calendar_official import CalendarRankingResult, CalendarRankingWeek
from beta_engine.domain.rankings.calendar_season_closing import calculate_calendar_season_closing
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    edition_results,
    effective_policy,
    professional_ranking_players,
    ranking_players,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

KEY = "season_archive"
SUMMARY = "g2.l5.summary.seasons.v1"
LEGACY = "g2.l5.summary.v1"


def binds_fax_draws(content):
    """FAX v4 adopts a future Saved root. Archive markers would change that root.

    Existing Saves remain readable. Block only a new incompatible pairing at
    migration, before any destination is opened, even before the first notice.
    """
    versions = (content.get("run_package_state") or {}).get("state", {}).get("package_versions", ())
    return "experiment_gen2_fax" in content or any(
        item.get("provenance", {}).get("adapter") in {"experiment.gen2.fax-w13.v1", "experiment.gen2.fax-chain.v1"}
        for item in versions
    )


def summary_kind(summary):
    # Old readers must fail closed instead of silently omitting the next marker.
    return SUMMARY if KEY in summary else LEGACY


def _results(rt):
    """Include every source, including expired and Best-N-excluded results.

    The short list in summary['ranking_results'] is insufficient for proving
    the inputs of a historical Closing Ranking.
    """
    for digest in rt.closed["tour.results"].element_digests(rt.sink):
        group = rt.sink.get_json(digest)
        if group["calendar"] != rt.clock.to_metadata():
            raise G2IntegrityError("Cannot reinterpret closed results on a different calendar")
        for record in group["results"]:
            row = CalendarRankingResult.model_validate_json(u_text(record))
            if row.edition_id != group["edition_id"]:
                raise G2IntegrityError("Closing result has a foreign Edition")
            yield row

    tournaments = {t.tournament_id: t for t in rt.cp.tournaments}
    for authority in rt.state.editions:
        if authority.edition.week.ordinal > rt.cp.week.ordinal:
            continue
        if not authority.result_confirmed:
            raise G2IntegrityError("Open Edition at season closure")
        yield from edition_results(authority, tournaments[authority.edition.edition_id])


def _players(rt):
    life = rt.lifecycle[rt.cp.week.ordinal]
    retired = tuple(p.player_id for p in life.players if p.status == "retired")
    if life.policy.requires_turn_pro:
        return professional_ranking_players(life, retired=retired)
    current = tuple(s for a in rt.state.editions for s in a.submissions)
    return ranking_players(rt.state, rt.all_submissions(current), retired=retired)


def prepare(rt, command_id):
    """Pure with respect to the Run. Read the outgoing state before _accept."""
    position = rt.cp.week
    directory = rt.summary[KEY]
    if (position.week != rt.clock.weeks_per_year or position != rt.state.week
            or position.season_index != directory["start"] + len(directory["entries"])
            or position.season_index + 1 >= rt.clock.season_count):
        raise G2IntegrityError("Expected the next ordinary Season Transition")
    previous = rt.state.rankings[-1]
    policy = effective_policy(rt.state, position).ranking
    week = CalendarRankingWeek(season_index=position.season_index, week=position.week)
    if previous.week != week or previous.policy != policy:
        raise G2IntegrityError("Closing policy differs from the outgoing Official week")
    results = tuple(_results(rt))
    ranking = calculate_calendar_season_closing(
        calendar=rt.clock, completed_week=week, policy=policy,
        players=_players(rt), results=results, previous=previous,
    )
    current = [r for r in results if r.completed_week.season_index == position.season_index and r.ranked]
    facts = {
        "schema_version": "g2.l5.season_closure.v1",
        "run_id": rt.run_id, "branch_id": rt.branch_id, "season_index": position.season_index,
        "command_id": command_id, "base_revision_id": rt.head_id, "base_root": rt.head_root,
        "step": len(rt.pending) + 1, "receipt_index": rt.receipts_total(),
        "source_checkpoint": rt.cp_fp, "source_tour": rt.tour_fingerprint,
        "outgoing_policy": policy.model_dump(mode="json"),
        "last_official": previous.fingerprint, "closing_fingerprint": ranking["fingerprint"],
        "ranked_editions": len({r.edition_id for r in current}), "awards": len(current),
        "awarded_points": sum(r.points for r in current),
        "last_week_awards": sum(r.completed_week.week == position.week for r in current),
    }
    marker = {**facts, "fingerprint": canonical_hash(facts)}
    return marker, u_text(ranking)


def stage(rt, candidate):
    """In-memory only. L5 flushes the blob and seals its digest on explicit Save."""
    marker, text = candidate
    digest = rt.sink.put_blob(text)
    if rt._replay and rt.store.get_blob(digest) != text:
        raise G2IntegrityError("Replayed Closing Ranking differs from the Saved bytes")
    rt.summary[KEY]["entries"].append({"marker": marker, "ranking": digest})


def _check_marker(marker, run_id, branch_id, index):
    if (marker["schema_version"] != "g2.l5.season_closure.v1"
            or (marker["run_id"], marker["branch_id"], marker["season_index"]) != (run_id, branch_id, index)
            or canonical_hash({k: v for k, v in marker.items() if k != "fingerprint"}) != marker["fingerprint"]):
        raise G2IntegrityError("Season Closure Marker differs from its source")


def _check_ranking(text, marker):
    ranking = json.loads(text)
    if (ranking["schema_version"] != "calendar_season_closing_ranking.v1"
            or (ranking["run_id"], ranking["branch_id"]) != (marker["run_id"], marker["branch_id"])
            or ranking["completed_week"]["season_index"] != marker["season_index"]
            or ranking["predecessor_official_fingerprint"] != marker["last_official"]
            or ranking["policy"] != marker["outgoing_policy"]
            or ranking["fingerprint"] != marker["closing_fingerprint"]
            or canonical_hash({k: v for k, v in ranking.items() if k != "fingerprint"}) != ranking["fingerprint"]):
        raise G2IntegrityError("Closing Ranking differs from its marker")
    return ranking


def verify_directory(rt, *, verify_bodies=False):
    """Opening checks the directory. Replay and Restore also check the archived bytes."""
    directory = rt.summary[KEY]
    start, entries = directory["start"], directory["entries"]
    if (type(start) is not int or start < 0 or start + len(entries) != rt.cp.week.season_index):
        raise G2IntegrityError("Missing or future Season Closure Marker")
    for i, item in enumerate(entries, start):
        _check_marker(item["marker"], rt.run_id, rt.branch_id, i)
        if verify_bodies:
            _check_ranking(rt.store.get_blob(item["ranking"]), item["marker"])
        elif not rt.store.has_blob(item["ranking"]):
            raise G2IntegrityError("Missing Closing Ranking blob")


def read_closing(store, source, season_index):
    """Saved-only detail for the season summary, never an Official snapshot."""
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt, CalendarTourTransition
    from beta_engine.experiment_gen2.saved_rankings import _History, _Sequence

    if type(season_index) is not int or season_index < 0:
        raise ValueError("Invalid season index")
    if source.run_id != store.run_id:
        raise G2IntegrityError("Foreign season archive Run")
    store.assert_same_file()
    reader = store.fresh_reader()
    try:
        reader.db.execute("BEGIN")
        if reader.branch_head(source.run_id, source.pointer_id) != (source.revision_id, source.root):
            raise G2ConflictError("Saved season archive HEAD changed")
        header = reader.read_header(source.run_id, source.revision_id, source.root)
        if (header["branch_id"], header["sporting_branch_id"]) != (source.pointer_id, source.branch_id):
            raise G2IntegrityError("Foreign season archive Branch")
        summary = reader.get_json(header["summary"])
        directory = summary.get(KEY)
        if directory is None:
            raise ValueError("This migration did not opt into season archives")
        history = _History(reader, header)
        index = season_index - directory["start"]
        if not 0 <= index < len(directory["entries"]):
            raise ValueError("Season has no Saved closure")
        item = directory["entries"][index]
        marker = item["marker"]
        _check_marker(marker, source.run_id, source.branch_id, season_index)
        closing = _check_ranking(reader.get_blob(item["ranking"]), marker)
        last = history.clock.ordinal(season_index, history.clock.weeks_per_year)
        if last + 1 > history.last:
            raise G2IntegrityError("Season has no Saved successor")
        outgoing, incoming = history.snapshot(last), history.snapshot(last + 1)
        link = CalendarTourTransition.model_validate_json(
            reader.get_blob(history.transitions.digest(last - history.first)))
        receipts = _Sequence(reader, "tour.receipts", summary, history.tour)
        receipt = CalendarTourReceipt.model_validate_json(reader.get_blob(receipts.digest(marker["receipt_index"])))
        command = receipt.request["command"]
        impact = receipt.result["impact"]
        if (receipt.command_id != link.command_id or command["action"] != "season-transition"
                or command["command_id"] != link.command_id or command["expected_saved_head"] != marker["base_revision_id"]
                or command["expected_checkpoint_fingerprint"] != marker["source_checkpoint"]
                or command["expected_tour_fingerprint"] != marker["source_tour"]
                or impact.get("season_closure") != marker or impact["ranking_fingerprint"] != incoming.fingerprint):
            raise G2IntegrityError("Archive differs from the accepted Season Transition receipt")
        if (link.command_id != marker["command_id"] or link.public_event["kind"] != "season_transition_completed"
                or marker["last_official"] != outgoing.fingerprint
                or marker["outgoing_policy"] != outgoing.policy.model_dump(mode="json")
                or closing["execution_calendar"] != outgoing.run_calendar
                or closing["completed_week"] != outgoing.week.model_dump(mode="json")
                or closing["eligibility_boundary_ordinal"] != last + 1):
            raise G2IntegrityError("Archive is not bound to the Saved Season Transition")
        reader.assert_same_file()
        return {"marker": marker, "closing_ranking": closing, "next_official": incoming.fingerprint}
    finally:
        reader.close()
