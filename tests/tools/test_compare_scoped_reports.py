"""Refuse misleading local speed claims from incomplete or mismatched reports."""

import json
from uuid import uuid4

import pytest

from tools.compare_scoped_reports import compare, main

pytestmark = pytest.mark.smoke


def observation(mode, wall=10, *, collection=3):
    return {
        "schema": 2, "run_id": uuid4().hex,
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
    ({"schema": 1}, "Unsupported local report schema"),
    ({"schema": True}, "Unsupported local report schema"),
    ({"run_id": "unexpected"}, "malformed local run identity"),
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


def test_copied_reports_cannot_count_as_independent_execution_arms(tmp_path, monkeypatch, capsys):
    # Distinct filenames alone do not prove an independent execution.
    first, second = observation("reference"), observation("scoped")
    sources = [first, second, first.copy(), second.copy()]
    paths = []
    for index, report in enumerate(sources):
        path = tmp_path / f"arm-{index}.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        paths.append(str(path))
    monkeypatch.setattr("sys.argv", ["compare_scoped_reports.py", *paths])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert "Duplicate local run identity" in captured.err
    assert captured.out == ""


def test_run_identity_cannot_repeat_across_execution_modes():
    first = observation("reference")
    second = {**first, "mode": "scoped"}
    with pytest.raises(ValueError, match="Duplicate local run identity"):
        compare([first, second])
