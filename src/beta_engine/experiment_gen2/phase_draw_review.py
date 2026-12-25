"""Read-only replay of a candidate cut over the original Saved applications."""
from dataclasses import dataclass

from beta_engine.application.native_entry_portfolio_slot import validate_calendar_entry_submissions
from beta_engine.application.native_entry_validation import field_applications
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.calendar_tour import effective_policy
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.entry_timing_template import project_entry_timing_template
from beta_engine.domain.tournaments.phase_rankings import (
    DrawPublications, EntryPublications, PhaseRankingTemplate,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2 import native_qmain
from beta_engine.experiment_gen2.ordinary_template_publication import (
    compare_saved_qualification_ranking_reference,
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


def _publications(runtime, spec, projection, policy, command):
    dates = projection.nominal_ordinals
    play = projection.first_play.ordinal
    ordinals = (dates.main_ranking_publication, dates.qualification_ranking_publication,
                play - policy.main_seed_before_play_weeks, play - policy.qualification_seed_before_play_weeks)
    if any(not 0 <= ordinal <= dates.draw for ordinal in ordinals):
        raise ValueError("PHASE_RANKING_UNAVAILABLE")
    tables = runtime.rankings_at(tuple(sorted(set(ordinals))))

    def at(ordinal):
        season, index = divmod(ordinal, runtime.clock.weeks_per_year)
        week = RunWeekPosition(calendar=runtime.clock, season_index=season, week=index+1)
        table = tables.get(ordinal)
        if table is None or table.policy != effective_policy(runtime.state, week).ranking:
            raise ValueError("PHASE_RANKING_UNAVAILABLE")
        return TournamentRankingSnapshotAuthority(
            schema_version="tournament_ranking_snapshot_authority.v2",
            run_id=runtime.run_id, branch_id=runtime.branch_id, event_id=spec.edition_id,
            ranking_week=week, ranking_snapshot=table, adopted_by_command_id=command,
        )

    main, qualification, main_seed, q_seed = map(at, ordinals)
    return DrawPublications(
        entry=EntryPublications(policy=policy, timing=projection, main=main, qualification=qualification),
        main_seed=main_seed, qualification_seed=q_seed,
    )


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
    inputs = binding.draw_input
    spec = native_qmain.owned_edition(runtime.native_qmain, inputs.event_id)
    if inputs.wild_card_player_ids or inputs.qualification_wild_card_player_ids:
        raise ValueError("PHASE_RANKING_DRAW_SCOPE")
    ref = proof.proposed_timing_ref
    projection = project_entry_timing_template(
        template=proposed, edition=ref, schedule_fingerprint=ref.schedule_fingerprint,
        first_play=spec.first_play,
    )
    pubs = _publications(runtime, spec, projection, policy, inputs.committed_by_command_id)
    if (pubs.entry.main.ranking_snapshot_fingerprint != proof.main_snapshot_fingerprint
            or pubs.entry.qualification.ranking_snapshot_fingerprint
            != proof.proposed_qualification_snapshot_fingerprint):
        raise ValueError("PHASE_RANKING_RECEIPT_MISMATCH")
    original, field, candidate, draw = _rebuild(spec, inputs, pubs, _applications(runtime, spec))
    runtime._check_head()
    if before != (runtime.head_id, runtime.head_root):
        raise ValueError("SAVED_ENTRY_HEAD_CHANGED")
    return PhaseDrawReview(
        original_plan=proof.source_plan_fingerprint, publications=pubs.fingerprint,
        original_field=original.fingerprint, proposed_field=field.fingerprint,
        proposed_draw=draw.fingerprint, main=field.direct_main_player_ids,
        qualification=field.qualification_player_ids, main_seeds=candidate.main_seed_player_ids,
        qualification_seeds=candidate.qualification_seed_player_ids,
    )
