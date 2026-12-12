"""Rebuild ten Pacific histories from reviewed evidence and fixed anchors."""
from __future__ import annotations

import argparse
import hashlib
import json
from bisect import bisect_left
from decimal import Decimal, ROUND_HALF_UP
from math import floor
from pathlib import Path

from beta_engine.application.earth_package_builder import (
    EarthResearchBundle,
    EarthSource,
    load_earth_research_bundle,
)
from beta_engine.application.earth_research_observations import (
    EarthObservation,
    EarthObservationDataset,
    EarthObservationDatasetManifest,
    observation_dataset_sha256,
)
from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import RESEARCH, citation_timing
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets

SEED = RESEARCH.parent / "observations/fifa_pacific_chronology_v1.json"
MODELS = (
    "fifa_asm_pyf_ncl_model_v1.json",
    "fifa_fji_png_slb_cok_model_v1.json",
    "fifa_wsm_ton_vut_model_v1.json",
)
GENERATOR = "scripts/materialize_fifa_pacific_histories.py"
TERRITORIES = {
    "ASM": "American Samoa",
    "PYF": "Tahiti / French Polynesia",
    "NCL": "New Caledonia",
    "COK": "Cook Islands",
    "FJI": "Fiji",
    "PNG": "Papua New Guinea",
    "SLB": "Solomon Islands",
    "TON": "Kingdom of Tonga",
    "VUT": "Vanuatu",
    "WSM": "Samoa",
}
PROFESSIONAL_FIELDS = {"professional_male_players_reported", "professional_clubs_reported"}
SURVEY_FIELDS = {
    "squash_popularity": {"players_all_registered_and_unregistered"},
    "squash_access": {"players_registered_or_association_reported", "clubs_reported"},
    "development_quality": PROFESSIONAL_FIELDS,
    "competition_quality": PROFESSIONAL_FIELDS,
    "elite_support": PROFESSIONAL_FIELDS,
}


def _record(source_id, dataset_id, source, item):
    code = item["code"]
    prior = source_id == "fifa-pacific-priors"
    if prior != (item["year"] is None):
        raise ValueError(f"{code}: only project priors are undated")
    return EarthObservation(
        observation_id=f"{dataset_id}#{item['key']}",
        source_id=source_id,
        source_entity=item["entity"],
        earth_country_code=code,
        historical_entity=TERRITORIES[code],
        observation_year=item["year"],
        measurement_type="project_authored_assumption" if prior else "structural_event",
        sex_scope="not_applicable",
        text_value=item["text"],
        unit="assumption" if prior else "event",
        collection_method="modelled_source_estimate" if prior else "official_narrative",
        coverage_scope="territory" if prior else "association",
        is_direct_observation=not prior,
        is_statistically_modelled=False,
        source_locator=item["locator"],
        definition_notes=source.limitations,
        quality_flags=(
            ["project_authored_assumption_not_external_observation"] if prior
            else ["context_only", "association_specific_territory"]
        ),
    )


