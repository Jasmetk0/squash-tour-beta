"""Rebuild European FIFA Earth histories from reviewed anchors and dated sources."""
from __future__ import annotations

import argparse
import json
from bisect import bisect_right
from pathlib import Path

from beta_engine.application.earth_package_builder import (
    EarthResearchBundle,
    load_earth_research_bundle,
)
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import RESEARCH, citation_timing
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories

MODELS = ("fifa_ita_nld_bel_prt_model_v1.json", "fifa_aut_dnk_swe_che_model_v1.json")
BIG_COUNT = "fifa-big-count-2006"
PROFESSIONAL = "fifa-professional-2023"
# A resolved association establishes geography. Individual survey cells can
# still be estimates and never measure a game rating directly.
SURVEYS = {
    "all_players": (BIG_COUNT, 2006, "players_all_registered_and_unregistered"),
    "registered": (BIG_COUNT, 2006, "players_registered_or_association_reported"),
    "clubs": (BIG_COUNT, 2006, "clubs_reported"),
    "pro_players": (PROFESSIONAL, 2023, "professional_male_players_reported"),
    "pro_clubs": (PROFESSIONAL, 2023, "professional_clubs_reported"),
}
PRO_CONTEXT = ("registered", "clubs", "pro_players", "pro_clubs")
INPUTS = {
    "squash_popularity": ("all_players",),
    "squash_access": ("registered", "clubs"),
    "development_quality": PRO_CONTEXT,
    "competition_quality": PRO_CONTEXT,
    "elite_support": PRO_CONTEXT,
    "squash_tradition": ("all_players", "clubs"),
}
CONTEXT = {
    "squash_popularity": "Mixed-sex participation includes casual play and only approximates popularity.",
    "squash_access": "Registered players and clubs indicate organised access. Definitions vary.",
    "development_quality": "Organised participation gives indirect context for development. Academy quality is unknown.",
    "competition_quality": "Organised participation gives indirect context for competition depth. No match outcomes enter the estimate.",
    "elite_support": "The organised game gives indirect context for elite support. Budgets remain unknown.",
    "squash_tradition": "Participation and clubs provide limited context for continuity. They cannot date its origins.",
}


ASSOCIATION_MODELS = (
    "fifa-earth-country-history-nor-fin-hrv-svn.v1",
    "fifa-earth-country-history-pol-rou-ukr-ltu.v1",
    "fifa-earth-lva-est-model.v1",
)
PRO_PAGES = {
    "EST": 218, "FIN": 220, "HRV": 213, "LTU": 234, "LVA": 232,
    "NOR": 242, "POL": 243, "ROU": 246, "SVN": 252, "UKR": 257,
}
TRANSITION = "fifa-structural-uefa-ukraine-profile-v1#ukr-soviet-governance-pre1991"
UPL_EVENTS = {
    "fifa-uaf-upl-end-2022-v1#ukr-upl-end-2022": "fifa-uaf-upl-end-2022",
    "fifa-uaf-upl-restart-2022-v1#ukr-upl-restart-2022": "fifa-uaf-upl-restart-2022",
}


def _check_association_input(code, name, obs, direct):
    key = obs.observation_id
    if obs.source_id in {BIG_COUNT, PROFESSIONAL}:
        measure = (obs.source_id, obs.observation_year, obs.measurement_type)
        if (
            direct.get(key) != code or obs.earth_country_code not in (None, code)
            or measure not in {SURVEYS[field] for field in INPUTS[name]}
            or obs.numeric_value is None
            or (obs.source_id == PROFESSIONAL and obs.source_page != PRO_PAGES[code])
        ):
            raise ValueError(f"{code}: invalid survey identity or measure for {name}")
        return
    if (
        obs.earth_country_code != code or obs.numeric_value is not None
        or obs.observation_year is None or obs.is_direct_observation is not True
    ):
        raise ValueError(f"{code}: invalid association context")
    if key in UPL_EVENTS or key == TRANSITION:
        if (
            code != "UKR" or obs.measurement_type != "structural_event"
            or obs.source_id != UPL_EVENTS.get(key, "uefa-ukraine-profile")
            or obs.observation_year != (1991 if key == TRANSITION else 2022)
            or "context_only" not in obs.quality_flags
            or (key in UPL_EVENTS and name != "competition_quality")
        ):
            raise ValueError("Invalid Ukrainian chronology")
    elif (
        obs.measurement_type != "football_structural_event"
        or not obs.source_id.startswith("uefa-")
    ):
        raise ValueError(f"{code}: unreviewed structural measure")


