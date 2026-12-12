"""Rebuild Ecuador from its retained trajectory and publication-dated evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory
from scripts.audit_fifa_history import RESEARCH
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories

MODEL = RESEARCH.parent / "calibration/fifa_ecu_model_v1.json"
GOVERNANCE = {
    "fifa-structural-ecuador-history-v1#ecu-national-sports-federation-1925": 1925,
    "fifa-structural-ecuador-history-v1#ecu-football-association-board-1967": 1967,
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
    if obs.source_id == "fef-ecuador-statutes-2022":
        if (
            obs.earth_country_code != code or obs.measurement_type != "football_structural_event"
            or obs.observation_id not in GOVERNANCE
            or obs.observation_year != GOVERNANCE[obs.observation_id]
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
        or (professional and obs.source_page != 176)
    ):
        raise ValueError(f"{code}: invalid survey identity or measure for {name}")


def build_history(bundle: EarthResearchBundle) -> CountryRatingHistory:
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    if model["countries"] != ["ECU"] or model["data_cutoff"] != bundle.research.data_cutoff.isoformat():
        raise ValueError("Unexpected Ecuador model territory or cutoff")
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    # Keep the original ECU model identifier and anchor table in their native format.
    spec = {**model["annual_evidence"], "anchor_values": model["anchor_values"]["ECU"]}
    definition = {
        **model, "model_id": model["calibration_model_id"], "histories": {"ECU": spec},
    }
    return model_histories(definition, bundle.observations, direct, _check_input)["ECU"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    history = build_history(load_earth_research_bundle(RESEARCH))
    output.mkdir(parents=True, exist_ok=False)
    payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
    (output / "ECU.json").write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
