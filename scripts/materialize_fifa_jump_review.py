"""Rebuild four low-confidence FIFA histories with independently dated reports."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import REPORT_YEARS, RESEARCH, citation_timing

CODES = ("SGP", "FSM", "AND", "RUS")
PRIOR_NOTE = "Low-confidence project estimate from the latest authored anchor. No eligible source is cited for this dimension."

# Territory, dimension, source, event year and optional final citation year.
# Publication bounds are maintained in the common chronology register.
EVENTS = {
    "fifa-review-sgp-national-league-1975-v1#sgp-league": (
        "SGP", "competition_quality", "sgp-national-league-1975", 1975, None,
    ),
    "fifa-review-sgp-training-1980-v1#sgp-fields": (
        "SGP", "squash_access", "sgp-training-1980", 1980, 1980,
    ),
    "fifa-review-sgp-training-1980-v1#sgp-training": (
        "SGP", "development_quality", "sgp-training-1980", 1980, 1980,
    ),
    "fifa-review-sgp-pro-league-1996-v1#sgp-pro-league": (
        "SGP", "competition_quality", "sgp-pro-league-1996", 1996, None,
    ),
    "fifa-review-sgp-academy-2000-v1#sgp-centres": (
        "SGP", "squash_access", "sgp-academy-2000", 2000, 2000,
    ),
    "fifa-review-sgp-academy-2000-v1#sgp-academy": (
        "SGP", "development_quality", "sgp-academy-2000", 2000, None,
    ),
    "fifa-review-sgp-relaunch-2018-v1#sgp-relaunch": (
        "SGP", "competition_quality", "sgp-relaunch-2018", 2018, None,
    ),
    "fifa-gap5-sgp-association-2026-v1#sgp-association-2026": (
        "SGP", "development_quality", "fifa-gap5-sgp-2026", 2026, None,
    ),
    "fifa-review-ofc-fsm-games-2003-v1#fsm-games-2003": (
        "FSM", "competition_quality", "ofc-fsm-games-2003", 2003, 2003,
    ),
    "fifa-review-ofc-fsm-congress-2006-v1#fsm-congress": (
        "FSM", "squash_tradition", "ofc-fsm-congress-2006", 2006, None,
    ),
    "fifa-review-ofc-fsm-preparation-2015-v1#fsm-preparation": (
        "FSM", "elite_support", "ofc-fsm-preparation-2015", 2015, 2015,
    ),
    "fifa-review-uefa-directory-2005-06-v1#and-directory-founded": (
        "AND", "squash_tradition", "uefa-directory-2005-06", 1994, None,
    ),
    "fifa-review-uefa-directory-2005-06-v1#and-directory-membership": (
        "AND", "squash_tradition", "uefa-directory-2005-06", 1996, None,
    ),
    "fifa-review-uefa-directory-2005-06-v1#rus-directory-founded": (
        "RUS", "squash_tradition", "uefa-directory-2005-06", 1912, None,
    ),
    "fifa-review-uefa-directory-2005-06-v1#rus-directory-uefa": (
        "RUS", "squash_tradition", "uefa-directory-2005-06", 1954, None,
    ),
    "fifa-review-uefa-directory-2005-06-v1#rus-directory-formation": (
        "RUS", "squash_tradition", "uefa-directory-2005-06", 1992, None,
    ),
    "fifa-review-uefa-and-development-2017-v1#and-club-report": (
        "AND", "competition_quality", "uefa-and-development-2017", 1997, None,
    ),
    "fifa-review-uefa-and-development-2017-v1#and-school-report": (
        "AND", "development_quality", "uefa-and-development-2017", 1998, None,
    ),
    "fifa-review-uefa-rus-suspension-2022-v1#rus-suspended-2022": (
        "RUS", "competition_quality", "uefa-rus-suspension-2022", 2022, None,
    ),
    "fifa-uefa-andorra-history-v1#and-federation-1994": (
        "AND", "squash_tradition", "and-mne-uefa-andorra-history", 1994, None,
    ),
    "fifa-uefa-andorra-history-v1#and-affiliation-1996": (
        "AND", "squash_tradition", "and-mne-uefa-andorra-history", 1996, None,
    ),
    "fifa-uefa-andorra-history-v1#and-european-club-1997": (
        "AND", "competition_quality", "and-mne-uefa-andorra-history", 1997, None,
    ),
    "fifa-uefa-andorra-history-v1#and-enfaf-1998": (
        "AND", "development_quality", "and-mne-uefa-andorra-history", 1998, None,
    ),
    "fifa-uefa-andorra-history-v1#and-stadium-2014": (
        "AND", "squash_access", "and-mne-uefa-andorra-history", 2014, None,
    ),
    "fifa-uefa-andorra-history-v1#and-strategy-2021": (
        "AND", "development_quality", "and-mne-uefa-andorra-history", 2021, 2024,
    ),
    "fifa-russia-football-history-v1#rus-vfs-founded-1912": (
        "RUS", "squash_tradition", "rus-kir-uefa-russia-history", 1912, None,
    ),
    "fifa-russia-football-history-v1#rus-post-ussr-1992": (
        "RUS", "squash_tradition", "rus-kir-uefa-russia-history", 1992, None,
    ),
    "fifa-fsm-ofc-2015-v1#fsm-pacific-games-2015": (
        "FSM", "competition_quality", "cog-fsm-ofc-fsm-2015", 2015, 2015,
    ),
}


def _validate_event(code, name, obs, last):
    expected = EVENTS.get(obs.observation_id)
    if (
        expected != (code, name, obs.source_id, obs.observation_year, last)
        or obs.earth_country_code != code or obs.source_id not in REPORT_YEARS
        or obs.measurement_type != "structural_event" or not obs.source_locator
        or obs.numeric_value is not None or not obs.is_direct_observation
        or obs.is_statistically_modelled
    ):
        raise ValueError(f"{code}: invalid event, attribution or scope for {name}")


def _build(code: str, bundle: EarthResearchBundle) -> CountryRatingHistory:
    key = f"fifa-earth-{code.lower()}-reviewed-structure.v1"
    model = bundle.calibration_models[key]
    spec = model["annual_evidence"]
    anchors = {int(y): row for y, row in model["anchor_values"][code].items()}
    if (
        model["world_id"] != "fifa_earth" or model["countries"] != [code]
        or model["calibration_model_id"] != key
        or model["data_cutoff"] != bundle.research.data_cutoff.isoformat()
        or tuple(model["attribute_order"]) != GAME_ATTRIBUTE_NAMES
        or min(anchors) != 1955 or max(anchors) != 2026
        or any(len(row) != len(GAME_ATTRIBUTE_NAMES) for row in anchors.values())
        or not set(spec["ratings"]).issubset(GAME_ATTRIBUTE_NAMES)
    ):
        raise ValueError(f"{code}: unexpected calibration definition")
    obs = bundle.observations
    prior = obs[spec["prior"]]
    if (
        prior.earth_country_code != code or prior.is_direct_observation
        or prior.measurement_type != "project_authored_assumption"
        or prior.observation_year is not None or prior.period_start_year is not None
        or prior.numeric_value is not None or prior.is_statistically_modelled
    ):
        raise ValueError(f"{code}: invalid project prior")

    expected = {ref for ref, row in EVENTS.items() if row[0] == code}
    actual = []
    for name, rule in spec["ratings"].items():
        through = rule["cited_through"]
        if not set(through).issubset(rule["observation_ids"]):
            raise ValueError(f"{code}: unknown final citation bound")
        for ref in rule["observation_ids"]:
            _validate_event(code, name, obs[ref], through.get(ref))
            actual.append(ref)
    if sorted(actual) != sorted(expected):
        raise ValueError(f"{code}: missing or duplicate context")

    years = {}
    entity = spec["entities"]["1955"]
    for year in range(1955, 2027):
        entity = spec["entities"].get(str(year), entity)
        anchor = max(y for y in anchors if y <= year)
        ratings = {}
        for i, name in enumerate(GAME_ATTRIBUTE_NAMES):
            rule = spec["ratings"].get(name, {})
            ids = [prior.observation_id] + [
                ref for ref in rule.get("observation_ids", [])
                if year <= rule["cited_through"].get(ref, 2026)
                and citation_timing(obs[ref], year) == "report_by_year"
            ]
            ratings[name] = {
                "value": anchors[anchor][i],
                "method": "derived_estimate",
                "confidence": "low",
                "source_ids": list(dict.fromkeys(obs[ref].source_id for ref in ids)),
                "observation_ids": ids,
                "rationale": rule["rationale"] if len(ids) > 1 else PRIOR_NOTE,
                "anchor_years": [anchor],
                "calibration_model_id": key,
            }
        years[year] = {
            "historical_entity": entity,
            "territory_mapping_note": spec["territory_note"],
            "ratings": ratings,
        }
    return CountryRatingHistory(reference_year=2026, data_cutoff=model["data_cutoff"], years=years)


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    return {code: _build(code, bundle) for code in CODES}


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
