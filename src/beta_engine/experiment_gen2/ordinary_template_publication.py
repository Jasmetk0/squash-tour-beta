"""Cross-check a reviewed template selection against native Saved publication evidence.

Read-only. L5 authenticates the loaded Run and receipt history. The caller
supplies the independent selection and the observed Saved Draw binding.
No new ranking, Entry decision, Draw or command is produced.
"""
from dataclasses import dataclass

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.calendar_tour import effective_policy
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.entry_timing_template import verify_template_ranking_candidate
from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
from beta_engine.domain.tournaments.ordinary_edition_template import project_scheduled_ordinary_edition
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2 import native_qmain
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeTemplatePackage, verify_saved_template_selection,
)


def _require_entry_publication(runtime, pilot, spec, fingerprint):
    dates = spec.dates()
    start, end = dates["main_close"].ordinal, dates["qualification_close"].ordinal
    # All decisions from the Main cut through Q close must name the same publication.
    for week in range(start, end + 1):
        for slot in range(1, spec.decision_slots_per_week + 1):
            command = portfolio.key(week, "decide", slot)
            entry = portfolio._entry(runtime, pilot, command)
            if entry["rankings"].get(spec.edition_id) != fingerprint:
                raise ValueError("SAVED_TEMPLATE_ENTRY_PUBLICATION_MISMATCH")


@dataclass(frozen=True, slots=True)
class VerifiedTemplateDraw:
    publication: TournamentRankingSnapshotAuthority
    draw: TournamentDrawAuthority


def verify_saved_template_publication(
    runtime, request: NativeTemplatePackage, observed: NativeCanonicalDrawBinding, *,
    ranking_policy_sha256: str,
) -> TournamentRankingSnapshotAuthority:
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
    saved = load_saved_run_package_state(
        runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    verify_saved_template_selection(request, saved)
    binding = NativeCanonicalDrawBinding.model_validate_json(observed.model_dump_json())
    inputs = binding.draw_input
    pilot = runtime.native_qmain
    spec = native_qmain.owned_edition(pilot, inputs.event_id)
    item = next((e for e in request.editions if e.source.edition_id == inputs.event_id), None)
    if item is None or spec is None or spec.fingerprint != binding.calendar_projection_fingerprint:
        raise ValueError("SAVED_TEMPLATE_DRAW_SOURCE_MISMATCH")
    if binding.schedule != item.source.schedule:
        raise ValueError("SAVED_TEMPLATE_DRAW_SCHEDULE_MISMATCH")
    candidate = project_scheduled_ordinary_edition(
        binding=item.binding, components=item.components, source=item.source,
        runtime_calendar=runtime.clock,
    )
    evidence = _verify_publication(runtime, pilot, spec, binding, candidate.timing_projection)
    publication = evidence.publication
    policy = publication.ranking_snapshot.policy
    if (policy != effective_policy(runtime.state, publication.ranking_week).ranking
            or canonical_hash(policy.model_dump(mode="json")) != ranking_policy_sha256):
        raise ValueError("SAVED_TEMPLATE_RANKING_POLICY_MISMATCH")
    return evidence


def _verify_publication(runtime, pilot, spec, binding, timing):
    publication = timing.ranking_publication_week
    if publication is None or spec.dates()["ranking_publication_week"] != publication:
        raise ValueError("SAVED_TEMPLATE_RANKING_DATE_MISMATCH")
    rankings = runtime.rankings_at((publication.ordinal,))
    command = portfolio.key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)
    row = portfolio.receipt(runtime, command)
    if row is None:
        raise ValueError("SAVED_TEMPLATE_DRAW_RECEIPT_MISSING")
    portfolio.verify_draw(runtime, pilot, spec, binding, row, verified_rankings=rankings)
    # Rebuild the signed feeder plan from the real Draw, including nested inputs.
    draw = TournamentDrawAuthority.model_validate_json(u_text(row.result["draw"]))
    binding.plan(draw)
    snapshot = rankings[publication.ordinal]
    _require_entry_publication(runtime, pilot, spec, snapshot.fingerprint)
    authority = portfolio._ranking_authority(spec, runtime.state, snapshot, command)
    checked = verify_template_ranking_candidate(
        projection=timing, authority=authority, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    inputs = binding.draw_input
    if (inputs.committed_by_command_id != command
            or inputs.tournament_ranking_authority_fingerprint != checked.fingerprint):
        raise ValueError("SAVED_TEMPLATE_RANKING_AUTHORITY_MISMATCH")
    return VerifiedTemplateDraw(publication=checked, draw=draw)
