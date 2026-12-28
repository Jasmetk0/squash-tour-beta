"""Cross-check a reviewed template selection against native Saved publication evidence.

Read-only. L5 authenticates the loaded Run and receipt history. The caller
supplies the independent selection and the observed Saved Draw binding.
No new ranking, Entry decision, Draw or command is produced.
"""
from dataclasses import dataclass

from beta_engine.domain.calendar.prestart_week import PrestartWeek, entry_position
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.entry_ranking_template import EntryRankingTemplate
from beta_engine.domain.tournaments.prestart_entry import PrestartBinding
from beta_engine.domain.rankings.calendar_official import CalendarRankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.calendar_tour import effective_policy
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingEditionRef, EntryTimingTemplate, project_entry_timing_template, verify_template_ranking_candidate,
)
from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
from beta_engine.domain.tournaments.ordinary_edition_template import project_scheduled_ordinary_edition
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2 import native_qmain
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeTemplatePackage, reviewed_revision_fingerprint, verify_saved_template_selection,
)


def _check_entry_slot(row, pilot, position, *, portfolio_fingerprint):
    week, slot = position
    schema = portfolio.FORECAST_SCHEMA if pilot.forecast_policy else portfolio.SCHEMA
    intent = portfolio.PortfolioCommand(schema_version=schema, stage="decide", ordinal=slot)
    entry = portfolio._entry_from_receipt(row, pilot, portfolio_fingerprint=portfolio_fingerprint)
    command = portfolio.confirmed_slot_command(row, portfolio.key(week, "decide", slot), intent)
    if (command is None or not portfolio.matches_slot_position(entry, week, intent)
            or not isinstance(entry.get("rankings"), dict)):
        raise ValueError("SAVED_TEMPLATE_ENTRY_SLOT_MISMATCH")
    return entry["rankings"]


def _check_publication_reference(rankings, edition_id, before_cut, fingerprint):
    if before_cut:
        if edition_id in rankings:
            raise ValueError("SAVED_TEMPLATE_ENTRY_PREMATURE_REFERENCE")
    elif rankings.get(edition_id) != fingerprint:
        raise ValueError("SAVED_TEMPLATE_ENTRY_PUBLICATION_MISMATCH")


def _decision_positions(spec, start, end):
    return {
        portfolio.key(week, "decide", slot): (week, slot)
        for week in range(start, end + 1)
        for slot in range(1, spec.decision_slots_per_week + 1)
    }


def _require_prestart_commitment(runtime, pilot, spec, fingerprint):
    # verify_draw has independently reconstructed the signed Schedule.
    # No live decision exists for this Edition, even in a mixed portfolio.
    final = portfolio._signed_commitment(runtime, pilot, spec, pilot.fingerprint)
    if final["ranking"] != fingerprint:
        raise ValueError("SAVED_TEMPLATE_ENTRY_PUBLICATION_MISMATCH")


def _require_entry_publication(runtime, pilot, spec, fingerprint):
    dates = spec.dates()
    start, end = max(0, dates["main_open"].ordinal), dates["qualification_close"].ordinal
    cut = dates["main_close"].ordinal
    if end < 0:
        return _require_prestart_commitment(runtime, pilot, spec, fingerprint)
    pending = _decision_positions(spec, start, end)
    # One sealed receipt traversal, including Main decisions before the cut.
    # A prior publication override changes the chosen snapshot, not the
    # decision at which the Portfolio first binds that snapshot to the field.
    owner = pilot.fingerprint
    for row in runtime.iter_history_receipts(tuple(pending)):
        position = pending.pop(row.command_id, None)
        if position is None:
            raise ValueError("SAVED_TEMPLATE_ENTRY_SLOT_MISMATCH")
        rankings = _check_entry_slot(row, pilot, position, portfolio_fingerprint=owner)
        _check_publication_reference(rankings, spec.edition_id, position[0] < cut, fingerprint)
    if pending:
        raise ValueError("SAVED_TEMPLATE_ENTRY_SLOT_MISSING")


@dataclass(frozen=True, slots=True)
class VerifiedTemplateDraw:
    publication: TournamentRankingSnapshotAuthority | PrestartBinding
    draw: TournamentDrawAuthority


@dataclass(frozen=True, slots=True, kw_only=True)
class _PublicationSource:
    pilot: portfolio.EntryPortfolio
    spec: portfolio.GeneralSchedulePortfolioEdition
    binding: NativeCanonicalDrawBinding
    expected: RunWeekPosition | PrestartWeek | None
    entry_ranking: EntryRankingTemplate | None


