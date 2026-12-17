"""Refuse misleading local speed claims from incomplete or mismatched reports."""

import pytest

from tools.compare_scoped_reports import compare

pytestmark = pytest.mark.smoke


def observation(mode, wall=10, *, collection=3):
    return {
        "mode": mode, "partition": None,
        "plan_sha256": "1" * 64, "case_sha256": "2" * 64,
        "fixture_sha256": "3" * 64, "phase_sha256": "4" * 64,
        "selected": 7, "pytest_wall_seconds": wall,
        "collection_seconds": collection,
        "phase_counts": {"setup:passed": 7, "call:passed": 7, "teardown:passed": 7},
    }


def test_equal_execution_arms_report_medians_and_bound_the_claim():
    summary = compare([
        observation("reference", 10), observation("scoped", 5),
        observation("scoped", 5.5), observation("reference", 11),
    ])
    assert summary["selected"] == 7
    assert summary["observed_wall_ratio"] == 2
    assert summary["reference"]["arms"] == summary["scoped"]["arms"] == 2
    assert "not CI attestation" in summary["scope"]


@pytest.mark.parametrize(("updates", "reason"), [
    ({"partition": 2}, "partition"),
    ({"mode": "plan"}, "partition"),
    ({"phase_sha256": "5" * 64}, "outcomes differ"),
    ({"fixture_sha256": "5" * 64}, "outcomes differ"),
    ({"plan_sha256": "5" * 64}, "outcomes differ"),
    ({"case_sha256": "unexpected"}, "malformed report identity"),
    ({"phase_counts": {"setup:passed": 7, "call:passed": 6, "teardown:passed": 7}}, "one passed"),
    ({"pytest_wall_seconds": float("inf")}, "timing"),
    ({"pytest_wall_seconds": 0.1}, "timing"),
])
def test_local_report_comparison_refuses_evidence_or_timing_drift(updates, reason):
    with pytest.raises(ValueError, match=reason):
        compare([observation("reference"), {**observation("scoped"), **updates}])


def test_an_incomplete_pair_is_not_a_comparison():
    with pytest.raises(ValueError, match="equal nonzero"):
        compare([observation("reference")])
