"""Export reproducible FIFA calibration review artifacts for CI/manual inspection."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Running a file as `python scripts/foo.py` puts `scripts/` rather than the
# repository root on sys.path. Add the root explicitly so sibling `scripts.*`
# imports work both from CLI and when imported by pytest.
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.audit_fifa_dimension_scores_against_prototype import (
    build_audit as build_dimension_score_audit,
)
from scripts.audit_fifa_prototype_against_signals import (
    build_audit as build_signal_audit,
)
from scripts.build_fifa_dimension_evidence_scores import (
    build_dimension_evidence_scores,
)
from scripts.fifa_review_evidence import calibration_evidence
from scripts.review_fifa_dimension_evidence_v2 import (
    build_review as build_dimension_v2_review,
)
from scripts.build_fifa_structural_features import (
    build_features as build_structural_features,
)
from scripts.audit_fifa_structural_features_heldout import (
    build_audit as build_structural_heldout_audit,
)
from scripts.audit_fifa_structural_feature_hypotheses import (
    build_audit as build_structural_hypothesis_audit,
)
from scripts.audit_fifa_competition_against_2023_ranking import (
    build_audit as build_competition_outcome_audit,
)
from scripts.fifa_review_publication import publish_bundle, read_bundle
from scripts.fifa_review_inputs import input_fingerprints


_NAMES = {
    "dimension_scores": "fifa_dimension_evidence_scores.json",
    "signal_audit": "fifa_prototype_signal_audit.json",
    "dimension_score_audit": "fifa_dimension_score_prototype_audit.json",
    "dimension_v2_review": "fifa_dimension_evidence_v2_review.json",
    "structural_features": "fifa_structural_features.json",
    "structural_heldout_audit": "fifa_structural_heldout_audit.json",
    "structural_hypothesis_audit": "fifa_structural_feature_hypothesis_audit.json",
    "competition_outcome_audit": "fifa_competition_outcome_validation.json",
}


def _reports():
    return {
        "dimension_scores": build_dimension_evidence_scores(),
        "signal_audit": build_signal_audit(),
        "dimension_score_audit": build_dimension_score_audit(),
        "dimension_v2_review": build_dimension_v2_review(),
        "structural_features": build_structural_features(),
        "structural_heldout_audit": build_structural_heldout_audit(),
        "structural_hypothesis_audit": build_structural_hypothesis_audit(),
        "competition_outcome_audit": build_competition_outcome_audit(),
    }


def _summary(reports):
    dimension_scores = reports["dimension_scores"]
    signal_audit = reports["signal_audit"]
    dimension_score_audit = reports["dimension_score_audit"]
    dimension_v2_review = reports["dimension_v2_review"]
    structural_features = reports["structural_features"]
    structural_heldout_audit = reports["structural_heldout_audit"]
    structural_hypothesis_audit = reports["structural_hypothesis_audit"]
    competition_outcome_audit = reports["competition_outcome_audit"]
    return {
        "schema_version": "fifa_calibration_review_bundle.v1",
        "rating_ready": False,
        "country_count": dimension_scores["country_count"],
        "evidence_model_id": dimension_scores["model_id"],
        "dimension_recipe_observed_counts": dimension_scores["recipe_observed_counts"],
        "signal_audit": {
            key: {
                "sample_count": value["sample_count"],
                "spearman_rho": value["spearman_rho"],
                "review_inversion_count": value["review_inversion_count"],
            }
            for key, value in signal_audit["comparisons"].items()
        },
        "dimension_score_audit": {
            key: {
                "sample_count": value["sample_count"],
                "mean_absolute_delta": value["mean_absolute_delta"],
                "mean_signed_delta": value["mean_signed_delta"],
                "maximum_absolute_delta": value["maximum_absolute_delta"],
                "review_count": value["review_count"],
                "review_country_codes": value["review_country_codes"],
            }
            for key, value in dimension_score_audit["recipes"].items()
        },
        "dimension_v2_review": {
            "review_pass": dimension_v2_review["review_pass"],
            "policy_checks_pass": dimension_v2_review["policy_checks_pass"],
            "regression_checks_pass": dimension_v2_review["regression_checks_pass"],
            "measured_improvement": dimension_v2_review["measured_improvement"],
        },
        "structural_features": {
            "country_count": structural_features["country_count"],
            "validation_role_counts": structural_features["validation_role_counts"],
        },
        "structural_heldout_audit": {
            "review_country_codes": structural_heldout_audit["review_country_codes"],
            "heldout_country_codes": structural_heldout_audit["heldout_country_codes"],
            "reference_sample_sizes": structural_heldout_audit["reference_sample_sizes"],
        },
        "structural_hypothesis_audit": {
            key: {
                "sample_count": value["sample_count"],
                "spearman_rho": value["spearman_rho"],
                "decision": value["decision"],
            }
            for key, value in structural_hypothesis_audit["hypotheses"].items()
        },
        "competition_outcome_audit": {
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
        },
        "files": dict(_NAMES),
    }


def _encode(report) -> bytes:
    text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
    return (text + "\n").replace("\n", os.linesep).encode("utf-8")


def _documents(reports):
    return {_NAMES[key]: _encode(value) for key, value in reports.items()}


def read_review(output_dir: Path) -> dict[str, bytes]:
    """Read all nine outputs from one completed publication."""
    return read_bundle(output_dir, frozenset((*_NAMES.values(), "summary.json")))


def export_review(output_dir: Path) -> dict[str, object]:
    """Publish a complete nine-file bundle into a dedicated local directory."""
    expected = frozenset((*_NAMES.values(), "summary.json"))
    with publish_bundle(output_dir, expected) as staged:
        before = input_fingerprints()
        with calibration_evidence():
            reports = _reports()
            documents = _documents(reports)
            # Other sources (including v1 and v2 model definitions) are read
            # again. Every report must agree byte for byte before publication.
            if _documents(_reports()) != documents:
                raise ValueError("FIFA reports changed during calibration export")
        summary = _summary(reports)
        documents["summary.json"] = _encode(summary)
        staged(documents)
        if input_fingerprints() != before:
            raise ValueError("FIFA inputs changed during calibration export")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()

    summary = export_review(args.output_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