def verify_saved_template_publication(
    runtime, request: NativeTemplatePackage, observed: NativeCanonicalDrawBinding, *,
    ranking_policy_sha256: str,
) -> TournamentRankingSnapshotAuthority | PrestartBinding:
    """Verify the independently supplied ranking policy at the Entry publication."""
    return verify_saved_template_draw(
        runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256,
    ).publication


def verify_saved_template_draw(
    runtime, request: NativeTemplatePackage, observed: NativeCanonicalDrawBinding, *,
    ranking_policy_sha256: str,
) -> VerifiedTemplateDraw:
    """Read the exact signed Draw and its independently supplied ranking component.

    Use the review template's components.ranking for the policy at the
    referenced Entry publication, which may precede the season of play.
    This proves neither packet approval nor the policy of later publications.
    """
    binding, spec, item = _saved_draw_source(runtime, request, observed)
    pilot = runtime.native_qmain
    candidate = project_scheduled_ordinary_edition(
        binding=item.binding, components=item.components, source=item.source,
        runtime_calendar=runtime.clock,
    )
    opening = None
    if item.opening_notice is not None:
        _verify_opening_source(runtime, pilot, spec, binding)
        opening = item.opening_notice.timing
    _, expected = item.resolve_live_dates(candidate.timing_projection)
    source = _PublicationSource(
        pilot=pilot, spec=spec, binding=binding, expected=expected, entry_ranking=request.entry_ranking,
    )
    evidence = _verify_publication(runtime, source, candidate.timing_projection, opening)
    _check_publication_policy(runtime, source, evidence.publication, ranking_policy_sha256)
    return evidence


def _reviewed_edition(request, event_id):
    for item in request.editions:
        if item.source.edition_id == event_id:
            return item
    raise ValueError("SAVED_TEMPLATE_DRAW_SOURCE_MISMATCH")


def _saved_draw_source(runtime, request, observed):
    saved = load_saved_run_package_state(
        runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    verify_saved_template_selection(request, saved)
    binding = NativeCanonicalDrawBinding.model_validate_json(observed.model_dump_json())
    inputs = binding.draw_input
    pilot = runtime.native_qmain
    spec = native_qmain.owned_edition(pilot, inputs.event_id)
    item = _reviewed_edition(request, inputs.event_id)
    if spec is None or spec.fingerprint != binding.calendar_projection_fingerprint:
        raise ValueError("SAVED_TEMPLATE_DRAW_SOURCE_MISMATCH")
    if binding.schedule != item.source.schedule:
        raise ValueError("SAVED_TEMPLATE_DRAW_SCHEDULE_MISMATCH")
    return binding, spec, item


def _check_publication_policy(runtime, source: _PublicationSource, publication, ranking_policy_sha256):
    entry_ranking = source.entry_ranking
    policy = publication.ranking_snapshot.policy
    if entry_ranking is not None:
        entry_ranking.require_publication(source.expected, policy)
    if isinstance(publication, PrestartBinding):
        _require_historical_binding(runtime, source.spec, entry_ranking, publication)
    elif policy != effective_policy(runtime.state, publication.ranking_week).ranking:
        raise ValueError("SAVED_TEMPLATE_RANKING_POLICY_MISMATCH")
    if canonical_hash(policy.model_dump(mode="json")) != ranking_policy_sha256:
        raise ValueError("SAVED_TEMPLATE_RANKING_POLICY_MISMATCH")


def _require_historical_binding(runtime, spec, entry_ranking, publication):
    if entry_ranking is None or publication != spec.bound_notice(runtime):
        raise ValueError("SAVED_TEMPLATE_HISTORICAL_PUBLICATION_MISMATCH")


def _verify_opening_source(runtime, pilot, spec, binding):
    portfolio.verify_opening_notices(runtime, pilot, pilot.fingerprint)
    if binding.source_event != spec.source_event():
        raise ValueError("SAVED_TEMPLATE_OPENING_SOURCE_MISMATCH")


def _confirmed_main(runtime, edition_id, binding, original):
    draw = binding.main_repair.apply(original, binding.draw_input)
    active = runtime.history_edition(edition_id)
    if active is None or active.canonical_binding != binding or active.draw != draw:
        raise ValueError("LL_SAVED_DRAW_MISMATCH")
    return draw


def _verified_draw(runtime, edition_id, binding, row):
    # Rebuild the signed feeder plan from the real Draw, including nested inputs.
    draw = TournamentDrawAuthority.model_validate_json(u_text(row.result["draw"]))
    if binding.main_repair is not None:
        draw = _confirmed_main(runtime, edition_id, binding, draw)
    binding.plan(draw)
    return draw


def _publication_evidence(runtime, source: _PublicationSource):
    pilot, spec = source.pilot, source.spec
    binding, publication = source.binding, source.expected
    if publication is None or spec.dates()["ranking_publication_week"] != publication:
        raise ValueError("SAVED_TEMPLATE_RANKING_DATE_MISMATCH")
    rankings = {} if isinstance(publication, PrestartWeek) else runtime.rankings_at((publication.ordinal,))
    command = portfolio.key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)
    row = portfolio.receipt(runtime, command)
    if row is None:
        raise ValueError("SAVED_TEMPLATE_DRAW_RECEIPT_MISSING")
    portfolio.verify_draw(runtime, pilot, spec, binding, row, verified_rankings=rankings)
    draw = _verified_draw(runtime, spec.edition_id, binding, row)
    snapshot = portfolio._snapshot(runtime, spec, verified_rankings=rankings)
    _require_entry_publication(runtime, pilot, spec, snapshot.fingerprint)
    authority = portfolio._ranking_authority(spec, runtime.state, snapshot, command)
    return command, draw, authority


