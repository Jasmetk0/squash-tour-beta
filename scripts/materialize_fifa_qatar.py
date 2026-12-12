"""Rebuild Qatar from retained anchors and publication-dated evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import EarthResearchBundle, load_earth_research_bundle
from beta_engine.domain.countries.rating_history import CountryRatingHistory
from scripts.audit_fifa_history import RESEARCH
from scripts.fifa_gulf_surveys import build_survey_history, check_survey

# Each non-survey record has a narrow use. The calendar and cooperation
# reports cover one season, even though the 2024 anchors persist.
EVENTS = {
    "fifa-review-bounds-qat-rolim-2019-v1#qat-provisional": (
        "fifa-audit-qat-rolim-2019", 1970,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-qat-rolim-2019-v1#qat-full": (
        "fifa-audit-qat-rolim-2019", 1972,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-qat-development-2024-v1#qat-programmes": (
        "fifa-audit-qat-development-2024", 2024,
        {"development_quality", "elite_support"},
    ),
    "fifa-review-bounds-qat-development-2024-v1#qat-calendar": (
        "fifa-audit-qat-development-2024", 2024,
        {"competition_quality"},
    ),
    "fifa-review-bounds-fifa-affiliations-2018-v1#qat-fifa-list": (
        "fifa-audit-fifa-affiliations-2018", 1972,
        {"squash_tradition"},
    ),
    "fifa-review-bounds-fifa-foundations-2021-v1#qat-founded": (
        "fifa-audit-fifa-foundations-2021", 1960,
        {"squash_tradition"},
    ),
}


def _check_input(code, name, obs, direct):
    if obs.source_id in {"fifa-big-count-2006", "fifa-professional-2023"}:
        check_survey(code, name, obs, direct)
        return
    scope = EVENTS.get(obs.observation_id)
    if (
        scope is None or obs.earth_country_code != code or name not in scope[2]
        or (obs.source_id, obs.observation_year) != scope[:2]
        or obs.measurement_type != "structural_event" or obs.numeric_value is not None
    ):
        raise ValueError(f"{code}: invalid Qatar context for {name}")


def build_history(bundle: EarthResearchBundle) -> CountryRatingHistory:
    return build_survey_history(bundle, "QAT", _check_input)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    history = build_history(load_earth_research_bundle(RESEARCH))
    output.mkdir(parents=True, exist_ok=False)
    payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
    (output / "QAT.json").write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
