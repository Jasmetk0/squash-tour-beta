"""Authenticate and freeze package-owned Finals Race and initial field.

The ordinary native portfolio is the complete source universe in this slice.
No client entrant lists, historical FAX W61 constants or simulated matches.
The resulting receipt is not a Draw: the separately Saved Draw step unlocks slots.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
from typing import Any, Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from beta_engine.application.native_entry_portfolio_slot import eligible_native_identities
from beta_engine.domain.finals import (
    WorldTourFinalsRaceConfiguration, WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer, WorldTourFinalsRaceResult, WorldTourFinalsRaceSnapshot,
    WorldTourFinalsParticipantSelectionConfiguration, WorldTourFinalsParticipantSelectionSnapshot,
    calculate_world_tour_finals_race, select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import FrozenInput, RankingWeek
from beta_engine.domain.rankings.calendar_official import CalendarRankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourReceipt, CalendarTourTransition, canonical_award_result, professional_ranking_players,
)
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority
from beta_engine.experiment_gen2.archive_facts import archive_facts
from beta_engine.experiment_gen2.fax_finals_race import championship_reference, checked_champions
from beta_engine.experiment_gen2.history_lookup import check_history_head, read_all, read_unknown
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError

STAGE = "finals-admission"
DRAW_BLOCKER = "native_finals_draw_adoption_required"


class NativeFinalsAdmission(FrozenInput):
    schema_version: Literal["native_finals_admission.v1"] = "native_finals_admission.v1"
    reservation_fingerprint: str
    portfolio_fingerprint: str
    source_saved_head: str
    configuration: WorldTourFinalsRaceConfiguration
    race: WorldTourFinalsRaceSnapshot
    selection_configuration: WorldTourFinalsParticipantSelectionConfiguration
    direct_winners: tuple[tuple[str, str], ...]
    selection: WorldTourFinalsParticipantSelectionSnapshot
    # Players who would hold a place, but have retired by the Finals (Master 12.2, 26.1).
    # Omitted when nobody was passed over, so every other admission keeps its identity.
    passed_over_player_ids: tuple[str, ...] = Field(default=(), exclude_if=lambda value: not value)
    # Eligible source Editions authenticated as cancelled (insufficient_applications) before cutoff.
    # Omitted when empty so every admission without cancellations keeps its exact historical hash.
    cancelled_source_event_ids: tuple[str, ...] = Field(default=(), exclude_if=lambda value: not value)
    cancelled_direct_entry_event_ids: tuple[str, ...] = Field(default=(), exclude_if=lambda value: not value)

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def eligible_sources(pilot, *, spec=None):
    """Select by actual Run ordinal, never by fixed historical FAX ordinal."""
    finals = spec if spec is not None else pilot.finals
    return tuple(sorted((
        e for e in pilot.editions
        if e.week.season_index == finals.cutoff_week.season_index
        and e.week.ordinal < finals.cutoff_week.ordinal
        and e.source_event().category in finals.eligible_categories
    ), key=lambda e: e.edition_id))


def _records(rt, sequence, active, model):
    for text in read_all(rt.sink, rt.closed[sequence].element_digests(rt.sink)):
        yield model.model_validate_json(text)
    yield from active


class _ReceiptPart(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", strict=True)


class _CompletedEditions(_ReceiptPart):
    completed_editions: Any = Field(default_factory=dict)


class _ReceiptCompletions(CalendarTourReceipt):
    """Accepts exactly the texts of ``CalendarTourReceipt``, but keeps only what completes an Edition.

    A season of receipts is several hundred MiB of applications nobody needs
    here. They are parsed as before, only no objects are made of them.
    """

    request: _ReceiptPart
    result: _CompletedEditions


def _completing_receipts(rt, required, facts):
    """Every receipt, except archived ones already validated to complete no required Edition."""
    digests = rt.closed["tour.receipts"].element_digests(rt.sink)
    for digest, text in read_unknown(
            rt, digests, lambda digest: facts.receipt_without(CalendarTourReceipt, digest, required), facts):
        if text is None:
            continue
        record = _ReceiptCompletions.model_validate_json(text)
        facts.learn_completions(CalendarTourReceipt, digest, record.command_id, record.result.completed_editions)
        yield record
    yield from rt.signed.receipts


def _completed(record):
    if isinstance(record.result, _CompletedEditions):
        return record.result.completed_editions
    return record.result.get("completed_editions", {})


def _collect_completed_receipts(rt, required):
    found, facts = {}, archive_facts(rt)
    for rec in (_records(rt, "tour.receipts", rt.signed.receipts, _ReceiptCompletions)
                if facts is None else _completing_receipts(rt, required, facts)):
        for eid, result in _completed(rec).items():
            if eid in required:
                if eid in found:
                    raise ValueError(f"Duplicate Finals source completion: {eid}")
                found[eid] = result
    return found


def _terminal_receipts(rt, required):
    found = _collect_completed_receipts(rt, required)
    if set(found) != required:
        raise ValueError(f"Missing Finals source completions: {sorted(required - found.keys())}")
    return found


def _is_verified_cancelled_draw_receipt(signed_draw, *, draw_id, source, portfolio_fingerprint):
    if signed_draw is None or signed_draw.command_id != draw_id:
        return False
    if not signed_draw.request.get("explicit_confirmation"):
        return False
    from beta_engine.experiment_gen2.native_entry_portfolio import PortfolioCommand

    cmd = signed_draw.request.get("command", {})
    expected_data = PortfolioCommand(
        stage="draw", ordinal=1, edition_id=source.edition_id
    ).model_dump(mode="json")
    if (
        cmd.get("command_id") != draw_id
        or cmd.get("action") != "resolve-live-entry"
        or cmd.get("edition_id") is not None
        or cmd.get("data") != expected_data
    ):
        return False
    entry = signed_draw.result.get("entry", {})
    return (
        entry.get("portfolio") == portfolio_fingerprint
        and entry.get("stage") == "draw"
        and entry.get("week") == source.draw_week.ordinal
        and entry.get("ordinal") == 1
        and entry.get("edition_id") == source.edition_id
        and entry.get("outcome") == "insufficient_applications"
    )


def _collect_draw_receipts(rt, draw_ids):
    by_cmd = {rec.command_id: rec for rec in rt.iter_history_receipts(draw_ids)}
    by_cmd.update({
        rec.command_id: rec
        for rec in rt.signed.receipts
        if getattr(rec, "command_id", None) in draw_ids
    })
    return by_cmd


def _verified_cancelled_editions(rt, pilot, missing_sources):
    if not missing_sources:
        return frozenset()
    portfolio_fp = getattr(pilot, "fingerprint", None)
    if (
        getattr(rt, "iter_history_receipts", None) is None
        or getattr(rt, "state", None) is None
        or portfolio_fp is None
        or any(getattr(source, "draw_week", None) is None for source in missing_sources.values())
    ):
        raise ValueError(f"Missing Finals source completions: {sorted(missing_sources)}")
    from beta_engine.experiment_gen2.native_entry_portfolio import key

    draw_ids = {
        key(source.draw_week.ordinal, "draw", edition_id=source.edition_id): source
        for source in missing_sources.values()
    }
    by_cmd = _collect_draw_receipts(rt, draw_ids)
    active_ids = {row.edition.edition_id for row in rt.state.editions}
    cancelled = frozenset(
        source.edition_id
        for draw_id, source in draw_ids.items()
        if source.edition_id not in active_ids
        and _is_verified_cancelled_draw_receipt(
            by_cmd.get(draw_id),
            draw_id=draw_id,
            source=source,
            portfolio_fingerprint=portfolio_fp,
        )
    )
    unverified = sorted(set(missing_sources) - cancelled)
    if unverified:
        raise ValueError(f"Missing Finals source completions: {unverified}")
    return cancelled


def _terminal_outcomes(rt, pilot, sources_by_id):
    required = set(sources_by_id)
    found = _collect_completed_receipts(rt, required)
    missing = {eid: sources_by_id[eid] for eid in required - found.keys()}
    cancelled = _verified_cancelled_editions(rt, pilot, missing)
    return found, cancelled


def _resolve_source_outcomes(rt, pilot, by_id, archive):
    if archive is None:
        return _terminal_outcomes(rt, pilot, by_id)
    required = set(by_id)
    played = {eid: archive.completions[eid] for eid in required if eid in archive.completions}
    cancelled = frozenset(eid for eid in required if eid in archive.cancelled)
    if set(played) | cancelled != required:
        raise ValueError(f"Missing Finals source completions: {sorted(required - set(played) - cancelled)}")
    return played, cancelled


def _assert_cancelled_zero_published(rt, cancelled):
    if not cancelled or not hasattr(rt, "closed_result_texts") or not hasattr(rt, "clock"):
        return
    _, closed_ids = rt.closed_result_texts(rt.clock.to_metadata())
    if cancelled & closed_ids:
        raise ValueError("Cancelled Finals source unexpectedly has published contributions")


class _Archive(NamedTuple):
    transitions: tuple
    rankings: dict
    completions: dict
    cancelled: frozenset = frozenset()


@contextmanager
def _archive_batch(rt, pilot, specs):
    """One decode only. Never share across heads, probes, drafts or replay.

    Each archived Finals already needs *all* transitions for publication
    and a full receipt scan for duplicate completions. Preserve those scans
    including unrelated rows. Keep only the selected rankings and completion
    results, never a history of application lists or whole receipts.
    """
    if (len(specs) < 2 or rt._replay or rt.pending or rt.sink.pending
            or rt.store.db.in_transaction):
        yield None
        return

    def position():
        check_history_head(rt)
        db = rt.store.db
        return (db, db.total_changes, db.execute("PRAGMA data_version").fetchone(),
                db.in_transaction, rt.run_id, rt.pointer_id, rt.branch_id, rt.head_id, rt.head_root,
                rt.draft_version, bool(rt.pending), bool(rt.sink.pending))

    before = position()
    sources_by_id = {
        source.edition_id: source
        for spec in specs
        for source in eligible_sources(pilot, spec=spec)
    }
    weeks = {week.ordinal for spec in specs for week in (spec.announcement_week, spec.cutoff_week)}
    try:
        completions, cancelled = _terminal_outcomes(rt, pilot, sources_by_id)
    except ValueError as exc:
        raise G2IntegrityError("Finals admission differs from the exact cutoff sources") from exc
    transitions = tuple(_records(rt, "tour.transitions", rt.signed.transitions, CalendarTourTransition))
    yield _Archive(transitions, rt.rankings_at(weeks), completions, cancelled)
    if position() != before:
        raise G2ConflictError("Saved history changed during archived Finals verification")


def _cutoff(rt, spec, *, historical=False, archive=None):
    week = spec.cutoff_week
    if (rt.state != rt.signed or rt.pending or rt.signed.week.ordinal < week.ordinal
            or (not historical and (rt.signed.week != week or rt.state.slot_cursor))):
        raise ValueError("Finals admission requires the clean Saved cutoff before play")
    life, _ = rt.history_at(week.ordinal)
    official = rt.ranking_at(week.ordinal) if archive is None else archive.rankings.get(week.ordinal)
    records = archive.transitions if archive is not None else _records(
        rt, "tour.transitions", rt.signed.transitions, CalendarTourTransition,
    )
    transitions = tuple(t for t in records if t.target_week == week)
    owner = (rt.run_id, rt.branch_id)
    if (len(transitions) != 1 or life.week != week or not life.policy.requires_turn_pro
            or official is None or (official.week.season_index, official.week.week) != (week.season_index, week.week)
            or official.fingerprint != transitions[0].ranking_fingerprint
            or any((v.run_id, v.branch_id) != owner for v in (life, official))):
        raise ValueError("Finals admission requires the exact owned cutoff publication and Lifecycle")
    players = tuple(WorldTourFinalsRacePlayer(player_id=p.player_id, tie_break_token=p.tie_break_token)
                    for p in professional_ranking_players(life, before=week))
    if not {row.player_id for row in official.rows} <= {p.player_id for p in players}:
        raise ValueError("Finals cutoff publication has a foreign player")
    play = spec.week.calendar_position
    eligible = {p.player_id for p in eligible_native_identities(
        life, calendar_year=play.calendar_year, year_week=play.year_week)}
    return players, official, transitions[0], frozenset(p.player_id for p in players) - eligible


def _passed_over(race, winners, selection, unavailable):
    """The unavailable players whose place went to somebody else, in Race order."""
    last = max(p.race_rank for p in selection.participants if p.qualification_source == "race")
    champions = {player_id for _, player_id in winners}
    return tuple(row.player_id for row in race.rows
                 if row.player_id in unavailable and (row.rank < last or row.player_id in champions))


def _awards(rt, source, terminal, contributions, authority):
    eid = source.edition_id
    if (authority is None or authority.edition.edition_id != eid or not authority.result_confirmed
            or not authority.canonical_binding or authority.draw is None):
        raise ValueError(f"Finals source lacks confirmed canonical Edition: {eid}")
    binding = authority.canonical_binding
    if (
        authority.edition.week != source.week or not authority.edition.ranked
        or authority.edition.point_table != source.point_table
        or binding.schema_version != source.binding_schema
        or binding.source_event != source.source_event()
        or binding.calendar_projection_fingerprint != source.fingerprint
        or binding.schedule != source.schedule()
        or (authority.draw.run_id, authority.draw.branch_id) != (rt.run_id, rt.branch_id)
        or not authority.tournament_fingerprint
        or terminal.get("fingerprint") != authority.tournament_fingerprint
    ):
        raise ValueError(f"Finals source differs from owned Edition: {eid}")
    draw = binding.draw_input
    entrants = {*draw.direct_main_player_ids, *draw.wild_card_player_ids, *draw.qualification_player_ids}
    awards = tuple(TournamentPlayerPointAwardAuthority.model_validate_json(json.dumps(a))
                   for a in terminal.get("prepared_awards", ()))
    if not entrants or len(awards) != len(entrants) or {a.player_id for a in awards} != entrants:
        raise ValueError(f"Finals awards do not cover the exact field: {eid}")
    completed = CalendarRankingWeek(season_index=source.week.season_index, week=source.week.week)
    position = rt.clock.position_at_ordinal(source.week.ordinal + 1)
    published = CalendarRankingWeek(season_index=position.season_index, week=position.season_week)
    for award in awards:
        expected = canonical_award_result(authority, award, edition_id=eid, completed=completed, published=published)
        if contributions.pop((eid, award.player_id), None) != expected or expected.points != award.race_points_awarded:
            raise ValueError(f"Finals award differs from published contribution: {eid}/{award.player_id}")
    return awards


def build(rt, pilot, *, command_id, source_saved_head, historical=False, spec=None):
    """Derive exact selection from authenticated native Saved data, without writes."""
    return _build(rt, pilot, command_id=command_id, source_saved_head=source_saved_head,
                  historical=historical, spec=spec, archive=None,
                  recorded=getattr(rt, "replayed_admission", None),
                  earlier_rule=getattr(rt, "earlier_finals_rule", False))


def is_admission(request):
    command = request.get("command", {})
    return command.get("action") == "resolve-live-entry" and (command.get("data") or {}).get("stage") == STAGE


def replayed(store, header, request):
    """The admission that a Saved revision recorded for the step that Replay repeats now.

    It only tells which rule applied to retired players, see ``_build``. Replay derives the
    whole decision again and compares the result with the revision.
    """
    from beta_engine.experiment_gen2.runtime_l5 import TOUR_KEY

    if not is_admission(request):
        return None
    command = request["command"]
    window = store.get_json(header["components"][TOUR_KEY])["seqs"]["tour.receipts"]["window"]
    for row in map(store.get_json, reversed(window)):
        if row["command_id"] == command["command_id"]:
            return NativeFinalsAdmission.model_validate_json(json.dumps(row["result"]["entry"]["admission"]))
    raise G2IntegrityError("The Saved revision lacks the Finals admission of its own step")


def _build(rt, pilot, *, command_id, source_saved_head, historical, spec, archive, recorded=None,
           earlier_rule=False):
    spec = spec if spec is not None else pilot.finals
    if spec is None or pilot.finals_for(spec.edition_id) != spec or not rt.k27_enabled:
        raise ValueError("Finals admission requires an owned reservation and K-27 history")
    # The shared v1 Race types still use bounded historical RankingWeek labels.
    # Within one season their ordering is identical to the native Run clock.
    if spec.cutoff_week.week > 61 or spec.cutoff_week.season_index >= 50 or spec.participant_capacity > 128:
        raise ValueError("Finals admission exceeds the shared v1 Race schema bounds")
    players, official, transition, unavailable = _cutoff(rt, spec, historical=historical, archive=archive)
    sources = eligible_sources(pilot, spec=spec)
    by_id = {source.edition_id: source for source in sources}
    required = set(by_id)
    if not required or not set(spec.direct_entry_event_ids) <= required:
        raise ValueError("Finals has no complete owned eligible source universe")
    played, cancelled = _resolve_source_outcomes(rt, pilot, by_id, archive)
    published = rt.published_results_for_editions(spec.cutoff_week, set(played))
    _assert_cancelled_zero_published(rt, cancelled)
    contributions = {(r.edition_id, r.player_id): r for r in published}
    if len(contributions) != len(published):
        raise ValueError("Duplicate published Finals contributions")
    results_by_edition, winner_references = {}, {}
    # Archive order may differ from Race order. Stream the authority models,
    # retaining only the much smaller projected awards and direct winners;
    # reconstruct the previous canonical source order exactly afterwards.
    for authority in rt.iter_history_editions(tuple(by_id)):
        eid = authority.edition.edition_id
        if eid in cancelled:
            raise ValueError(f"Cancelled Finals source unexpectedly has played authority: {eid}")
        source = by_id[eid]
        if eid in results_by_edition:
            raise ValueError(f"Duplicate Finals source authority: {eid}")
        results_by_edition[eid] = tuple(WorldTourFinalsRaceResult(
            run_id=rt.run_id, branch_id=rt.branch_id, event_id=eid, edition_id=eid,
            completed_week=RankingWeek(season_index=source.week.season_index, week=source.week.week),
            player_id=award.player_id, race_points=award.race_points_awarded,
            source_award_fingerprint=award.award_fingerprint,
        ) for award in _awards(rt, source, played[eid], contributions, authority))
        if eid in spec.direct_entry_event_ids:
            winner_references[eid] = championship_reference(rt, eid, played[eid], authority=authority)
    if set(results_by_edition) != set(played):
        raise ValueError("Missing Finals source authorities")
    if contributions:
        raise ValueError("Unexpected published Finals contributions")
    results = tuple(
        row
        for source in sources
        if source.edition_id in results_by_edition
        for row in results_by_edition[source.edition_id]
    )
    cancelled_sources = tuple(sorted(cancelled))
    cancelled_direct = tuple(eid for eid in spec.direct_entry_event_ids if eid in cancelled)
    winners = checked_champions(rt, (winner_references[source.edition_id] for source in sources
                                     if source.edition_id in winner_references), named_only=historical)
    common = dict(
        run_id=rt.run_id, branch_id=rt.branch_id, target_season_index=spec.cutoff_week.season_index,
        finals_event_id=spec.edition_id, calendar_content_fingerprint=pilot.fingerprint,
        adopted_by_command_id=command_id,
    )
    config = WorldTourFinalsRaceConfiguration(
        **common, eligible_categories=spec.eligible_categories, best_n=spec.best_n,
        cutoff_week=RankingWeek(season_index=spec.cutoff_week.season_index, week=spec.cutoff_week.week),
        cutoff_official_ranking_fingerprint=official.fingerprint,
        cutoff_transition_fingerprint=canonical_hash(transition.model_dump(mode="json")),
    )
    race = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id=rt.run_id, branch_id=rt.branch_id, target_season_index=config.target_season_index,
        cutoff_week=config.cutoff_week, cutoff_official_ranking_fingerprint=official.fingerprint,
        eligibility_fingerprint=config.eligibility_fingerprint, policy_id=config.policy_id,
        best_n=config.best_n, players=players, eligible_results=tuple(results),
    ))
    selection_config = WorldTourFinalsParticipantSelectionConfiguration(
        **common, race_snapshot_fingerprint=race.fingerprint, participant_capacity=spec.participant_capacity,
        direct_entry_event_ids=spec.direct_entry_event_ids,
    )
    if earlier_rule or (
            recorded is not None
            and unavailable.intersection(p.player_id for p in recorded.selection.participants)):
        # Confirmed before retired players were passed over. Such Finals cannot be played, but
        # the career must still open and replay, so that an earlier revision can be restored.
        unavailable = frozenset()
    selection = select_world_tour_finals_participants(
        configuration=selection_config, race_snapshot=race, direct_entry_winners=tuple(winners),
        unavailable_player_ids=unavailable, cancelled_direct_entry_event_ids=cancelled_direct,
    )
    return NativeFinalsAdmission(
        reservation_fingerprint=spec.fingerprint, portfolio_fingerprint=pilot.fingerprint,
        source_saved_head=source_saved_head, configuration=config, race=race,
        selection_configuration=selection_config, direct_winners=tuple(winners), selection=selection,
        passed_over_player_ids=_passed_over(race, winners, selection, unavailable),
        cancelled_source_event_ids=cancelled_sources,
        cancelled_direct_entry_event_ids=cancelled_direct,
    )


def verify_saved(rt, pilot, chain, signed, command_id, expected_data, *, spec=None):
    """Recompute the signed selection from the same cutoff evidence on reopen."""
    return _verify_saved(rt, pilot, chain, signed, command_id, expected_data, spec=spec, archive=None)


def _verify_saved(rt, pilot, chain, signed, command_id, expected_data, *, spec, archive):
    spec = spec if spec is not None else pilot.finals
    request = signed.request.get("command", {})
    source = request.get("expected_saved_head")
    info = signed.result.get("entry", {})
    if (not source or not any(rid == source for rid, _, _ in chain)
            or request.get("action") != "resolve-live-entry" or request.get("command_id") != command_id
            or request.get("edition_id") is not None or request.get("data") != expected_data
            or not signed.request.get("explicit_confirmation")
            or info.get("portfolio") != pilot.fingerprint or info.get("stage") != STAGE
            or info.get("week") != spec.cutoff_week.ordinal or info.get("ordinal") != 1):
        raise G2IntegrityError("Finals admission lacks the exact Saved command and owner")
    # A mere ancestor ID is insufficient: require the actual authenticated
    # Saved step consuming that parent, not another week or a detached receipt.
    if not any(
        header.get("parent_revision_id") == source
        and any(rt.store.get_json(digest) == signed.request for digest in header.get("steps", ()))
        for _, _, header in chain
    ):
        raise G2IntegrityError("Finals admission is not present in the authenticated Saved step")
    from beta_engine.experiment_gen2.runtime_l5 import TOUR_KEY

    parent = next(header for rid, _, header in chain if rid == source)
    frame = rt.store.get_json(parent["components"][TOUR_KEY])["frame"]
    if ((frame["run_id"], frame["branch_id"]) != (rt.run_id, rt.branch_id)
            or frame["week"] != spec.cutoff_week.model_dump(mode="json")):
        raise G2IntegrityError("Finals admission parent is not its exact owned cutoff week")
    try:
        frozen = NativeFinalsAdmission.model_validate_json(json.dumps(info["admission"]))
        expected = _build(rt, pilot, command_id=command_id, source_saved_head=source,
                          historical=True, spec=spec, archive=archive, recorded=frozen)
        if frozen != expected or info.get("admission_fingerprint") != expected.fingerprint:
            raise ValueError("Finals selection differs from authenticated Race")
        return frozen
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Finals admission differs from the exact cutoff sources") from exc