_PHASE_MISMATCH = "SAVED_TEMPLATE_PHASE_MISMATCH"


def _require_phase_timing(spec: portfolio.PhasePortfolioEdition, timing, opening):
    if timing != spec.phase_timing or opening is not None:
        raise ValueError(_PHASE_MISMATCH)


def _verify_publication(runtime, source: _PublicationSource, timing, opening):
    command, draw, authority = _publication_evidence(runtime, source)
    spec, binding = source.spec, source.binding
    inputs = binding.draw_input
    if isinstance(spec, portfolio.PhasePortfolioEdition):
        _require_phase_timing(spec, timing, opening)
        if authority.ranking_week != source.expected or inputs.committed_by_command_id != command:
            raise ValueError(_PHASE_MISMATCH)
        return VerifiedTemplateDraw(publication=authority, draw=draw)
    checked = verify_template_ranking_candidate(
        projection=timing, authority=authority, run_id=runtime.run_id, branch_id=runtime.branch_id, opening=opening,
        archived_main=bool(opening and spec.opening_notice.archived_main),
    )
    expected_binding = portfolio.draw_source_command(spec, command), checked.fingerprint
    if (inputs.committed_by_command_id, inputs.tournament_ranking_authority_fingerprint) != expected_binding:
        raise ValueError("SAVED_TEMPLATE_RANKING_AUTHORITY_MISMATCH")
    return VerifiedTemplateDraw(publication=checked, draw=draw)


@dataclass(frozen=True, slots=True)
class SavedEntryRankingComparison:
    """Compare two real publications over the already committed Q field."""

    proposed_timing_ref: EntryTimingEditionRef
    source_plan_fingerprint: str
    main_week: CalendarRankingWeek
    main_snapshot_fingerprint: str
    proposed_qualification_week: CalendarRankingWeek
    proposed_qualification_snapshot_fingerprint: str
    ranked_position_changes_in_saved_qualification: int


def _check_entry_reference_revision(current: EntryTimingTemplate, proposed: EntryTimingTemplate) -> None:
    if proposed.template_id != current.template_id or proposed.revision <= current.revision:
        raise ValueError("SAVED_ENTRY_NEW_TIMING_REVISION_REQUIRED")
    reference_fields = {
        "revision", "ranking_reference_rule", "main_ranking_publication_before_play_weeks",
        "qualification_ranking_publication_before_play_weeks",
    }
    if current.model_dump(exclude=reference_fields) != proposed.model_dump(exclude=reference_fields):
        raise ValueError("SAVED_ENTRY_TIMING_CHANGE_OUTSIDE_REFERENCES")
    if proposed.ranking_reference_rule != "separate-reference-proposal.v1":
        raise ValueError("SAVED_ENTRY_SEPARATE_REFERENCES_REQUIRED")


def _qualification_publication(runtime, ordinal, original, witness):
    candidate = runtime.rankings_at((ordinal,)).get(ordinal)
    if candidate is None:
        raise ValueError("SAVED_ENTRY_QUALIFICATION_PUBLICATION_MISSING")
    week = entry_position(runtime.clock, ordinal)
    _require_qualification_snapshot(runtime, candidate, week)
    if witness is not None:
        checked = EntryRankingTemplate.model_validate_json(witness.model_dump_json())
        checked.require_publication(week, candidate.policy)
    elif candidate.policy != original.ranking_snapshot.policy:
        raise ValueError("SAVED_ENTRY_QUALIFICATION_POLICY_CHANGED")
    return candidate


