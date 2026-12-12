"""Rebuild the four-association FIFA model from reviewed anchors and sources."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory
from scripts.audit_fifa_history import RESEARCH
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories

MODEL = RESEARCH.parent / "calibration/fifa_arg_mex_aus_nzl_model_v1.json"
PAGES = {"ARG": 171, "AUS": 19, "MEX": 152, "NZL": 191}
HISTORIES = {
    "ARG": "afa-history", "AUS": "football-australia-history",
    "MEX": "fmf-history", "NZL": "ofc-new-zealand-history",
}
ASFA = "fifa-australia-asfa-1956-v1#aus-asfa-1956"
YOUTH = "fifa-structural-ofc-new-zealand-grassroots-2011-v1#nzl-u19-organised-players-2011"
GRANTS = "fifa-structural-ofc-new-zealand-grassroots-2011-v1#nzl-foundation-development-grants-2011"
PRO = {"professional_male_players_reported", "professional_clubs_reported"}
MEASURES = {
    "squash_popularity": {"players_all_registered_and_unregistered"},
    "squash_access": {"players_registered_or_association_reported", "clubs_reported"},
    "development_quality": PRO,
    "competition_quality": PRO,
    "elite_support": PRO,
}
LAUNCHES = {
    "fifa-structural-football-australia-history-v1#aus-a-league-launch-2005": "inaugural_teams",
    "fifa-structural-fmf-history-v1#mex-first-fmf-championship-1927": "teams_in_first_fmf_championship",
}


def _check_input(code, name, obs, direct):
    key = obs.observation_id
    if obs.source_id in {"fifa-big-count-2006", "fifa-professional-2023"}:
        pro = obs.source_id == "fifa-professional-2023"
        if (
            direct.get(key) != code or obs.earth_country_code not in (None, code)
            or obs.measurement_type not in MEASURES.get(name, ())
            or (obs.measurement_type in PRO) != pro
            or obs.observation_year != (2023 if pro else 2006)
            or obs.numeric_value is None or (pro and obs.source_page != PAGES[code])
        ):
            raise ValueError(f"{code}: invalid survey identity or measure for {name}")
        return
    if obs.earth_country_code != code or obs.observation_year is None:
        raise ValueError(f"{code}: invalid local observation")
    if key in {YOUTH, GRANTS}:
        if code != "NZL" or obs.source_id != "ofc-new-zealand-grassroots-2011" or obs.observation_year != 2011:
            raise ValueError("Invalid New Zealand report")
        if key == YOUTH:
            if (
                name not in {"squash_popularity", "squash_access"}
                or obs.measurement_type != "organised_youth_participants_reported"
                or obs.age_scope != "under_19" or obs.unit != "players_approximate"
                or obs.numeric_value != 85_000 or "approximate_value" not in obs.quality_flags
            ):
                raise ValueError("Invalid youth scope or measure")
        elif (
            name not in {"squash_access", "development_quality", "elite_support"}
            or obs.measurement_type != "football_structural_event" or obs.numeric_value is not None
        ):
            raise ValueError("Invalid grant context")
        return
    if obs.source_id != HISTORIES[code] or not key.endswith(f"-{obs.observation_year}"):
        raise ValueError(f"{code}: unexpected association or event year")
    if key == ASFA:
        if (
            code != "AUS" or name not in {"elite_support", "squash_tradition"}
            or obs.measurement_type != "structural_event" or obs.numeric_value is not None
            or "context_only" not in obs.quality_flags
        ):
            raise ValueError("Invalid ASFA context")
        return
    if obs.measurement_type != "football_structural_event":
        raise ValueError(f"{code}: unreviewed structural measure")
    if key in LAUNCHES:
        if obs.unit != LAUNCHES[key] or obs.numeric_value != 8:
            raise ValueError(f"{code}: unexpected inaugural field")
    elif obs.numeric_value is not None:
        raise ValueError(f"{code}: unexpected numeric context")


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    if set(model["countries"]) != PAGES.keys() or model["histories"].keys() != PAGES.keys():
        raise ValueError("Inconsistent association membership")
    if model["data_cutoff"] != bundle.research.data_cutoff.isoformat():
        raise ValueError("Unexpected FIFA data cutoff")
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    return model_histories(model, bundle.observations, direct, _check_input)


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
