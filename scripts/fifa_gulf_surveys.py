"""Shared survey inputs for the UAE and Qatar annual models."""
from __future__ import annotations

from beta_engine.application.earth_package_builder import EarthResearchBundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories
from scripts.migrate_fifa_survey_dates import NOTES as SURVEY_NOTES

ORGANISED = {"players_registered_or_association_reported", "clubs_reported"}
PROFESSIONAL = {"professional_male_players_reported", "professional_clubs_reported"}
MEASURES = {
    "squash_popularity": {"players_all_registered_and_unregistered"},
    "squash_access": ORGANISED,
    "development_quality": ORGANISED,
    "competition_quality": PROFESSIONAL,
    "elite_support": PROFESSIONAL,
}


def check_survey(code, name, obs, direct):
    professional = name in {"competition_quality", "elite_support"}
    if (
        direct.get(obs.observation_id) != code
        or obs.earth_country_code not in (None, code)
        or obs.measurement_type not in MEASURES.get(name, ())
        or obs.source_id != ("fifa-professional-2023" if professional else "fifa-big-count-2006")
        or obs.observation_year != (2023 if professional else 2006)
        or obs.numeric_value is None
        or (professional and obs.source_page != {"ARE": 60, "QAT": 51}[code])
    ):
        raise ValueError(f"{code}: invalid survey identity or measure for {name}")


def build_survey_history(bundle: EarthResearchBundle, code: str, check_input) -> CountryRatingHistory:
    key = f"fifa-earth-{code.lower()}-model.v1"
    model = bundle.calibration_models[key]
    if (
        model["countries"] != [code] or model["calibration_model_id"] != key
        or model["world_id"] != "fifa_earth"
        or model["data_cutoff"] != bundle.research.data_cutoff.isoformat()
    ):
        raise ValueError(f"{code}: unexpected model, territory or cutoff")
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    # Keep the original model identifier and anchor table in their native format.
    spec = {**model["annual_evidence"], "anchor_values": model["anchor_values"][code]}
    definition = {
        **model, "model_id": model["calibration_model_id"], "histories": {code: spec},
    }
    history = model_histories(definition, bundle.observations, direct, check_input)[code]
    # Preserve the survey migration's explicit boundary notes for the five
    # low-confidence ratings just before their first available reports.
    raw = history.model_dump()
    for name in MEASURES:
        year, note = (2023, 1) if name in {"competition_quality", "elite_support"} else (2006, 2)
        rating = raw["years"][year]["ratings"][name]
        if rating["observation_ids"] != [spec["prior"]]:
            raise ValueError(f"{code}: unexpected survey fallback for {name}")
        rating["rationale"] = SURVEY_NOTES[note]
    return CountryRatingHistory.model_validate(raw)