def _require_qualification_snapshot(runtime, candidate, week):
    owner = candidate.run_id, candidate.branch_id
    position = candidate.week.season_index, candidate.week.week
    if owner != (runtime.run_id, runtime.branch_id) or position != (week.season_index, week.week):
        raise ValueError("SAVED_ENTRY_QUALIFICATION_PUBLICATION_MISMATCH")
    if candidate.policy != effective_policy(runtime.state, week).ranking:
        raise ValueError("SAVED_ENTRY_QUALIFICATION_PUBLICATION_MISMATCH")


def _project_reference_revision(request, item, proposed):
    proposed = EntryTimingTemplate.model_validate_json(proposed.model_dump_json())
    _check_entry_reference_revision(item.components.timing_template, proposed)
    fingerprint = reviewed_revision_fingerprint(request, proposed)
    original_ref = item.binding.timing_ref
    ref = original_ref.model_copy(update={
        "template_revision": proposed.revision, "template_fingerprint": fingerprint,
    })
    projection = project_entry_timing_template(
        template=proposed, edition=ref, schedule_fingerprint=original_ref.schedule_fingerprint,
        first_play=item.binding.schedule.first_play,
    )
    if projection.blockers != ("SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY",):
        raise ValueError("SAVED_ENTRY_REFERENCE_CUTOFF_UNAVAILABLE")
    return projection


def _count_qualification_rank_changes(original, candidate, players):
    main_ranks = {row.player_id: row.rank for row in original.ranking_snapshot.rows}
    qualification_ranks = {row.player_id: row.rank for row in candidate.rows}
    return sum(main_ranks.get(pid) != qualification_ranks.get(pid) for pid in players)


def _check_persisted_review_position(runtime, scope):
    db = runtime.store.db
    before = db.execute("PRAGMA data_version").fetchone()
    runtime._check_head()
    draft = db.execute(
        "SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (runtime.pointer_id,),
    ).fetchone()
    after = db.execute("PRAGMA data_version").fetchone()
    runtime.store.assert_same_file()
    if draft is not None:
        raise ValueError(f"{scope}_REQUIRES_CLEAN_HEAD")
    if before != after:
        raise ValueError(f"{scope}_SAVED_HEAD_CHANGED")


def saved_review_position(runtime, scope):
    """Check both the persisted HEAD and the draft at a review boundary."""
    if runtime.pending or runtime.sink.pending or runtime.store.db.in_transaction:
        raise ValueError(f"{scope}_REQUIRES_CLEAN_HEAD")
    if runtime._replay or runtime._replaying_draft:
        # Use the authenticated historical input, even if the currently
        # opened database also contains Working Draft rows on this pointer.
        runtime._check_head()
    else:
        _check_persisted_review_position(runtime, scope)
    return runtime.head_id, runtime.head_root

def compare_saved_qualification_ranking_reference(
    runtime, request: NativeTemplatePackage, observed: NativeCanonicalDrawBinding, *,
    proposed: EntryTimingTemplate, ranking_policy_sha256: str,
    qualification_witness: EntryRankingTemplate | None = None,
) -> SavedEntryRankingComparison:
    """Evaluate an in-Run Q ranking alternative without deriving admission or a Draw."""
    before = saved_review_position(runtime, "SAVED_ENTRY")
    binding = NativeCanonicalDrawBinding.model_validate_json(observed.model_dump_json())
    item = _reviewed_edition(request, binding.draw_input.event_id)
    projection = _project_reference_revision(request, item, proposed)
    dates = projection.nominal_ordinals
    original = verify_saved_template_draw(
        runtime, request, binding, ranking_policy_sha256=ranking_policy_sha256,
    ).publication
    if dates.main_ranking_publication != original.ranking_week.ordinal:
        raise ValueError("SAVED_ENTRY_MAIN_REFERENCE_CHANGED")
    if dates.qualification_ranking_publication == dates.main_ranking_publication:
        raise ValueError("SAVED_ENTRY_QUALIFICATION_REFERENCE_UNCHANGED")
    candidate = _qualification_publication(
        runtime, dates.qualification_ranking_publication, original, qualification_witness,
    )
    changes = _count_qualification_rank_changes(original, candidate, binding.draw_input.qualification_player_ids)
    if before != saved_review_position(runtime, "SAVED_ENTRY"):
        raise ValueError("SAVED_ENTRY_HEAD_CHANGED")
    return SavedEntryRankingComparison(
        proposed_timing_ref=projection.edition, source_plan_fingerprint=binding.source_plan_fingerprint,
        main_week=original.ranking_snapshot.week, main_snapshot_fingerprint=original.ranking_snapshot_fingerprint,
        proposed_qualification_week=candidate.week,
        proposed_qualification_snapshot_fingerprint=candidate.fingerprint,
        ranked_position_changes_in_saved_qualification=changes,
    )