def reviewed_inputs():
    """Bind each normalized dataset to its own canonical section of the seed."""
    for source_id, section in json.loads(SEED.read_text(encoding="utf-8")).items():
        source = EarthSource.model_validate(section["source"])
        dataset_id = f"{source_id}-v1"
        canonical = json.dumps(section, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        dataset = EarthObservationDataset(
            dataset_id=dataset_id,
            source_id=source_id,
            source_url=source.url,
            input_artifact_sha256=hashlib.sha256(canonical.encode()).hexdigest(),
            generated_by=GENERATOR,
            scope=source.scope,
            limitations=source.limitations,
            observations=[
                _record(source_id, dataset_id, source, item) for item in section["records"]
            ],
        )
        manifest = EarthObservationDatasetManifest(
            dataset_id=dataset_id,
            source_id=source_id,
            relative_path=f"observations/normalized/{dataset_id.replace('-', '_')}.json",
            sha256=observation_dataset_sha256(dataset),
            record_count=len(dataset.observations),
            input_artifact_sha256=dataset.input_artifact_sha256,
            generated_by=GENERATOR,
        )
        yield source, dataset, manifest


# These three histories use all three participation measures for both
# popularity and access. Keep the narrower survey mappings of earlier batches.
ISLAND_CODES = {"WSM", "TON", "VUT"}
ISLAND_CONTEXT = {
    "federation_foundation", "federation_foundation_lineage", "association_affiliation",
    "football_popularity_context", "participation_geography_context", "football_facility_use",
    "regional_technical_centre", "national_stadium_upgrade", "governance_discontinuity",
    "governance_recovery", "senior_competition_qualification", "national_academy_active",
    "national_academy_pilot", "talent_pathway_context", "technical_programme_context",
    "first_professional_player_context", "ofc_champions_league_runner_up",
    "ofc_nations_cup_runner_up",
}


def _check_input(code, name, obs, direct):
    if obs.source_id in {"fifa-big-count-2006", "fifa-professional-2023"}:
        professional = name in {"development_quality", "competition_quality", "elite_support"}
        source = "fifa-professional-2023" if professional else "fifa-big-count-2006"
        fields = SURVEY_FIELDS.get(name, ())
        if code in ISLAND_CODES:
            fields = (
                SURVEY_FIELDS["squash_popularity"] | SURVEY_FIELDS["squash_access"]
                if name in {"squash_popularity", "squash_access"} else ()
            )
        if (
            direct.get(obs.observation_id) != code
            or obs.earth_country_code not in (None, code)
            or obs.source_id != source
            or obs.observation_year != (2023 if professional else 2006)
            or obs.measurement_type not in fields
            or obs.numeric_value is None
        ):
            raise ValueError(f"{code}: invalid survey identity or measure for {name}")
        return
    if obs.earth_country_code != code:
        raise ValueError(f"{code}: invalid local context for {name}")
    if obs.measurement_type == "fifa_goal_projects":
        if (
            code != "TON" or name not in {"development_quality", "elite_support"}
            or obs.observation_year is not None
            or (obs.period_start_year, obs.period_end_year) != (2002, 2015)
            or obs.unit != "projects" or obs.numeric_value != 5
        ):
            raise ValueError(f"{code}: invalid project period or count")
        return
    if obs.measurement_type == "national_stadium_forward_investment":
        if (
            code != "VUT" or name not in {"squash_access", "development_quality", "elite_support"}
            or obs.observation_year != 2023 or obs.unit != "million_usd" or obs.numeric_value != 4.15
        ):
            raise ValueError(f"{code}: invalid stadium investment")
        return
    if obs.observation_year is None or obs.numeric_value is not None:
        raise ValueError(f"{code}: invalid local context for {name}")
    if code in ISLAND_CODES and obs.measurement_type in ISLAND_CONTEXT:
        return
    if obs.measurement_type not in {
        "structural_event", "football_structural_event", "football_cultural_context",
        "football_access_development_context", "football_support_context", "football_access_context",
    }:
        raise ValueError(f"{code}: invalid local context for {name}")


def _annual_evidence(policy, candidates, prior, year, conflicts):
    # A disputed event can supply context only once both accounts are eligible.
    snapshot = policy.get("snapshot_only", ())
    eligible = {
        obs.observation_id: obs for obs in candidates
        if (year == 2026 or obs.observation_id not in snapshot)
        and citation_timing(obs, year) in {"dated_context", "report_by_year"}
    }
    for first, second in conflicts:
        if first not in eligible or second not in eligible:
            eligible.pop(first, None)
            eligible.pop(second, None)
    available = list(eligible.values())
    if not available:
        if prior is None:
            raise ValueError(f"Missing evidence and project prior for {year}")
        return [prior], "low", (
            "Low-confidence project backcast. No eligible local observation supports "
            "this dimension for this year."
        )
    start = policy["medium_from"]
    medium = (
        start is not None
        and start <= year <= policy.get("medium_until", 2026)
        and year not in policy["low_years"]
    )
    note_year = max(int(y) for y in policy["notes"] if int(y) <= year)
    return available, "medium" if medium else "low", policy["notes"][str(note_year)]


def _anchor_series(model, spec):
    # Some batches share dates across all six dimensions. The Samoa, Tonga
    # and Vanuatu histories have independent years even within one country.
    series = {}
    for index, name in enumerate(GAME_ATTRIBUTE_NAMES):
        if "anchor_values" in spec:
            raw = {year: row[index] for year, row in spec["anchor_values"].items()}
        else:
            raw = spec["ratings"][name]["anchors"]
        anchors = {int(year): value for year, value in raw.items()}
        knots = sorted(anchors)
        if not knots or (knots[0], knots[-1]) != (1955, 2026):
            raise ValueError(f"{model['model_id']}: incomplete anchors for {name}")
        series[name] = (anchors, knots)
    return series


def _interpolate(series, year, mode):
    anchors, knots = series
    right = bisect_left(knots, year)
    if knots[right] == year:
        return float(anchors[year]), [year]
    lo, hi = knots[right - 1:right + 1]
    if mode == "binary64_linear_nearest_tenth":
        # Preserve the order of operations needed to match the old values.
        # Decimal half-up instead changes VUT 1989 and WSM 2001 by 0.1.
        left = float(anchors[lo])
        value = left + (float(anchors[hi]) - left) * ((year - lo) / (hi - lo))
        return floor(value * 10 + 0.5) / 10, [lo, hi]
    if mode != "decimal_half_up":
        raise ValueError(f"Unknown interpolation mode: {mode}")
    left, right = Decimal(str(anchors[lo])), Decimal(str(anchors[hi]))
    value = (left * (hi - year) + right * (year - lo)) / (hi - lo)
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)), [lo, hi]