def _association_histories(bundle, direct):
    # These three models have independent structural dates and single-year
    # endpoints at knots. The original survey-only models use adjacent pairs.
    result = {}
    for model_id in ASSOCIATION_MODELS:
        model = bundle.calibration_models[model_id]
        if (
            model["data_cutoff"] != bundle.research.data_cutoff.isoformat()
            or set(model["countries"]) != model["annual_evidence"].keys()
            or set(model["countries"]).intersection(result)
        ):
            raise ValueError(f"{model_id}: inconsistent survey coverage")
        specs = {
            code: {**policy, "anchor_values": model["anchor_values"][code]}
            for code, policy in model["annual_evidence"].items()
        }
        definition = {**model, "model_id": model_id, "histories": specs}
        result.update(model_histories(definition, bundle.observations, direct, _check_association_input))
    if result.keys() != PRO_PAGES.keys():
        raise ValueError("Incomplete association coverage")
    return result


def _inputs(code, spec, observations, direct):
    prior = observations[spec["prior"]]
    if (
        prior.earth_country_code != code
        or prior.measurement_type != "project_authored_assumption"
        or prior.numeric_value is not None
        or prior.observation_year is not None
        or prior.period_start_year is not None
        or prior.period_end_year is not None
        or prior.is_direct_observation is not False
    ):
        raise ValueError(f"{code}: expected an undated local project assumption")
    inputs = {}
    for key, expected in SURVEYS.items():
        obs = observations[spec[key]]
        if (
            direct.get(obs.observation_id) != code
            or obs.earth_country_code not in (None, code)
            or (obs.source_id, obs.observation_year, obs.measurement_type) != expected
            or obs.numeric_value is None
        ):
            raise ValueError(f"{code}: invalid survey input for {key}")
        inputs[key] = obs
    return prior, inputs


def _evidence(name, year, prior, inputs):
    available = [
        inputs[key] for key in INPUTS[name]
        if citation_timing(inputs[key], year) == "report_by_year"
    ]
    if not available:
        reason = (
            "Low-confidence project backcast toward the 2006 Big Count checkpoint. "
            "The model records the later survey inputs. No contemporary measurement is claimed."
            if year < 2006 else
            "Low-confidence retrospective estimate for the 2006 survey year. "
            "Big Count enters annual evidence from its 2007 report year."
        )
        return [prior], "low", reason
    reason = "Project estimate using Big Count 2006 as historical context. " + CONTEXT[name]
    professional = any(obs.source_id == PROFESSIONAL for obs in available)
    if professional:
        reason += " The 2023 professional counts reported in 2024 describe scale only."
    # Preserve the reviewed confidence schedule, subject to report availability.
    weak = name in {"competition_quality", "elite_support"} and not professional
    return available, "low" if weak else "medium", reason


def _history(code, model, observations, direct):
    spec = model["survey_inputs"][code]
    prior, inputs = _inputs(code, spec, observations, direct)
    endpoints = model["anchor_years"]
    anchors = model["anchor_values"][code]
    years = {}
    for year in range(1955, 2027):
        # The original models use the right interval at an interior knot.
        right = min(bisect_right(endpoints, year), len(endpoints) - 1)
        lo, hi = endpoints[right - 1], endpoints[right]
        ratings = {}
        for index, name in enumerate(GAME_ATTRIBUTE_NAMES):
            start, end = anchors[str(lo)][index], anchors[str(hi)][index]
            evidence, confidence, rationale = _evidence(name, year, prior, inputs)
            ratings[name] = {
                "value": round(start + (end - start) * (year - lo) / (hi - lo), 1),
                "method": "derived_estimate",
                "confidence": confidence,
                "source_ids": list(dict.fromkeys(obs.source_id for obs in evidence)),
                "observation_ids": [obs.observation_id for obs in evidence],
                "rationale": rationale,
                "anchor_years": [lo, hi],
                "calibration_model_id": model["calibration_model_id"],
            }
        years[year] = {
            "historical_entity": spec["entity"],
            "territory_mapping_note": (
                spec["entity"] + " uses the current football association territory. "
                "No allocation to predecessor territories is inferred."
            ),
            "ratings": ratings,
        }
    return CountryRatingHistory(reference_year=2026, data_cutoff=model["data_cutoff"], years=years)


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    histories = _association_histories(bundle, direct)
    for filename in MODELS:
        path = RESEARCH.parent / "calibration" / filename
        model = json.loads(path.read_text(encoding="utf-8"))
        if model["data_cutoff"] != bundle.research.data_cutoff.isoformat():
            raise ValueError(f"{filename}: unexpected data cutoff")
        for code in model["countries"]:
            if code in histories:
                raise ValueError(f"{code}: duplicate survey model")
            histories[code] = _history(code, model, bundle.observations, direct)
    return histories


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    histories = build_histories(load_earth_research_bundle(RESEARCH))
    args.output.mkdir(parents=True, exist_ok=False)
    for code, history in histories.items():
        payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        (args.output / f"{code}.json").write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
