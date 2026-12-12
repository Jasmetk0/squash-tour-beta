"""Rebuild Timor-Leste's existing authored steps with report-dated context."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import REPORT_YEARS, RESEARCH, citation_timing

MODEL = "fifa-earth-tls-reviewed-structure.v1"
PRIOR = "fifa-tls-som-project-assumptions-v1#tls-early-baseline"
ADMISSION = "fifa-tls-admission-2005-v1#tls-congress-2005"
DEBUT = "fifa-tls-profile-2020-v1#tls-international-debut-2003"
FOUNDATION = "fifa-timor-leste-history-v1#tls-fftl-founded-2002"
CONFIRMATION = "fifa-timor-leste-history-v1#tls-fifa-2005"
# Publication and event years are different for the two retrospective reports.
EVENTS = {
    ADMISSION: ("ofc-tls-admission-2005", 2005, 2005),
    DEBUT: ("fifa-tls-profile-2020", 2003, 2020),
    FOUNDATION: ("tls-som-fifa-timor-leste-history", 2002, 2026),
    CONFIRMATION: ("tls-som-fifa-timor-leste-history", 2005, 2026),
}
NOTES = {
    "squash_tradition": "FIFA admission provides institutional history only. The numeric level remains a project estimate.",
    "competition_quality": "The reported international debut is competition history only. The numeric level remains a project estimate.",
}
PRIOR_NOTE = "Low-confidence project estimate from the latest authored anchor. No eligible source is cited for this dimension."
TERRITORY = (
    "Current Earth Timor-Leste territory; Portuguese, Indonesian/UN-transition and "
    "independent periods are explicit and Indonesia totals are not inherited."
)


def _validate_event(obs):
    if (
        EVENTS.get(obs.observation_id) != (
            obs.source_id, obs.observation_year, REPORT_YEARS.get(obs.source_id)
        )
        or obs.earth_country_code != "TLS"
        or obs.measurement_type != "structural_event"
        or obs.numeric_value is not None
        or not obs.is_direct_observation
        or obs.is_statistically_modelled
    ):
        raise ValueError("Invalid Timor-Leste event or availability")


def build_history(bundle: EarthResearchBundle) -> CountryRatingHistory:
    model = bundle.calibration_models[MODEL]
    evidence = model["annual_evidence"]
    if (
        model["countries"] != ["TLS"] or model["world_id"] != "fifa_earth"
        or model["data_cutoff"] != bundle.research.data_cutoff.isoformat()
        or tuple(model["attribute_order"]) != GAME_ATTRIBUTE_NAMES
        or evidence["prior"] != PRIOR
        or evidence["ratings"] != {
            "squash_tradition": [ADMISSION, FOUNDATION, CONFIRMATION],
            "competition_quality": [DEBUT],
        }
    ):
        raise ValueError("Unexpected Timor-Leste model scope")
    obs = bundle.observations
    prior = obs[PRIOR]
    if (
        prior.earth_country_code != "TLS" or prior.is_direct_observation
        or prior.measurement_type != "project_authored_assumption"
        or prior.observation_year is not None or prior.period_start_year is not None
        or prior.numeric_value is not None or prior.is_statistically_modelled
    ):
        raise ValueError("Invalid Timor-Leste project prior")
    for key in EVENTS:
        _validate_event(obs[key])

    anchors = {int(y): row for y, row in model["anchor_values"]["TLS"].items()}
    if sorted(anchors) != [1955, 2002, 2003, 2005, 2026]:
        raise ValueError("Unexpected Timor-Leste anchor years")
    years = {}
    entity = "Portuguese Timor"
    for year in range(1955, 2027):
        if year == 1975:
            entity = "East Timor under Indonesian/UN transition"
        if year == 2002:
            entity = "Timor-Leste"
        anchor = max(y for y in anchors if y <= year)
        ratings = {}
        for i, name in enumerate(GAME_ATTRIBUTE_NAMES):
            ids = [PRIOR] + [
                key for key in evidence["ratings"].get(name, [])
                if citation_timing(obs[key], year) == "report_by_year"
            ]
            ratings[name] = {
                "value": anchors[anchor][i],
                "method": "derived_estimate",
                "confidence": "low",
                "source_ids": list(dict.fromkeys(obs[key].source_id for key in ids)),
                "observation_ids": ids,
                "rationale": NOTES[name] if len(ids) > 1 else PRIOR_NOTE,
                "anchor_years": [anchor],
                "calibration_model_id": MODEL,
            }
        years[year] = {
            "historical_entity": entity, "territory_mapping_note": TERRITORY, "ratings": ratings,
        }
    return CountryRatingHistory(reference_year=2026, data_cutoff=model["data_cutoff"], years=years)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    history = build_history(load_earth_research_bundle(RESEARCH))
    output.mkdir(parents=True, exist_ok=False)
    payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
    (output / "TLS.json").write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
