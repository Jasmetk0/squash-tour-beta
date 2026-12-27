"""Read-only replay of a candidate cut over the original Saved applications."""
from dataclasses import dataclass

from beta_engine.application.native_entry_portfolio_slot import validate_calendar_entry_submissions
from beta_engine.application.native_entry_validation import field_applications
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.entry_timing_template import project_entry_timing_template
from beta_engine.domain.tournaments.phase_rankings import (
    PhaseRankingTemplate,
)
from beta_engine.experiment_gen2.native_phase_rankings import draw_publications
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2 import native_qmain
from beta_engine.experiment_gen2.ordinary_template_package import reviewed_revision_fingerprint
from beta_engine.experiment_gen2.ordinary_template_publication import (
    compare_saved_qualification_ranking_reference, saved_review_position,
)


@dataclass(frozen=True)
class PhaseDrawReview:
    original_plan: str
    publications: str
    original_field: str
    proposed_field: str
    proposed_draw: str
    main: tuple[str, ...]
    qualification: tuple[str, ...]
    main_seeds: tuple[str, ...]
    qualification_seeds: tuple[str, ...]


def _applications(runtime, spec):
    pilot = runtime.native_qmain
    digest = pilot.fingerprint
    carried, _ = portfolio._previous_carry(
        runtime, pilot, (spec.draw_week.ordinal, 1), portfolio_fingerprint=digest,
    )
    confirmed = tuple(app for app in carried
                      if app.edition_id == spec.edition_id and app.status == "confirmed")
    evidence = portfolio._application_evidence(runtime, pilot, confirmed, portfolio_fingerprint=digest)
    rows = validate_calendar_entry_submissions(
        portfolio._entry_schedule(spec), submissions=evidence, stage="draw",
        scope=(runtime.run_id, runtime.branch_id), as_of=spec.draw_week,
    )
    return field_applications(rows)


def _rebuild(spec, inputs, publications, apps):
    command = inputs.committed_by_command_id
    original = native_qmain.build_field(spec, publications.entry.main, apps)
    # No guessing who was available after withdrawals or other commitments.
    if native_qmain.build_draw_inputs(spec, command, publications.entry.main, original) != inputs:
        raise ValueError("PHASE_RANKING_ORIGINAL_DRAW_CHANGED")
    proposed = native_qmain.build_field(spec, publications.entry, apps)
    candidate = native_qmain.build_draw_inputs(spec, command, publications, proposed)
    draw = TournamentDrawAuthorityBuilder.build(draw_input=candidate, command_id=command)
    return original, proposed, candidate, draw


def review_saved_phase_draw(runtime, request, binding, *, proposed, policy, ranking_policy_sha256,
                            qualification_witness=None):
    """Prove the old cut first. Never return an adoptable command or write a receipt."""
    before = runtime.head_id, runtime.head_root
    proof = compare_saved_qualification_ranking_reference(
        runtime, request, binding, proposed=proposed, ranking_policy_sha256=ranking_policy_sha256,
        qualification_witness=qualification_witness,
    )
    policy = PhaseRankingTemplate.model_validate_json(policy.model_dump_json())
    reviewed_revision_fingerprint(request, policy)
    inputs = binding.draw_input
    spec = native_qmain.owned_edition(runtime.native_qmain, inputs.event_id)
    if inputs.wild_card_player_ids or inputs.qualification_wild_card_player_ids:
        raise ValueError("PHASE_RANKING_DRAW_SCOPE")
    ref = proof.proposed_timing_ref
    projection = project_entry_timing_template(
        template=proposed, edition=ref, schedule_fingerprint=ref.schedule_fingerprint,
        first_play=spec.first_play,
    )
    pubs = draw_publications(runtime, spec, projection, policy, inputs.committed_by_command_id)
    if (pubs.entry.main.ranking_snapshot_fingerprint != proof.main_snapshot_fingerprint
            or pubs.entry.qualification.ranking_snapshot_fingerprint
            != proof.proposed_qualification_snapshot_fingerprint):
        raise ValueError("PHASE_RANKING_RECEIPT_MISMATCH")
    original, field, candidate, draw = _rebuild(spec, inputs, pubs, _applications(runtime, spec))
    if before != saved_review_position(runtime, "SAVED_ENTRY"):
        raise ValueError("SAVED_ENTRY_HEAD_CHANGED")
    return PhaseDrawReview(
        original_plan=proof.source_plan_fingerprint, publications=pubs.fingerprint,
        original_field=original.fingerprint, proposed_field=field.fingerprint,
        proposed_draw=draw.fingerprint, main=field.direct_main_player_ids,
        qualification=field.qualification_player_ids, main_seeds=candidate.main_seed_player_ids,
        qualification_seeds=candidate.qualification_seed_player_ids,
    )
