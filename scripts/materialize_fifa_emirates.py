"""Rebuild the UAE from retained anchors and publication-dated evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory
from scripts.audit_fifa_history import RESEARCH
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories
from scripts.migrate_fifa_survey_dates import NOTES as SURVEY_NOTES

GOVERNANCE = {
    "fifa-review-bounds-uaefa-statutes-2018-v1#are-registration": (
        "fifa-audit-uaefa-statutes-2018", 1972,
    ),
    "fifa-review-bounds-wam-uaefa-2020-v1#are-first-term": (
        "fifa-audit-wam-uaefa-2020", 1971,
    ),
    "fifa-review-bounds-wam-uaefa-2020-v1#are-wam-membership": (
        "fifa-audit-wam-uaefa-2020", 1972,
    ),
    "fifa-review-bounds-conmebol-congress-1974-v1#are-ratification": (
        "fifa-audit-conmebol-congress-1974", 1974,
    ),
    "fifa-review-bounds-fifa-affiliations-2018-v1#are-fifa-list": (
        "fifa-audit-fifa-affiliations-2018", 1974,
    ),
    "fifa-review-bounds-fifa-foundations-2021-v1#are-founded-1971": (
        "fifa-audit-fifa-foundations-2021", 1971,
    ),
    "fifa-review-bounds-uaefa-programme-2024-25-v1#are-founded-1972": (
        "fifa-audit-uaefa-programme-2024-25", 1972,
    ),
    "fifa-review-bounds-uaefa-programme-2024-25-v1#are-membership-claim": (
        "fifa-audit-uaefa-programme-2024-25", 1972,
    ),
    "fifa-review-bounds-uaefa-programme-2024-25-v1#are-regional-claim": (
        "fifa-audit-uaefa-programme-2024-25", 1974,
    ),
}
ORGANISED = {"players_registered_or_association_reported", "clubs_reported"}
PROFESSIONAL = {"professional_male_players_reported", "professional_clubs_reported"}
MEASURES = {
    "squash_popularity": {"players_all_registered_and_unregistered"},
    "squash_access": ORGANISED,
    "development_quality": ORGANISED,
    "competition_quality": PROFESSIONAL,
    "elite_support": PROFESSIONAL,
}


def _check_input(code, name, obs, direct):
    if name == "squash_tradition":
        if (
            obs.earth_country_code != code or obs.measurement_type != "structural_event"
            or GOVERNANCE.get(obs.observation_id) != (obs.source_id, obs.observation_year)
            or obs.numeric_value is not None
        ):
            raise ValueError(f"{code}: invalid governance event for {name}")
        return
    professional = name in {"competition_quality", "elite_support"}
    if (
        direct.get(obs.observation_id) != code
        or obs.earth_country_code not in (None, code)
        or obs.measurement_type not in MEASURES.get(name, ())
        or obs.source_id != ("fifa-professional-2023" if professional else "fifa-big-count-2006")
        or obs.observation_year != (2023 if professional else 2006)
        or obs.numeric_value is None
        or (professional and obs.source_page != 60)
    ):
        raise ValueError(f"{code}: invalid survey identity or measure for {name}")


def build_history(bundle: EarthResearchBundle) -> CountryRatingHistory:
    model = bundle.calibration_models["fifa-earth-are-model.v1"]
    if model["countries"] != ["ARE"] or model["data_cutoff"] != bundle.research.data_cutoff.isoformat():
        raise ValueError("Unexpected UAE model territory or cutoff")
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    # Keep the original ARE model identifier and anchor table in their native format.
    spec = {**model["annual_evidence"], "anchor_values": model["anchor_values"]["ARE"]}
    definition = {
        **model, "model_id": model["calibration_model_id"], "histories": {"ARE": spec},
    }
    history = model_histories(definition, bundle.observations, direct, _check_input)["ARE"]
    # Preserve the survey migration's explicit boundary notes for the five
    # low-confidence ratings just before their first available reports.
    raw = history.model_dump()
    for name in MEASURES:
        year, note = (2023, 1) if name in {"competition_quality", "elite_support"} else (2006, 2)
        rating = raw["years"][year]["ratings"][name]
        if rating["observation_ids"] != [spec["prior"]]:
            raise ValueError(f"ARE: unexpected survey fallback for {name}")
        rating["rationale"] = SURVEY_NOTES[note]
    return CountryRatingHistory.model_validate(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    history = build_history(load_earth_research_bundle(RESEARCH))
    output.mkdir(parents=True, exist_ok=False)
    payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
    (output / "ARE.json").write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