def build_histories(bundle: EarthResearchBundle) -> dict[str, CountryRatingHistory]:
    direct = {
        row.observation_id: row.earth_country_code
        for group in build_resolution_sets().values()
        for row in group.resolutions if row.status == "direct"
    }
    # Recreate the local context from its reviewed inputs, independently of
    # the installed annual histories and copies of these normalized records.
    observations = dict(bundle.observations)
    for _, dataset, _ in reviewed_inputs():
        observations.update({o.observation_id: o for o in dataset.observations})
    histories = {}
    for filename in MODELS:
        path = RESEARCH.parent / "calibration" / filename
        model = json.loads(path.read_text(encoding="utf-8"))
        if tuple(model["dimensions"]) != GAME_ATTRIBUTE_NAMES:
            raise ValueError("Unexpected Pacific anchor vector order")
        if model["data_cutoff"] != bundle.research.data_cutoff.isoformat():
            raise ValueError("Unexpected Pacific data cutoff")
        codes = set(model["countries"])
        if codes != set(model["histories"]) or histories.keys() & codes:
            raise ValueError("Inconsistent Pacific model membership")
        histories.update(_model_histories(model, observations, direct))
    if histories.keys() != TERRITORIES.keys():
        raise ValueError("Incomplete Pacific history coverage")
    return histories


def _model_histories(model, observations, direct):
    histories = {}
    for code, spec in model["histories"].items():
        conflicts = spec.get("conflicting_dates", [])
        prior = observations[spec["prior"]] if spec["prior"] else None
        if prior is not None and (
            prior.earth_country_code != code
            or prior.measurement_type != "project_authored_assumption"
            or prior.numeric_value is not None
            or prior.observation_year is not None
        ):
            raise ValueError(f"{code}: invalid project prior")
        candidates = {}
        for name, policy in spec["ratings"].items():
            ids = policy["observation_ids"]
            if any((first in ids) != (second in ids) for first, second in conflicts):
                raise ValueError(f"{code}: incomplete pair of disputed dates")
            if not set(policy.get("snapshot_only", ())).issubset(ids):
                raise ValueError(f"{code}: unknown snapshot observation")
            candidates[name] = [observations[key] for key in ids]
            for obs in candidates[name]:
                _check_input(code, name, obs, direct)

        series = _anchor_series(model, spec)
        mode = model.get("interpolation", "decimal_half_up")
        changes = spec.get("entity_changes", {})
        frame = spec
        years = {}
        for year in range(1955, 2027):
            frame = changes.get(str(year), frame)
            ratings = {}
            for name in GAME_ATTRIBUTE_NAMES:
                value, endpoints = _interpolate(series[name], year, mode)
                evidence, confidence, rationale = _annual_evidence(
                    spec["ratings"][name], candidates[name], prior, year, conflicts
                )
                ratings[name] = {
                    "value": value,
                    "method": "derived_estimate",
                    "confidence": confidence,
                    "source_ids": list(dict.fromkeys(obs.source_id for obs in evidence)),
                    "observation_ids": [obs.observation_id for obs in evidence],
                    "rationale": rationale,
                    "anchor_years": endpoints,
                    "calibration_model_id": model["model_id"],
                }
            years[year] = {
                "historical_entity": frame["entity"],
                "territory_mapping_note": frame["territory_note"],
                "ratings": ratings,
            }
        histories[code] = CountryRatingHistory(
            reference_year=2026, data_cutoff=model["data_cutoff"], years=years
        )
    return histories


def research_files(bundle):
    for source, dataset, manifest in reviewed_inputs():
        yield f"sources/fifa_earth/{dataset.source_id}.json", source
        yield f"observation_manifests/fifa_earth/{dataset.dataset_id}.json", manifest
        yield manifest.relative_path, dataset
    for code, history in build_histories(bundle).items():
        yield f"countries/fifa_earth/{code}.json", history


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    files = list(research_files(load_earth_research_bundle(RESEARCH)))
    output.mkdir(parents=True, exist_ok=False)
    for relative, item in files:
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(item.model_dump(mode="json"), ensure_ascii=False, indent=2)
        path.write_bytes((payload + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
