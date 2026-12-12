from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.pr_critical

from scripts.export_fifa_calibration_review import export_review


def test_fifa_calibration_review_export_is_self_consistent(tmp_path) -> None:
    output = tmp_path / "review"
    summary = export_review(output)

    assert summary["schema_version"] == "fifa_calibration_review_bundle.v1"
    assert summary["rating_ready"] is False
    assert summary["country_count"] == 250
    assert summary["evidence_model_id"] == "fifa-dimension-evidence-v2"

    history = summary["history_audit"]
    coverage = history["coverage"]
    assert coverage["coverage_complete"] is True
    assert coverage["realism_validated"] is False
    assert coverage["methods"] == {"derived_estimate": 250 * 72 * 6}
    assert coverage["required_rating_count"] == coverage["authored_rating_count"]
    assert coverage["observation_dataset_count"] == history["verified_datasets"]
    assert coverage["observation_record_count"] == history["observations"]
    assert history["inline"]["countries"] < coverage["required_country_count"]
    assert history["inline"]["observation_datasets"] < history["verified_datasets"]
    assert history["chronology"]["citation_counts"]["project_prior"] > 0
    timing = history["chronology"]
    assert timing["rating_counts"]["prior_only"] > 0
    detail = timing["review_detail"]
    raw = timing["citation_counts"]
    reasons = detail["flagged_citations"]
    assert sum(reasons.values()) == raw.get("later_observation", 0) + raw.get("later_report", 0)
    assert (
        reasons.get("later_report", 0)
        == sum(detail["later_report_by_source"].values())
        == raw.get("later_report", 0)
    )
    assert detail["local_baseline_only_ratings"] <= detail["overlapping_period_only_ratings"]
    assert sum(detail["later_observation_year_by_country"].values()) == reasons.get(
        "later_observation_year", 0
    )
    assert detail["local_baseline_only_ratings"] <= detail["flagged_ratings"].get(
        "local_project_baseline", 0
    )
    assert (
        detail["later_date_or_report_ratings"] + detail["overlapping_period_only_ratings"]
        == timing["rating_counts"].get("later_evidence", 0)
    )
    # The original 847 survey-year ratings are fixed across all 250 histories.
    # Keep period overlap visible, and fail if either kind of dated leak returns.
    assert detail["later_date_or_report_ratings"] == 0
    assert detail["later_report_by_source"] == {}
    assert detail["later_observation_year_by_country"] == {}
    assert "ABW" not in detail["later_observation_year_by_country"]
    assert "SSD" not in detail["later_observation_year_by_country"]
    assert set(timing["citations_for_review"]).isdisjoint({
        "ITA", "NLD", "BEL", "PRT", "AUT", "DNK", "SWE", "CHE",
        "JPN", "IND", "MAR", "SEN", "FRO", "USA", "ZAF", "ASM", "PYF", "NCL",
        "COK", "FJI", "PNG", "SLB", "TON", "VUT", "WSM", "ECU",
        "ARG", "AUS", "MEX", "NZL",
        "AGO", "BGD", "CIV", "CMR", "DZA", "ETH", "IRN", "IRQ", "JOR", "LBY", "TUN",
        "EST", "FIN", "HRV", "LTU", "LVA", "NOR", "POL", "ROU", "SVN", "UKR",
    })

    expected_files = {
        "fifa_dimension_evidence_scores.json",
        "fifa_prototype_signal_audit.json",
        "fifa_dimension_score_prototype_audit.json",
        "fifa_dimension_evidence_v2_review.json",
        "fifa_structural_features.json",
        "fifa_structural_heldout_audit.json",
        "fifa_structural_feature_hypothesis_audit.json",
        "fifa_competition_outcome_validation.json",
        "summary.json",
    }
    assert {path.name for path in output.iterdir()} == expected_files

    stored_summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert stored_summary == summary

    scores = json.loads(
        (output / "fifa_dimension_evidence_scores.json").read_text(encoding="utf-8")
    )
    score_audit = json.loads(
        (output / "fifa_dimension_score_prototype_audit.json").read_text(
            encoding="utf-8"
        )
    )
    signal_audit = json.loads(
        (output / "fifa_prototype_signal_audit.json").read_text(encoding="utf-8")
    )

    v2_review = json.loads(
        (output / "fifa_dimension_evidence_v2_review.json").read_text(
            encoding="utf-8"
        )
    )
    structural_features = json.loads(
        (output / "fifa_structural_features.json").read_text(encoding="utf-8")
    )
    heldout_audit = json.loads(
        (output / "fifa_structural_heldout_audit.json").read_text(encoding="utf-8")
    )
    hypothesis_audit = json.loads(
        (output / "fifa_structural_feature_hypothesis_audit.json").read_text(
            encoding="utf-8"
        )
    )
    competition_outcome_audit = json.loads(
        (output / "fifa_competition_outcome_validation.json").read_text(
            encoding="utf-8"
        )
    )

    assert scores["rating_ready"] is False
    assert score_audit["rating_ready"] is False
    assert signal_audit["rating_ready"] is False
    assert v2_review["rating_ready"] is False
    assert structural_features["rating_ready"] is False
    assert heldout_audit["rating_ready"] is False
    assert hypothesis_audit["rating_ready"] is False
    assert competition_outcome_audit["rating_ready"] is False
    assert competition_outcome_audit["fit_allowed"] is False

    assert set(summary["dimension_score_audit"]) == set(score_audit["recipes"])
    assert set(summary["signal_audit"]) == set(signal_audit["comparisons"])
    assert summary["dimension_v2_review"]["review_pass"] is True
    assert summary["structural_features"]["validation_role_counts"] == (
        structural_features["validation_role_counts"]
    )
    role_counts = structural_features["validation_role_counts"]
    assert sum(role_counts.values()) == summary["country_count"]
    assert role_counts["review"] == len(heldout_audit["review_country_codes"])
    assert role_counts["held_out_validation"] == len(heldout_audit["heldout_country_codes"])
    assert summary["structural_heldout_audit"]["heldout_country_codes"] == [
        "BRA", "DEU", "ISL", "SMR"
    ]
    assert all(
        value["decision"] == "rejected_as_single_factor_transfer"
        for value in summary["structural_hypothesis_audit"].values()
    )

    assert summary["competition_outcome_audit"] == {
        role: {
            "ranking_outcome_count": value["ranking_outcome_count"],
            "numeric_comparison_count": value["numeric_comparison_count"],
            "spearman_score_vs_better_rank": value["spearman_score_vs_better_rank"],
            "pairwise": value["pairwise"],
            "missing_competition_score_country_codes": value[
                "missing_competition_score_country_codes"
            ],
        }
        for role, value in competition_outcome_audit["groups"].items()
    }


