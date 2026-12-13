from __future__ import annotations

from bisect import bisect_left, bisect_right
from copy import deepcopy

import pytest

pytestmark = pytest.mark.pr_critical

from scripts.audit_fifa_structural_features_heldout import build_audit


@pytest.fixture(scope="module")
def _audit_source():
    return build_audit()


@pytest.fixture
def audit(_audit_source):
    """Use a private copy for assertions over the same read-only evidence."""
    return deepcopy(_audit_source)


def test_heldout_audit_keeps_review_and_validation_sets_disjoint(audit) -> None:
    assert audit["schema_version"] == "fifa_structural_heldout_audit.v1"
    assert audit["rating_ready"] is False
    assert {"CZE", "FRO", "IND", "JPN", "MAR", "SEN", "SVK", "USA", "ZAF"} <= set(
        audit["review_country_codes"]
    )
    assert audit["review_country_codes"] == sorted(audit["review_features"])
    assert audit["heldout_country_codes"] == ["BRA", "DEU", "ISL", "SMR"]
    assert set(audit["review_country_codes"]).isdisjoint(
        audit["heldout_country_codes"]
    )
    assert audit["reference_sample_sizes"] == {
        "tradition_span_years": len(_reference(audit, "tradition_span_years")),
        "development_history_span_years": len(_reference(audit, "development_history_span_years")),
        "development_recency": len(_reference(audit, "development_years_since_latest_evidence")),
    }
    assert all(
        payload["fit_allowed"] is False
        for payload in audit["heldout"].values()
    )


def _reference(audit: dict, metric: str) -> list[float]:
    return [row[metric] for row in audit["review_features"].values() if row[metric] is not None]


def _review_percentile(value: float, reference: list[float]) -> float:
    ordered = sorted(reference)
    assert len(ordered) > 1
    left = bisect_left(ordered, value)
    right = bisect_right(ordered, value)
    rank = (left + right - 1) / 2
    return round(100 * min(1, max(0, rank / (len(ordered) - 1))), 2)


def test_heldout_tradition_span_is_placed_against_review_only_distribution(audit) -> None:
    reference = _reference(audit, "tradition_span_years")
    for code, years in {"DEU": 126, "BRA": 112, "ISL": 114, "SMR": 98}.items():
        row = audit["heldout"][code]
        assert row["tradition_span_years"] == years
        assert row["tradition_span_review_percentile"] == _review_percentile(years, reference)


def test_heldout_development_history_and_recency_remain_separate_features(audit) -> None:
    history = _reference(audit, "development_history_span_years")
    recency = [-years for years in _reference(audit, "development_years_since_latest_evidence")]
    for code, (span, age) in {"DEU": (4, 4), "BRA": (39, 0), "SMR": (63, 63)}.items():
        row = audit["heldout"][code]
        assert row["development_history_span_years"] == span
        assert row["development_years_since_latest_evidence"] == age
        assert row["development_history_span_review_percentile"] == _review_percentile(span, history)
        assert row["development_recency_review_percentile"] == _review_percentile(-age, recency)


def test_missing_heldout_development_evidence_is_not_scored(audit) -> None:
    iceland = audit["heldout"]["ISL"]

    assert iceland["development_history_span_years"] is None
    assert iceland["development_history_span_review_percentile"] is None
    assert iceland["development_years_since_latest_evidence"] is None
    assert iceland["development_recency_review_percentile"] is None
    assert iceland["development_event_types"] == []


def test_audit_limitations_forbid_quality_interpretation(audit) -> None:
    assert any(
        "not fitted rating curves" in limitation
        for limitation in audit["limitations"]
    )
    assert any(
        "not equivalent to higher current football quality" in limitation
        for limitation in audit["limitations"]
    )

    payload = repr(audit).lower()
    assert "'canonical_rating'" not in payload
    assert "'recommended_rating'" not in payload
