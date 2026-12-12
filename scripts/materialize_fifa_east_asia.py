"""Rebuild three low-confidence histories without changing their numeric periods."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import REPORT_YEARS, RESEARCH
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories

CODES = ("HKG", "MAC", "TWN")
# FIFA uses TPE for the Chinese Taipei association. No China PR series is used.
ASSOCIATIONS = {
    "HKG": ("hong-kong", 1914, 1954, 193),
    "MAC": ("macau", 1939, 1978, 195),
    "TWN": ("chinese-taipei", 1924, 1954, 193),
}
BIG = "fifa-big-count-2006"
PRO = "fifa-professional-2023"
# (source, event year, publication bound, page, measure). A report can
# describe a much earlier event. Only the report can date our citation.
EVENT = "structural_event"


def _inputs(code: str, name: str):
    slug, founding, membership, page = ASSOCIATIONS[code]
    tag = code.lower()
    rows = {}
    through = {}

    def add(key, source, year, report, *, field=EVENT, at=None, once=False):
        rows[key] = (source, year, report, at, field)
        if once:
            through[key] = report

    def event(label, suffix, year, report, *, once=False, at=None):
        add(f"fifa-review-bounds-{label}-v1#{tag}-{suffix}",
            f"fifa-audit-{label}", year, report, once=once, at=at)

    if name == "squash_popularity":
        add(f"{BIG}-all-players-v2#{slug}", BIG, 2006, 2007,
            field="players_all_registered_and_unregistered")
    elif name in {"squash_access", "development_quality"}:
        add(f"{BIG}-registered-v2#{slug}", BIG, 2006, 2007,
            field="players_registered_or_association_reported")
        add(f"{BIG}-clubs-v2#{slug}", BIG, 2006, 2007, field="clubs_reported")
        if name == "development_quality":
            if code == "HKG":
                event("hkg-review-2010", "review", 2010, 2010, once=True)
                event("hkg-reform-2011", "district", 2011, 2011, once=True)
            event("afc-grassroots-2024", "youth", 2024, 2025, once=True)
    elif name in {"competition_quality", "elite_support"} and code == "HKG":
        if name == "competition_quality":
            event("hkg-league-2021", "league", 2014, 2021, once=True)
        add(f"{PRO}-players-v2#hong-kong-p28", PRO, 2023, 2024,
            at=28, field="professional_male_players_reported")
        add(f"{PRO}-clubs-v2#hong-kong-p28", PRO, 2023, 2024,
            at=28, field="professional_clubs_reported")
    elif name == "squash_tradition":
        event("fifa-affiliations-2018", "fifa-list", membership, 2019)
        if code == "MAC":
            for suffix, year in (("founded-1939", 1939), ("fifa-afc-1978", 1978)):
                add(f"fifa-macau-history-v1#mac-{suffix}", "hkg-mac-fifa-macau-history", year, 2020)
        event("fifa-foundations-2021", "founded", founding, 2021, at=page)
    return rows, through


def _check_input(code, name, obs, direct):
    rows, _ = _inputs(code, name)
    expected = rows.get(obs.observation_id)
    if expected is None or expected != (
        obs.source_id, obs.observation_year, REPORT_YEARS.get(obs.source_id),
        obs.source_page, obs.measurement_type,
    ):
        raise ValueError(f"{code}: incorrect source, date, page or field for {name}")
    if obs.measurement_type == EVENT:
        if (
            obs.earth_country_code != code or obs.numeric_value is not None
            or obs.is_direct_observation is not True or obs.is_statistically_modelled is not False
        ):
            raise ValueError(f"{code}: invalid structural event for {name}")
    elif (
        direct.get(obs.observation_id) != code or obs.earth_country_code not in (None, code)
        or obs.numeric_value is None
    ):
        raise ValueError(f"{code}: unresolved survey or missing count for {name}")


def _definition(code, model, cutoff):
    expected = f"fifa-earth-{code.lower()}-reviewed-structure.v1"
    spec = model["annual_evidence"]
    anchors = model["anchor_values"][code]
    if (
        model["world_id"] != "fifa_earth" or model["countries"] != [code]
        or model["calibration_model_id"] != expected or model["data_cutoff"] != cutoff
        or model["interpolation"] != "carry_forward"
        or any(len(row) != len(GAME_ATTRIBUTE_NAMES) for row in anchors.values())
        or set(spec["ratings"]) != set(GAME_ATTRIBUTE_NAMES) or not spec["prior"]
        or spec.get("conflicting_dates")
    ):
        raise ValueError(f"{code}: unexpected calibration definition")
    for name, rule in spec["ratings"].items():
        rows, through = _inputs(code, name)
        if (
            rule["observation_ids"] != list(rows) or rule["cited_through"] != through
            or rule.get("snapshot_only") or rule["medium_from"] is not None
        ):
            raise ValueError(f"{code}: invalid context, duration or confidence for {name}")
    return {
        "model_id": expected, "dimensions": model["attribute_order"], "data_cutoff": cutoff,
        "interpolation": model["interpolation"],
        "histories": {code: {**spec, "anchor_values": anchors}},
    }


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    result = {}
    for code in CODES:
        key = f"fifa-earth-{code.lower()}-reviewed-structure.v1"
        model = _definition(code, bundle.calibration_models[key], bundle.research.data_cutoff.isoformat())
        result.update(model_histories(model, bundle.observations, direct, _check_input))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    histories = build_histories(load_earth_research_bundle(RESEARCH))
    output.mkdir(parents=True, exist_ok=False)
    for code, history in histories.items():
        data = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        (output / f"{code}.json").write_bytes((data + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
