"""Rebuild FRO, USA and ZAF from prototype numbers and reviewed, dated evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import (
    EarthResearchBundle,
    load_earth_research_bundle,
)
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import RESEARCH, citation_timing
from scripts.build_fifa_observation_identity_resolutions import build_big_count_resolution_set
from scripts.materialize_fifa_earth_prototype import materialise

MODEL = RESEARCH.parent / "calibration/fifa_fro_usa_zaf_review_model_v1.json"
ANCHORS = RESEARCH.parent / "fifa_earth_prototype_anchors_v2.json"
CODES = ("FRO", "USA", "ZAF")


def _rating(number, policy, year, model_id, prior, observations):
    eligible = [
        obs for obs in observations
        if citation_timing(obs, year) in {"dated_context", "report_by_year"}
    ]
    if eligible:
        contexts = policy["context_from"]
        start = max(int(key) for key in contexts if int(key) <= year)
        reason = "Retrospective project estimate. " + contexts[str(start)]
        medium = any(lo <= year <= hi for lo, hi in policy["medium_years"])
    else:
        eligible = [prior]
        reason = (
            "Low-confidence project backcast. No eligible dated observation for this "
            "dimension. The prototype supplies a game estimate only."
        )
        medium = False
    return {
        "value": number["value"],
        "method": "derived_estimate",
        "confidence": "medium" if medium else "low",
        "source_ids": list(dict.fromkeys(obs.source_id for obs in eligible)),
        "observation_ids": [obs.observation_id for obs in eligible],
        "rationale": reason,
        "anchor_years": number["anchor_years"],
        "calibration_model_id": model_id,
    }


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    # Read the model directly so removing the three generated histories does
    # not remove the only references to the definition needed to rebuild them.
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    anchors = json.loads(ANCHORS.read_text(encoding="utf-8"))
    prototype = materialise(anchors, earth_country_codes=set(anchors["countries"]))
    direct = {
        row.observation_id: row.earth_country_code
        for row in build_big_count_resolution_set().resolutions
        if row.status == "direct"
    }
    histories = {}
    for code in CODES:
        spec = model["annual_evidence"][code]
        prior = bundle.observations[spec["prior_id"]]
        if (
            prior.earth_country_code != code
            or prior.measurement_type != "project_authored_assumption"
            or prior.numeric_value is not None
            or prior.observation_year is not None
            or prior.period_end_year is not None
        ):
            raise ValueError(f"{code}: expected an undated local project prior")
        candidates = {}
        for name in GAME_ATTRIBUTE_NAMES:
            ids = spec["dimensions"][name]["observation_ids"]
            candidates[name] = [bundle.observations[key] for key in ids]
            for obs in candidates[name]:
                if obs.source_id == "fifa-big-count-2006":
                    territory = direct.get(obs.observation_id)
                elif obs.measurement_type == "football_structural_event":
                    territory = obs.earth_country_code
                else:
                    raise ValueError(f"{code}: unreviewed evidence type for {name}")
                if territory != code or obs.observation_year is None:
                    raise ValueError(f"{code}: unresolved territory or date for {obs.observation_id}")

        template = prototype["countries"][code]
        years = {}
        for year, entry in template["years"].items():
            years[year] = {
                **entry,
                "ratings": {
                    name: _rating(
                        entry["ratings"][name], spec["dimensions"][name], year,
                        model["model_id"], prior, candidates[name],
                    )
                    for name in GAME_ATTRIBUTE_NAMES
                },
            }
        histories[code] = CountryRatingHistory(
            reference_year=template["reference_year"],
            data_cutoff=bundle.research.data_cutoff,
            years=years,
        )
    return histories


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    histories = build_histories(load_earth_research_bundle(RESEARCH))
    args.output.mkdir(parents=True, exist_ok=False)
    for code, history in histories.items():
        (args.output / f"{code}.json").write_text(
            json.dumps(history.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
