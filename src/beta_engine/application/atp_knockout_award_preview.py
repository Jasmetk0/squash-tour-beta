"""Read-only comparison of ATP physical awards and the shared fixed-stage projection.

The format reference below identifies Saved geometry only. It cannot be
used to select an ordinary format, accept entrants or publish results.
"""
from beta_engine.domain.rankings.points import knockout_loss_point_stage
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.atp_knockout_profile import ATPKnockoutProfile
from beta_engine.domain.tournaments.knockout_award_template import (
    KnockoutAwardEditionRef,
    KnockoutAwardFormatShape,
    KnockoutAwardTemplate,
    StageAward,
    project_knockout_award_template,
)

LL_BLOCKER = "QUALIFIED_MUST_EXCEED_LL"


def qualified_exceeds_ll(profile: ATPKnockoutProfile) -> bool:
    """Master §18. Compare the Q component alone, before any Main award."""
    points = profile.qualification_points
    return all(points["qualifier"] > value for stage, value in points.items() if stage != "qualifier")


def _fixed_table(profile, main_capacity, section_capacity):
    rounds = main_capacity.bit_length() - 1
    main = ["champion"] + [
        knockout_loss_point_stage(draw_type="main", round_number=i, final_round=rounds)
        for i in range(rounds, 0, -1)
    ]
    qualification = ["qualifier"] + [
        f"round_{i}_loss" for i in range(section_capacity.bit_length() - 1, 0, -1)
    ]
    # Equal complete tables share a content identity across occurrences.
    # A different capacity or value creates a different table, even when
    # multiple physical rounds would map to a single result stage.
    identity = canonical_hash({
        "main_capacity": main_capacity, "section_capacity": section_capacity,
        "main_points": profile.main_points, "qualification_points": profile.qualification_points,
    })
    return KnockoutAwardTemplate(
        template_id=f"atp:saved:fixed-stage.v1:{identity}", revision=1,
        award_rule="fixed-stage.v1", ranking_status="ranked",
        main_physical_capacity=main_capacity, qualification_section_physical_capacity=section_capacity,
        main_awards=tuple(StageAward(stage=k, points=profile.main_points[k]) for k in main),
        qualification_awards=tuple(StageAward(stage=k, points=profile.qualification_points[k]) for k in qualification),
    )


def review_saved_atp_awards(profile: ATPKnockoutProfile, profile_fingerprint: str) -> dict:
    """Use a validated Saved profile and the containing entity's content fingerprint."""
    from beta_engine.application.scheduled_knockout_results import scheduled_point_distribution

    geometry = profile.geometry()
    main = geometry["main"]["bracket_capacity"]
    sections = tuple(s["bracket_capacity"] for s in geometry["qualification_sections"])
    table = _fixed_table(profile, main, sections[0])
    shape = KnockoutAwardFormatShape(canonical_hash(geometry), main, sections)
    ref = KnockoutAwardEditionRef(
        edition_id=profile.occurrence_id, format_fingerprint=shape.format_fingerprint,
        award_template_id=table.template_id, award_template_revision=table.revision,
        award_template_fingerprint=table.fingerprint,
    )
    projection = project_knockout_award_template(template=table, edition=ref, format_shape=shape)
    blockers = list(projection.blockers)
    if not qualified_exceeds_ll(profile):
        blockers.append(LL_BLOCKER)
    if projection.canonical_point_distribution is not None:
        mapped = {s.stage: s.points for s in projection.canonical_point_distribution}
        if mapped != scheduled_point_distribution(profile):
            blockers.append("SCHEDULED_DISTRIBUTION_MISMATCH")
    review = {
        "schema_version": "atp_saved_knockout_award_review.v1",
        "format_scope": "saved_atp_geometry_only", "profile_fingerprint": profile_fingerprint,
        "projection": projection.model_dump(mode="json"), "projection_fingerprint": projection.fingerprint,
        "blockers": blockers, "comparison": "blocked" if blockers else "exact",
        "run_mutated": False, "sporting_execution_ready": False,
    }
    return {**review, "review_fingerprint": canonical_hash(review)}
