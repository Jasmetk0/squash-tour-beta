"""The ATP adapter must not fill gaps or silently flatten physical Q stages."""
from collections import Counter
import json

import pytest

from beta_engine.application.atp_knockout_award_preview import review_saved_atp_awards
from beta_engine.application.atp_sporting_package_adapter import build_atp_sporting_package, parse_sporting_profile
from beta_engine.application.scheduled_knockout_results import scheduled_point_distribution
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.atp_knockout_profile import ATPKnockoutProfile
from beta_engine.domain.tournaments.knockout_award_template import KnockoutAwardProjection

pytestmark = pytest.mark.pr_critical


def _synthetic(*awards):
    source = "https://example.invalid/synthetic"
    values = list(reversed(awards[1:]))
    return {
        "schema_version": "atp_squash_knockout_profile.v1",
        "occurrence_id": "atp_2030_synthetic", "category_id": "synthetic", "name": "Synthetic",
        "source_start_date": "2030-07-08", "source_end_date": "2030-07-14",
        "source_urls": [source], "source_pdf_sha256": {source: "a" * 64},
        "qualification_date_status": "not_verified", "entrant_selection": "admin_selected_no_automatic_race_or_age",
        "main_entrants": 8, "qualifier_spots": 2, "qualification_entrants": 2 * 2 ** len(values),
        "wild_cards": 0, "byes": 0, "seeds_count": 2, "match_best_of": 5, "ranked": True,
        "main_points": {"champion": 70, "finalist": 30, "semifinal": 10, "quarterfinal": 1},
        "qualification_points": {"qualifier": awards[0], **{f"round_{n}_loss": v for n, v in enumerate(values, 1)}},
    }


def test_current_ko_profiles_reuse_two_fixed_tables_and_exact_edition_geometry():
    templates = Counter()
    projections = set()
    for entity in build_atp_sporting_package().entities:
        profile = parse_sporting_profile(entity.payload)
        if not isinstance(profile, ATPKnockoutProfile):
            continue
        review = review_saved_atp_awards(profile, "b" * 64)
        assert review["comparison"] == "exact" and review["blockers"] == []
        assert review["profile_fingerprint"] == "b" * 64
        assert review["format_scope"] == "saved_atp_geometry_only"
        assert review["run_mutated"] is False
        assert review["sporting_execution_ready"] is False
        projection = KnockoutAwardProjection.model_validate_json(json.dumps(review["projection"]))
        assert projection.edition.edition_id == profile.occurrence_id
        assert projection.edition.format_fingerprint == canonical_hash(profile.geometry())
        assert projection.edition.award_template_fingerprint == projection.template.fingerprint
        assert projection.template.main_physical_capacity == 32
        assert projection.qualification_physical_capacities == (4,) * 4
        assert projection.template.qualification_awards[0].points > projection.template.qualification_awards[1].points
        assert {s.stage: s.points for s in projection.canonical_point_distribution} == scheduled_point_distribution(profile)
        templates[projection.template.fingerprint] += 1
        projections.add(projection.fingerprint)
        assert review["projection_fingerprint"] == projection.fingerprint
        assert review.pop("review_fingerprint") == canonical_hash(review)
    assert sorted(templates.values()) == [6, 13] and len(projections) == 19


def test_equal_qualified_and_ll_stays_readable_but_is_blocked_for_new_reference_packages(tmp_path):
    raw = _synthetic(7, 7, 2, 2)
    review = review_saved_atp_awards(parse_sporting_profile(raw), "c" * 64)
    assert review["blockers"] == ["QUALIFIED_MUST_EXCEED_LL"]
    assert review["comparison"] == "blocked"
    path = tmp_path / "squash_sporting_profiles_v1.json"
    body = {"schema_version": 1, "source_version": 1, "profiles": [raw]}
    path.write_text(json.dumps(body))
    with pytest.raises(ValueError, match="QUALIFIED_MUST_EXCEED_LL"):
        build_atp_sporting_package(tmp_path)
    raw["qualification_points"]["qualifier"] = 8
    path.write_text(json.dumps(body))
    entity, = build_atp_sporting_package(tmp_path).entities
    current = review_saved_atp_awards(parse_sporting_profile(entity.payload), "c" * 64)
    assert current["comparison"] == "exact"
    assert current["projection_fingerprint"] != review["projection_fingerprint"]
    del raw["qualification_points"]["round_1_loss"]
    path.write_text(json.dumps(body))
    with pytest.raises(ValueError, match="Incomplete Qualification points"):
        build_atp_sporting_package(tmp_path)


def test_collision_does_not_reduce_distinct_deep_q_awards_to_a_single_value():
    raw = _synthetic(12, 8, 6, 3, 1)
    review = review_saved_atp_awards(parse_sporting_profile(raw), "d" * 64)
    assert review["comparison"] == "blocked"
    assert review["blockers"] == ["Q_STAGE_COLLISION"]
    assert review["projection"]["canonical_point_distribution"] is None
    awards = review["projection"]["template"]["qualification_awards"]
    assert [s["points"] for s in awards] == [12, 8, 6, 3, 1]
    with pytest.raises(ValueError, match="Distinct Qualification"):
        scheduled_point_distribution(parse_sporting_profile(raw))
    raw["qualification_points"]["round_1_loss"] = 3
    compatible = review_saved_atp_awards(parse_sporting_profile(raw), "d" * 64)
    assert compatible["comparison"] == "exact"
    assert compatible["projection"]["template"]["template_id"] != review["projection"]["template"]["template_id"]
