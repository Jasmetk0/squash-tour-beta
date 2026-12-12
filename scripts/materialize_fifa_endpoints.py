"""Rebuild four retrospective FIFA Earth histories from retained project anchors."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import REPORT_YEARS, RESEARCH
from scripts.fifa_history_model import model_histories

CODES = ("KIR", "MNP", "PRK", "TUV")

# Review scope, attribution, event year and availability year independently.
CONTEXT = {
    ("development_quality", "fifa-endpoints-ofc-kir-clinic-2010-v1#kir-clinic"): (
        "KIR", "ofc-kir-clinic-2010", 2010, 2010,
    ),
    ("development_quality", "fifa-endpoints-ofc-kir-referees-2020-v1#kir-online"): (
        "KIR", "ofc-kir-referees-2020", 2020, 2020,
    ),
    ("development_quality", "fifa-kiribati-ofc-2026-v1#kir-ofc-associate-2026"): (
        "KIR", "rus-kir-ofc-kiribati-2026", 2026, 2026,
    ),
    ("squash_tradition", "fifa-kiribati-ofc-2026-v1#kir-ofc-associate-2026"): (
        "KIR", "rus-kir-ofc-kiribati-2026", 2026, 2026,
    ),
    ("squash_access", "fifa-endpoints-nmifa-mnp-pitches-2022-v1#mnp-first-pitch"): (
        "MNP", "nmifa-mnp-pitches-2022", 2018, 2022,
    ),
    ("squash_access", "fifa-endpoints-nmifa-mnp-pitches-2022-v1#mnp-second-pitch"): (
        "MNP", "nmifa-mnp-pitches-2022", 2022, 2022,
    ),
    ("squash_tradition", "fifa-endpoints-afc-mnp-congress-2020-v1#mnp-associate"): (
        "MNP", "afc-mnp-congress-2020", 2009, 2021,
    ),
    ("squash_tradition", "fifa-endpoints-afc-mnp-congress-2020-v1#mnp-member"): (
        "MNP", "afc-mnp-congress-2020", 2020, 2021,
    ),
    ("squash_tradition", "fifa-mnp-afc-current-2026-v1#mnp-afc-member-2026"): (
        "MNP", "mnp-afc-current-2026", 2026, 2026,
    ),
    ("development_quality", "fifa-endpoints-fifa-prk-school-2019-v1#prk-school"): (
        "PRK", "fifa-prk-school-2019", 2019, 2019,
    ),
    ("development_quality", "fifa-dprk-football-history-v1#prk-centre"): (
        "PRK", "twn-prk-fifa-dprk-history", 2020, 2020,
    ),
    ("competition_quality", "fifa-dprk-football-history-v1#prk-divisions"): (
        "PRK", "twn-prk-fifa-dprk-history", 2020, 2020,
    ),
    ("squash_tradition", "fifa-dprk-football-history-v1#prk-founded-1945"): (
        "PRK", "twn-prk-fifa-dprk-history", 1945, 2020,
    ),
    ("squash_tradition", "fifa-endpoints-dprkfa-statutes-2020-v1#prk-affiliations"): (
        "PRK", "dprkfa-statutes-2020", 2020, 2020,
    ),
    ("squash_access", "fifa-endpoints-ofc-tuv-course-2024-v1#tuv-flood"): (
        "TUV", "ofc-tuv-course-2024", 2024, 2024,
    ),
    ("development_quality", "fifa-endpoints-ofc-tuv-agreement-2009-v1#tuv-agreement"): (
        "TUV", "ofc-tuv-agreement-2009", 2009, 2009,
    ),
    ("development_quality", "fifa-endpoints-ofc-tuv-course-2024-v1#tuv-course"): (
        "TUV", "ofc-tuv-course-2024", 2024, 2024,
    ),
    ("squash_tradition", "fifa-endpoints-ofc-tuv-fiji-2007-v1#tuv-status"): (
        "TUV", "ofc-tuv-fiji-2007", 2007, 2007,
    ),
    ("squash_tradition", "fifa-endpoints-ofc-tuv-congress-2006-v1#tuv-claim-2006"): (
        "TUV", "ofc-tuv-congress-2006", 2006, 2006,
    ),
    ("squash_tradition", "fifa-endpoints-ofc-tuv-agreement-2009-v1#tuv-claim-2007"): (
        "TUV", "ofc-tuv-agreement-2009", 2007, 2009,
    ),
    ("squash_tradition", "fifa-tuv-ofc-2026-v1#tuv-ofc-associate-2026"): (
        "TUV", "nru-tuv-ofc-tuvalu-2026", 2026, 2026,
    ),
}


def _check_input(code, name, obs, _direct):
    expected = CONTEXT.get((name, obs.observation_id))
    if (
        expected != (code, obs.source_id, obs.observation_year, REPORT_YEARS.get(obs.source_id))
        or (obs.source_id == "mnp-afc-current-2026" and obs.source_page != 20)
        or obs.earth_country_code != code
        or obs.measurement_type != "structural_event"
        or obs.numeric_value is not None
        or not obs.is_direct_observation
        or obs.is_statistically_modelled
    ):
        raise ValueError(f"{code}: invalid structural context for {name}")


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    result = {}
    for code in CODES:
        key = f"fifa-earth-{code.lower()}-reviewed-structure.v2"
        model = bundle.calibration_models[key]
        spec = model["annual_evidence"]
        if (
            model["calibration_model_id"] != key
            or model["world_id"] != "fifa_earth"
            or model["countries"] != [code]
            or model["data_cutoff"] != bundle.research.data_cutoff.isoformat()
            or model["interpolation"] != "decimal_half_up"
            or set(spec["ratings"]) != set(GAME_ATTRIBUTE_NAMES)
            or not spec["prior"]
            or any(p["medium_from"] is not None for p in spec["ratings"].values())
        ):
            raise ValueError(f"{code}: unexpected calibration scope or confidence")
        expected = {pair for pair, event in CONTEXT.items() if event[0] == code}
        actual = [
            (name, ref) for name, policy in spec["ratings"].items()
            for ref in policy["observation_ids"]
        ]
        if sorted(expected) != sorted(actual):
            raise ValueError(f"{code}: unexpected annual evidence")
        definition = {
            "model_id": key,
            "dimensions": model["attribute_order"],
            "data_cutoff": model["data_cutoff"],
            "interpolation": model["interpolation"],
            "histories": {code: {**spec, "anchor_values": model["anchor_values"][code]}},
        }
        result.update(model_histories(definition, bundle.observations, {}, _check_input))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    histories = build_histories(load_earth_research_bundle(RESEARCH))
    output.mkdir(parents=True, exist_ok=False)
    for code, history in histories.items():
        payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        (output / f"{code}.json").write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
