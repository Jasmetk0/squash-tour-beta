"""The calibration export shares validated inputs only within one invocation."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from copy import deepcopy

import pytest

from scripts import fifa_review_evidence as evidence
from scripts import export_fifa_calibration_review as export


pytestmark = pytest.mark.pr_critical


def test_consumers_have_independent_nested_data_and_a_bounded_lifetime(monkeypatch):
    record = {"countries": {"AAA": [{"numeric_value": 1}]}}
    calls = []

    def build():
        calls.append(True)
        return deepcopy(record)

    monkeypatch.setattr(evidence, "build_index", build)
    with evidence.calibration_evidence():
        copied = copy_context()
        private = evidence.review_evidence()
        private["countries"]["AAA"][0]["numeric_value"] = 9
        assert evidence.review_evidence() == record
        assert len(calls) == 1
        with ThreadPoolExecutor(max_workers=1) as pool:
            other = pool.submit(copied.run, evidence.review_evidence).result()
        assert other == record and len(calls) == 2
        with evidence.calibration_evidence():
            assert evidence.review_evidence() == record
        assert len(calls) == 4
        assert evidence.review_evidence() == record
    assert len(calls) == 5
    record["countries"].clear()
    assert copied.run(evidence.review_evidence) == record
    assert evidence.review_evidence() == record
    assert len(calls) == 7


def test_failed_validation_cannot_publish_or_poison_the_next_export(monkeypatch, tmp_path):
    record = {"countries": {}, "flag": True}
    monkeypatch.setattr(evidence, "build_index", lambda: deepcopy(record))

    def change():
        record["flag"] = 1
        return {}

    monkeypatch.setattr(export, "build_dimension_evidence_scores", change)
    for name in (
        "build_signal_audit", "build_dimension_score_audit", "build_dimension_v2_review",
        "build_structural_features", "build_structural_heldout_audit",
        "build_structural_hypothesis_audit", "build_competition_outcome_audit",
    ):
        monkeypatch.setattr(export, name, evidence.review_evidence)
    previous = tmp_path / "summary.json"
    previous.write_bytes(b"previous export")
    with pytest.raises(ValueError, match="evidence changed"):
        export.export_review(tmp_path)
    assert list(tmp_path.iterdir()) == [previous]
    assert previous.read_bytes() == b"previous export"
    assert evidence.review_evidence()["flag"] is not True


def test_exception_expires_copied_context_and_revalidates(monkeypatch):
    def invalid():
        raise ValueError("stale manifest")

    monkeypatch.setattr(evidence, "build_index", lambda: {})
    with pytest.raises(RuntimeError, match="audit failed"):
        with evidence.calibration_evidence():
            copied = copy_context()
            raise RuntimeError("audit failed")
    monkeypatch.setattr(evidence, "build_index", invalid)
    with pytest.raises(ValueError, match="stale manifest"):
        copied.run(evidence.review_evidence)
    with pytest.raises(ValueError, match="stale manifest"):
        with evidence.calibration_evidence():
            pytest.fail("unvalidated input")
