"""Rebuild the four reviewed African FIFA Earth histories from fixed v2 inputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import REPORT_YEARS, RESEARCH
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories

CODES = ("CAF", "COG", "COD", "SOM")
# The two associations named Congo must be resolved independently of spelling.
ASSOCIATIONS = {
    "CAF": "central-african-republic", "COG": "congo", "COD": "congo-dr", "SOM": "somalia",
}
EVENTS = {
    "fifa-review-bounds-caf-centre-2024-v1#caf-centre": (
        "CAF", "fifa-audit-caf-centre-2024", 2024, 2024,
        {"squash_access", "development_quality"},
    ),
    "fifa-review-bounds-cod-committee-2023-v1#cod-committee": (
        "COD", "fifa-audit-cod-committee-2023", 2023, 2023,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-cod-statutes-2022-v1#cod-lineage": (
        "COD", "fifa-audit-cod-statutes-2022", 1919, 2022,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-cog-suspension-2025-v1#cog-suspension": (
        "COG", "fifa-audit-cog-suspension-2025", 2025, 2025,
        {"competition_quality"},
    ),
    "fifa-review-bounds-fifa-affiliations-2018-v1#caf-fifa-list": (
        "CAF", "fifa-audit-fifa-affiliations-2018", 1964, 2019,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-affiliations-2018-v1#cod-fifa-list": (
        "COD", "fifa-audit-fifa-affiliations-2018", 1964, 2019,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-affiliations-2018-v1#cog-fifa-list": (
        "COG", "fifa-audit-fifa-affiliations-2018", 1964, 2019,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-affiliations-2018-v1#som-fifa-list": (
        "SOM", "fifa-audit-fifa-affiliations-2018", 1962, 2019,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-foundations-2021-v1#caf-founded": (
        "CAF", "fifa-audit-fifa-foundations-2021", 1961, 2021,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-foundations-2021-v1#cod-founded": (
        "COD", "fifa-audit-fifa-foundations-2021", 1919, 2021,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-foundations-2021-v1#cog-founded": (
        "COG", "fifa-audit-fifa-foundations-2021", 1962, 2021,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-foundations-2021-v1#som-founded": (
        "SOM", "fifa-audit-fifa-foundations-2021", 1951, 2021,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-som-banadir-2017-v1#som-banadir": (
        "SOM", "fifa-audit-som-banadir-2017", 2009, 2017,
        {"squash_access"},
    ),
    "fifa-review-bounds-som-mogadishu-2020-v1#som-mogadishu": (
        "SOM", "fifa-audit-som-mogadishu-2020", 2020, 2020,
        {"squash_access"},
    ),
}
SINGLE_REPORT_YEAR = {
    "fifa-audit-caf-centre-2024", "fifa-audit-cog-suspension-2025",
    "fifa-audit-cod-committee-2023", "fifa-audit-som-banadir-2017",
    "fifa-audit-som-mogadishu-2020",
}
BIG = "fifa-big-count-2006"
PRO = "fifa-professional-2023"
SURVEYS = {
    "players_all_registered_and_unregistered": (BIG, 2006, 2007, "all-players"),
    "players_registered_or_association_reported": (BIG, 2006, 2007, "registered"),
    "clubs_reported": (BIG, 2006, 2007, "clubs"),
    "professional_male_players_reported": (PRO, 2023, 2024, "players"),
    "professional_clubs_reported": (PRO, 2023, 2024, "clubs"),
}


def _survey_ids(code: str, name: str) -> set[str]:
    if name == "squash_popularity":
        fields = ("all-players",)
    elif name in {"squash_access", "development_quality"}:
        fields = ("registered", "clubs")
    elif name in {"competition_quality", "elite_support"} and code == "COD":
        return {f"{PRO}-{field}-v2#congo-dr-p82" for field in ("players", "clubs")}
    else:
        return set()
    return {f"{BIG}-{field}-v2#{ASSOCIATIONS[code]}" for field in fields}


def _check_input(code, name, obs, direct):
    key = obs.observation_id
    report = REPORT_YEARS.get(obs.source_id)
    if key in EVENTS:
        country, source, year, first, names = EVENTS[key]
        if (
            code != country or obs.earth_country_code != code or name not in names
            or (obs.source_id, obs.observation_year, report) != (source, year, first)
            or obs.measurement_type != "structural_event" or obs.numeric_value is not None
            or obs.is_direct_observation is not True or obs.is_statistically_modelled is not False
        ):
            raise ValueError(f"{code}: invalid structural context for {name}")
        return
    spec = SURVEYS.get(obs.measurement_type)
    if (
        spec is None or key not in _survey_ids(code, name)
        or (obs.source_id, obs.observation_year, report) != spec[:3]
        or not key.startswith(f"{spec[0]}-{spec[3]}-v2#")
        or direct.get(key) != code or obs.earth_country_code not in (code, None)
        or obs.numeric_value is None or (obs.source_id == PRO and obs.source_page != 82)
    ):
        raise ValueError(f"{code}: invalid survey identity or measure for {name}")


def _definition(code, model, cutoff):
    key = f"fifa-earth-{code.lower()}-reviewed-structure.v2"
    evidence = model["annual_evidence"]
    if (
        model["calibration_model_id"] != key or model["world_id"] != "fifa_earth"
        or model["countries"] != [code] or model["data_cutoff"] != cutoff
        or model["interpolation"] != "decimal_half_up" or not evidence["prior"]
        or set(evidence["ratings"]) != set(GAME_ATTRIBUTE_NAMES)
    ):
        raise ValueError(f"{code}: unexpected model or evidence scope")
    for name, policy in evidence["ratings"].items():
        local = {
            ref for ref, (country, _, _, _, names) in EVENTS.items()
            if code == country and name in names
        }
        limits = {
            ref: EVENTS[ref][3] for ref in local if EVENTS[ref][1] in SINGLE_REPORT_YEAR
        }
        if (
            sorted(policy["observation_ids"]) != sorted(local | _survey_ids(code, name))
            or policy.get("cited_through", {}) != limits or policy.get("snapshot_only")
            or policy["medium_from"] is not None
        ):
            raise ValueError(f"{code}: unexpected context, duration or confidence for {name}")
    return {
        "model_id": key, "dimensions": model["attribute_order"], "data_cutoff": cutoff,
        "interpolation": model["interpolation"],
        "histories": {code: {**evidence, "anchor_values": model["anchor_values"][code]}},
    }


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    result = {}
    for code in CODES:
        key = f"fifa-earth-{code.lower()}-reviewed-structure.v2"
        definition = _definition(code, bundle.calibration_models[key], bundle.research.data_cutoff.isoformat())
        result.update(model_histories(definition, bundle.observations, direct, _check_input))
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
