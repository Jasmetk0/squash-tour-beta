"""Rebuild eleven FIFA histories using the dated survey and institutional inputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import (
    EARTH_COUNTRY_CODE_ALIASES,
    EarthResearchBundle,
    load_earth_research_bundle,
)
from beta_engine.domain.countries.rating_history import CountryRatingHistory
from scripts.audit_fifa_history import RESEARCH
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories

# Report pages identify the association even when one or both counts are absent.
PAGES = {
    "AGO": 71, "BGD": 21, "CIV": 83, "CMR": 77, "DZA": 70, "ETH": 89,
    "IRN": 31, "IRQ": 32, "JOR": 34, "LBY": 98, "TUN": 120,
}
FOUNDING_CLAIMS = {
    "fifa-iran-founding-context-v1#irn-founded-1920": (1920, "fifa-competitive-balance-2020-irq-jor"),
    "fifa-iran-history-v1#irn-federation-1946": (1946, "afc-iran-bid-2027"),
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


def research_code(code: str) -> str:
    """Preserve the original research filename and calibration key."""
    return "ANG" if code == "AGO" else code


def _check_input(code, name, obs, direct):
    key = obs.observation_id
    if obs.source_id in {"fifa-big-count-2006", "fifa-professional-2023"}:
        pro = obs.source_id == "fifa-professional-2023"
        if (
            direct.get(key) != code or obs.earth_country_code not in (None, code)
            or obs.measurement_type not in MEASURES.get(name, ())
            or (obs.measurement_type in PROFESSIONAL) != pro
            or obs.observation_year != (2023 if pro else 2006)
            or obs.numeric_value is None or (pro and obs.source_page != PAGES[code])
        ):
            raise ValueError(f"{code}: invalid survey identity or measure for {name}")
        return
    if (
        obs.earth_country_code != code or obs.numeric_value is not None
        or obs.observation_year is None or obs.is_direct_observation is not True
    ):
        raise ValueError(f"{code}: invalid institutional event for {name}")
    if key in FOUNDING_CLAIMS:
        if (
            code != "IRN" or obs.measurement_type != "structural_event"
            or (obs.observation_year, obs.source_id) != FOUNDING_CLAIMS[key]
            or "context_only" not in obs.quality_flags
        ):
            raise ValueError("Invalid disputed founding context")
    elif obs.measurement_type not in {"football_structural_event", "sport_structural_event"}:
        raise ValueError(f"{code}: unreviewed structural measure")


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    histories = {}
    for code in PAGES:
        # Keep the association's original model ID and anchor key.
        stored = research_code(code)
        model_id = f"fifa-earth-{stored.lower()}-model.v1"
        model = bundle.calibration_models[model_id]
        if (
            model["countries"] != [stored] or EARTH_COUNTRY_CODE_ALIASES.get(stored, stored) != code
            or model["data_cutoff"] != bundle.research.data_cutoff.isoformat()
        ):
            raise ValueError(f"{code}: inconsistent model territory or cutoff")
        spec = {**model["annual_evidence"], "anchor_values": model["anchor_values"][stored]}
        if code == "IRN" and spec.get("conflicting_dates") != [list(FOUNDING_CLAIMS)]:
            raise ValueError("Missing Iranian founding dispute")
        definition = {**model, "model_id": model_id, "histories": {code: spec}}
        histories.update(model_histories(definition, bundle.observations, direct, _check_input))
    return histories


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    histories = build_histories(load_earth_research_bundle(RESEARCH))
    output.mkdir(parents=True, exist_ok=False)
    for code, history in histories.items():
        payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        (output / f"{research_code(code)}.json").write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