def test_later_end_of_project_baseline_is_distinct_from_future_measurement():
    from beta_engine.application.earth_research_observations import load_normalized_observation_dataset
    from scripts.audit_fifa_history import _later_reason, citation_timing

    root = Path("config/earth_research/observations/normalized/structural")
    data = load_normalized_observation_dataset(root / "fifa_aruba_history_v1.json")
    by_id = {obs.observation_id: obs for obs in data.observations}
    baseline = by_id["fifa-aruba-history-v1#abw-project-baseline-1955-2005"]
    current = by_id["fifa-aruba-history-v1#abw-fifa-member-context-2026"]
    assert citation_timing(baseline, 1955) == "later_observation"
    assert citation_timing(baseline, 2005) == "dated_context"
    assert _later_reason(baseline, 1955, "ABW", "low") == "local_project_baseline"
    assert _later_reason(current, 1955, "ABW", "low") == "later_observation_year"
    assert _later_reason(baseline, 1954, "ABW", "low") == "period_not_started"
    assert _later_reason(baseline, 1955, "BEL", "low") == "other_overlapping_period"
    assert _later_reason(baseline, 1955, "ABW", "medium") == "other_overlapping_period"
    for change in (
        {"quality_flags": []},
        {"is_direct_observation": True},
        {"collection_method": "survey"},
        {"numeric_value": 1, "text_value": None},
    ):
        altered = baseline.model_copy(update=change)
        assert _later_reason(altered, 1955, "ABW", "low") == "other_overlapping_period"
