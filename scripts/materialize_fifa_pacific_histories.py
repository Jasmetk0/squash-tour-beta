"""Rebuild ten Pacific histories from reviewed evidence and fixed anchors."""
from __future__ import annotations

import argparse
import hashlib
import json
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
from beta_engine.domain.countries.rating_history import CountryRatingHistory
from scripts.audit_fifa_history import RESEARCH
from scripts.build_fifa_observation_identity_resolutions import build_resolution_sets
from scripts.fifa_history_model import model_histories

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
    if code == "ASM" and (
        obs.source_id == "ofc-american-samoa-profile"
        or (obs.source_id.startswith("fifa-audit-") and name != "squash_tradition")
    ):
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
        if model["data_cutoff"] != bundle.research.data_cutoff.isoformat():
            raise ValueError("Unexpected Pacific data cutoff")
        codes = set(model["countries"])
        if codes != set(model["histories"]) or histories.keys() & codes:
            raise ValueError("Inconsistent Pacific model membership")
        histories.update(model_histories(model, observations, direct, _check_input))
    if histories.keys() != TERRITORIES.keys():
        raise ValueError("Incomplete Pacific history coverage")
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
