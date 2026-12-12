from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

pytestmark = pytest.mark.pr_critical

from beta_engine.application.earth_package_builder import (
    build_earth_package,
    load_earth_research_bundle,
)
from beta_engine.application.countries_service import CountriesConfigService
from beta_engine.application.world_package_registry_service import WorldPackageRegistryService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.application.world_package_clone_service import WorldPackageCloneService
from beta_engine.application.world_package_countries_service import WorldPackageCountriesService
from beta_engine.application.world_package_validation_service import WorldPackageValidationService
from beta_engine.domain.countries import Country, CountriesConfig
from beta_engine.domain.players.weekly_intake import WeeklyIntakePlanner
from beta_engine.domain.players.talent_planner import AnnualTalentClassPlanner
from beta_engine.infrastructure.world_package_storage import WorldPackageCountryStore
from tests.domain.test_country_rating_history import (
    DATASET_ID,
    OBSERVATION_ID,
    country,
    history,
    research_bundle,
)


def _stored_history_path(root: Path, world_id: str, code: str) -> Path:
    context_path = root / world_id / f"countries/{code}/attributes/rating_context.json"
    context = json.loads(context_path.read_text())
    assert context["schema_version"] == "country_rating_context.v2"
    return root / world_id / context["rating_history_file"]


@pytest.mark.parametrize("world_id", ["fifa_earth", "atp_earth"])
def test_real_registry_and_year_detail_preserve_history_and_fingerprint(tmp_path, world_id):
    base = tmp_path / "base"
    base.mkdir()
    real = Path("config/world_packages/real_world")
    shutil.copy(real / "world.json", base / "world.json")
    shutil.copytree(real / "geography", base / "geography")
    template = WorldPackageCountryStore(real).load_country("CZE")
    template = template.model_copy(update={"code": "AAA"})
    WorldPackageCountryStore(base).replace_dataset(CountriesConfig(countries=[template]))
    profile = research_bundle(
        history({year: (2.0 if year < 2000 else 8.0) for year in range(1955, 2027)}),
        world_id,
    )
    root = tmp_path / "packages"
    build_earth_package(base_package=base, bundle=profile, output=root / world_id)
    registry = WorldPackageRegistryService(world_packages_root=root)
    service = WorldPackageCountriesService(registry)
    original = registry.get_package(world_id)
    assert original and not original.editable
    assert WorldPackageValidationService(registry).validate_package(world_id).status == "valid"
    assert service.get_country(world_id, "AAA", rating_year=1955).country.elite_support == 2
    assert service.get_country(world_id, "AAA", rating_year=2026).country.elite_support == 8
    assert registry.get_package(world_id).fingerprint == original.fingerprint

    # Observation dataset content identity participates in package identity even
    # when the already-authored numerical country ratings do not change.
    manifests = root / world_id / "generation/observation_manifests/synthetic-observations.json"
    manifest_payload = json.loads(manifests.read_text())
    original_manifest_payload = json.loads(manifests.read_text())
    manifest_payload["sha256"] = "1" * 64
    manifests.write_text(json.dumps(manifest_payload))
    assert registry.get_package(world_id).fingerprint != original.fingerprint
    manifests.write_text(json.dumps(original_manifest_payload))
    assert registry.get_package(world_id).fingerprint == original.fingerprint

    # Source catalogue evidence also remains semantic package identity.
    sources = root / world_id / "generation/sources/test.json"
    payload = json.loads(sources.read_text())
    original_sources = json.loads(sources.read_text())
    payload["limitations"] += " Reviewed again."
    sources.write_text(json.dumps(payload))
    assert registry.get_package(world_id).fingerprint != original.fingerprint
    sources.write_text(json.dumps(original_sources))

    history_path = _stored_history_path(root, world_id, "AAA")
    stored_history = json.loads(history_path.read_text())
    del stored_history["years"]["1960"]
    history_path.write_text(json.dumps(stored_history))
    invalid = WorldPackageValidationService(registry).validate_package(world_id)
    assert invalid.status == "errors"
    assert any("1960" in check.message for check in invalid.checks if check.status == "failed")

    # Observation evidence is checked from persisted content, not a stale
    # coverage report.
    manifest_payload = json.loads(manifests.read_text())
    manifest_payload.clear()
    manifests.write_text(json.dumps(manifest_payload))
    invalid = WorldPackageValidationService(registry).validate_package(world_id)
    assert any(
        "observation dataset catalogue" in check.message
        for check in invalid.checks
        if check.status == "failed"
    )

    # Source references are likewise validated from persisted content.
    payload = json.loads(sources.read_text())
    sources.unlink()
    invalid = WorldPackageValidationService(registry).validate_package(world_id)
    assert any(
        "unknown source" in check.message or "source catalogue" in check.message
        for check in invalid.checks
        if check.status == "failed"
    )


def test_weekly_intake_selects_birth_year_without_future_rating_leak():
    changing = country(history({1955: 1, 1985: 1, 1986: 10, 2026: 10}))
    fixed = country(history({1955: 5, 2026: 5}), code="BBB")
    planner = WeeklyIntakePlanner()
    old = planner.plan_weekly_intake(countries=[changing, fixed], season="2000/01", season_week=1, target_intake_count=100)
    later = planner.plan_weekly_intake(countries=[changing, fixed], season="2001/02", season_week=1, target_intake_count=100)
    assert old.birth_year == 1985 and later.birth_year == 1986
    assert old.allocations[0].allocated_count < later.allocations[0].allocated_count
    assert changing.rating_effective_year is None
    assert planner.plan_weekly_intake(countries=[fixed, changing], season="2000/01", season_week=1, target_intake_count=100) == old


def test_annual_intake_reads_requested_year():
    changing = country(history({1955: 1, 2026: 10}))
    fixed = country(history({1955: 5, 2026: 5}), code="BBB")
    planner = AnnualTalentClassPlanner()
    old = planner.plan(year=1955, seed=42, countries=[changing, fixed])
    new = planner.plan(year=2026, seed=42, countries=[changing, fixed])
    assert old.allocations[0].planned_count / old.total_talents < new.allocations[0].planned_count / new.total_talents



def _build_portable_test_package(tmp_path: Path, *, derived: bool = False) -> tuple[Path, str]:
    world_id = "fifa_earth"
    real = Path("config/world_packages/real_world")
    base = tmp_path / "base"
    base.mkdir()
    shutil.copy(real / "world.json", base / "world.json")
    shutil.copytree(real / "geography", base / "geography")
    template = WorldPackageCountryStore(real).load_country("CZE").model_copy(update={"code": "AAA"})
    WorldPackageCountryStore(base).replace_dataset(CountriesConfig(countries=[template]))

    authored = history({year: 4.0 for year in range(1955, 2027)})
    calibration_models = {}
    if derived:
        raw = authored.model_dump()
        for entry in raw["years"].values():
            for rating in entry["ratings"].values():
                rating["method"] = "derived_estimate"
                rating["calibration_model_id"] = "synthetic-calibration.v1"
        authored = type(authored).model_validate(raw)
        calibration_models = {
            "synthetic-calibration.v1": {
                "schema_version": "earth_country_calibration_model.v1",
                "calibration_model_id": "synthetic-calibration.v1",
                "world_id": world_id,
                "countries": ["AAA"],
                "description": "Synthetic calibration definition for provenance tests.",
            }
        }

    root = tmp_path / "packages"
    build_earth_package(
        base_package=base,
        bundle=research_bundle(authored, world_id, calibration_models),
        output=root / world_id,
    )
    return root, world_id


def _failed_messages(result) -> list[str]:
    return [check.message for check in result.checks if check.status == "failed"]


def test_missing_observation_file_fails_closed(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path)
    observation = root / world_id / "observations/synthetic.json"
    observation.unlink()

    result = WorldPackageValidationService(
        WorldPackageRegistryService(world_packages_root=root)
    ).validate_package(world_id)
    assert result.status == "errors"
    assert any("unavailable" in message for message in _failed_messages(result))


def test_changed_observation_content_and_hash_fail_closed(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path)
    observation = root / world_id / "observations/synthetic.json"
    payload = json.loads(observation.read_text())
    payload["observations"][0]["text_value"] = "Tampered evidence"
    observation.write_text(json.dumps(payload))

    registry = WorldPackageRegistryService(world_packages_root=root)
    result = WorldPackageValidationService(registry).validate_package(world_id)
    assert result.status == "errors"
    assert any("SHA-256 mismatch" in message for message in _failed_messages(result))


def test_changed_manifest_sha_fails_closed(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path)
    manifest_path = (
        root
        / world_id
        / "generation/observation_manifests/synthetic-observations.json"
    )
    manifest = json.loads(manifest_path.read_text())
    manifest["sha256"] = "1" * 64
    manifest_path.write_text(json.dumps(manifest))

    registry = WorldPackageRegistryService(world_packages_root=root)
    result = WorldPackageValidationService(registry).validate_package(world_id)
    assert result.status == "errors"
    assert any("SHA-256 mismatch" in message for message in _failed_messages(result))


def test_known_dataset_with_missing_local_observation_id_fails_closed(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path)
    history_path = _stored_history_path(root, world_id, "AAA")
    stored_history = json.loads(history_path.read_text())
    rating = stored_history["years"]["1955"]["ratings"]["elite_support"]
    rating["observation_ids"] = [f"{DATASET_ID}#missing"]
    history_path.write_text(json.dumps(stored_history))

    result = WorldPackageValidationService(
        WorldPackageRegistryService(world_packages_root=root)
    ).validate_package(world_id)
    assert result.status == "errors"
    assert any("missing normalized observation" in message for message in _failed_messages(result))


def test_missing_calibration_definition_fails_closed(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path, derived=True)
    model = root / world_id / "generation/calibration/synthetic-calibration.v1.json"
    model.unlink()

    result = WorldPackageValidationService(
        WorldPackageRegistryService(world_packages_root=root)
    ).validate_package(world_id)
    assert result.status == "errors"
    messages = _failed_messages(result)
    assert any("calibration" in message for message in messages)
    assert any("missing calibration model" in message for message in messages)


def test_unsafe_observation_path_and_symlink_are_rejected(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path)
    manifests_path = root / world_id / "generation/observation_manifests/synthetic-observations.json"
    original = json.loads(manifests_path.read_text())

    unsafe = json.loads(manifests_path.read_text())
    unsafe["relative_path"] = "../outside.json"
    manifests_path.write_text(json.dumps(unsafe))
    registry = WorldPackageRegistryService(world_packages_root=root)
    result = WorldPackageValidationService(registry).validate_package(world_id)
    assert result.status == "errors"
    assert any(
        "unsafe package evidence path" in message
        or "escapes package root" in message
        or "observation dataset" in message
        for message in _failed_messages(result)
    )

    manifests_path.write_text(json.dumps(original))
    observation = root / world_id / "observations/synthetic.json"
    outside = tmp_path / "outside.json"
    outside.write_bytes(observation.read_bytes())
    observation.unlink()
    observation.symlink_to(outside)
    result = WorldPackageValidationService(registry).validate_package(world_id)
    assert result.status == "errors"
    assert any("symlink" in message for message in _failed_messages(result))


def test_relocated_package_remains_self_contained(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path, derived=True)
    moved_root = tmp_path / "relocated"
    shutil.copytree(root / world_id, moved_root / world_id)
    shutil.rmtree(root)

    registry = WorldPackageRegistryService(world_packages_root=moved_root)
    package = registry.get_package(world_id)
    assert package is not None
    assert package.type == "official"
    assert package.editable is False
    assert WorldPackageValidationService(registry).validate_package(world_id).status == "valid"
    assert (moved_root / world_id / "observations/synthetic.json").is_file()
    assert (
        moved_root
        / world_id
        / "generation/calibration/synthetic-calibration.v1.json"
    ).is_file()



@pytest.mark.parametrize(
    ("world_id", "expected_name"),
    [
        ("fifa_earth", "FIFA Earth Package"),
        ("atp_earth", "ATP Earth Package"),
    ],
)
def test_distributed_earth_packages_are_registered_and_valid(world_id, expected_name):
    registry = WorldPackageRegistryService()
    package = registry.get_package(world_id)
    assert package is not None
    assert package.name == expected_name
    assert package.type == "official"
    assert package.source == "built_in"
    assert package.editable is False
    assert package.deletable is False
    assert package.archivable is False
    assert package.country_count == 250

    validation = WorldPackageValidationService(registry).validate_package(world_id)
    assert validation is not None
    assert validation.status == "valid", [
        check.message for check in validation.checks if check.status == "failed"
    ]

    countries = WorldPackageCountriesService(registry)
    old = countries.get_country(world_id, "CZE", rating_year=1955)
    current = countries.get_country(world_id, "CZE", rating_year=2026)
    assert old is not None and current is not None
    assert old.country.rating_effective_year == 1955
    assert current.country.rating_effective_year == 2026
    assert old.country.court_count is None
    assert current.country.court_count is None


def test_portable_earth_clone_keeps_provenance_and_is_independent(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path, derived=True)
    registry = WorldPackageRegistryService(world_packages_root=root)
    validation = WorldPackageValidationService(registry)
    clone_service = WorldPackageCloneService(registry, validation)

    result = clone_service.clone_world(
        source_world_id=world_id,
        new_world_id="portable_copy",
        name="Portable copy",
        description="Independent editable clone.",
        dry_run=False,
    )
    assert result.ok
    assert result.package is not None
    assert result.package.type == "custom"
    assert result.package.editable is True
    assert result.validation is not None
    assert result.validation.status == "valid"

    source_history = _stored_history_path(root, world_id, "AAA")
    clone_context = json.loads(
        (root / "custom/portable_copy/countries/AAA/attributes/rating_context.json").read_text()
    )
    clone_history = root / "custom/portable_copy" / clone_context["rating_history_file"]
    assert clone_history.read_bytes() == source_history.read_bytes()

    changed = json.loads(clone_history.read_text())
    changed["years"]["1955"]["ratings"]["elite_support"]["value"] = 4.1
    clone_history.write_text(json.dumps(changed))
    assert json.loads(source_history.read_text())["years"]["1955"]["ratings"]["elite_support"]["value"] == 4.0



@pytest.mark.parametrize("world_id", ["fifa_earth", "atp_earth"])
def test_earth_history_survives_run_package_adapter(world_id):
    registry = WorldPackageRegistryService()
    document = WorldPackageRunAdapter(registry).build_document(world_id)
    country_entity = next(
        entity
        for entity in document.entities
        if entity.scope == "countries" and entity.source_entity_id == "CZE"
    )
    run_country = Country.model_validate(country_entity.payload)
    assert run_country.rating_history is not None
    assert len(run_country.rating_history.years) == 72
    assert run_country.at_rating_year(1955).rating_effective_year == 1955
    assert run_country.at_rating_year(2026).rating_effective_year == 2026
    generation_entities = [
        entity for entity in document.entities if entity.scope == "player_generation"
    ]
    assert len(generation_entities) == 1
    assert generation_entities[0].source_entity_id == "generation.player_identity"
    assert generation_entities[0].payload["given_names"]


@pytest.mark.parametrize("world_id", ["fifa_earth", "atp_earth"])
def test_full_earth_research_builds_to_valid_distributed_semantics(tmp_path, world_id):
    research_path = Path(f"config/earth_research/{world_id}.json")
    bundle = load_earth_research_bundle(research_path)
    output = tmp_path / world_id

    report = build_earth_package(
        base_package=Path("config/world_packages/real_world"),
        bundle=bundle,
        output=output,
    )
    assert report["coverage_complete"] is True
    assert report["required_country_count"] == 250
    assert report["authored_rating_count"] == 108_000
    assert report["observation_dataset_count"] == (399 if world_id == "fifa_earth" else 488)
    assert report["observation_record_count"] == (2236 if world_id == "fifa_earth" else 1039)
    assert report["realism_validated"] is False

    built_registry = WorldPackageRegistryService(world_packages_root=tmp_path)
    built_record = built_registry.get_package(world_id)
    assert built_record is not None
    assert built_record.country_count == 250
    validation = WorldPackageValidationService(built_registry).validate_package(world_id)
    assert validation is not None
    assert validation.status == "valid", [
        check.message for check in validation.checks if check.status == "failed"
    ]

    distributed_root = Path("config/world_packages") / world_id
    if world_id == "fifa_earth":
        # Rebuild the touched package files, including the project-prior manifest.
        # The installed model uses its original filename; the builder uses model_id.
        for relative in (
            "generation/country_rating_coverage.json",
            "generation/sources/fifa-ecuador-history-prior.json",
            "generation/observation_manifests/fifa-ecuador-history-prior-v1.json",
            "observations/normalized/fifa_ecuador_history_prior_v1.json",
            "generation/country_histories/ECU.json",
            "generation/country_histories/ARE.json",
            "generation/country_histories/QAT.json",
            "generation/sources/fifa-australia-history-prior.json",
            "generation/observation_manifests/fifa-australia-history-prior-v1.json",
            "generation/observation_manifests/fifa-australia-asfa-1956-v1.json",
            "observations/normalized/fifa_australia_history_prior_v1.json",
            "observations/normalized/fifa_australia_asfa_1956_v1.json",
            "generation/sources/fifa-europe-survey-priors.json",
            "generation/observation_manifests/fifa-europe-survey-priors-v1.json",
            "observations/normalized/fifa_europe_survey_priors_v1.json",
            *(f"generation/sources/fifa-batch{i}-history-priors.json" for i in (2, 3)),
            *(f"generation/observation_manifests/fifa-batch{i}-history-priors-v1.json" for i in (2, 3)),
            *(f"observations/normalized/fifa_batch{i}_history_priors_v1.json" for i in (2, 3)),
            *(f"generation/country_histories/{code}.json"
              for code in (
                  "HKG", "MAC", "TWN", "KIR", "MNP", "PRK", "TUV", "CAF", "COD", "COG", "SOM", "TLS", "SGP", "FSM", "AND", "RUS",
                  "JPN", "IND", "MAR", "SEN", "FRO", "USA", "ZAF",
                  "ARG", "AUS", "MEX", "NZL",
                  "AGO", "BGD", "CIV", "CMR", "DZA", "ETH", "IRN", "IRQ", "JOR", "LBY", "TUN",
                  "EST", "FIN", "HRV", "LTU", "LVA", "NOR", "POL", "ROU", "SVN", "UKR",
                  "ITA", "NLD", "BEL", "PRT", "AUT", "DNK", "SWE", "CHE",
                  "ASM", "PYF", "NCL", "COK", "FJI", "PNG", "SLB", "WSM", "TON", "VUT",
              )),
        ):
            assert (output / relative).read_bytes() == (distributed_root / relative).read_bytes(), relative
        for dataset_id, manifest in bundle.research.observation_datasets.items():
            if not dataset_id.startswith(("fifa-pacific-", "fifa-endpoints-", "fifa-review-")) and dataset_id not in {
                "fifa-gap5-sgp-association-2026-v1", "fifa-fsm-ofc-2015-v1",
                "fifa-uefa-andorra-history-v1", "fifa-russia-football-history-v1",
                "fifa-dprk-football-history-v1", "fifa-mnp-afc-current-2026-v1",
                "fifa-tls-admission-2005-v1", "fifa-tls-profile-2020-v1", "fifa-timor-leste-history-v1",
                "fifa-africa-asia-survey-priors-v1", "fifa-iran-founding-context-v1",
                "fifa-iran-history-v1", "fifa-bangladesh-history-v1",
                "fifa-structural-uefa-finland-profile-v1", "fifa-structural-uefa-latvia-profile-v1",
                "fifa-structural-uefa-ukraine-profile-v1", "fifa-ukraine-history-prior-v1",
                "fifa-uaf-upl-end-2022-v1", "fifa-uaf-upl-restart-2022-v1",
            }:
                continue
            for relative in (
                f"generation/sources/{manifest.source_id}.json",
                f"generation/observation_manifests/{dataset_id}.json",
                manifest.relative_path,
            ):
                assert (output / relative).read_bytes() == (distributed_root / relative).read_bytes()
        for group in ("tls", "sgp", "fsm", "and", "rus", "hkg", "mac", "twn"):
            model = f"generation/calibration/fifa-earth-{group}-reviewed-structure.v1.json"
            filename = f"fifa_{group}_reviewed_structure_v1.json"
            assert (output / model).read_bytes() == (
                distributed_root / "generation/calibration" / filename
            ).read_bytes(), model
        for group in ("kir", "mnp", "prk", "tuv", "caf", "cod", "cog", "som"):
            model = f"generation/calibration/fifa-earth-{group}-reviewed-structure.v2.json"
            filename = f"fifa_{group}_reviewed_structure_v2.json"
            assert (output / model).read_bytes() == (
                distributed_root / "generation/calibration" / filename
            ).read_bytes(), model
        for group in (
            "are", "qat", "ecu", "ang", "bgd", "civ", "cmr", "dza", "eth", "irn", "irq", "jor", "lby", "tun",
        ):
            model = f"generation/calibration/fifa-earth-{group}-model.v1.json"
            assert (output / model).read_bytes() == (
                distributed_root / f"generation/calibration/fifa_{group}_model_v1.json"
            ).read_bytes(), model
        for group in (
            "arg-mex-aus-nzl", "ita-nld-bel-prt", "aut-dnk-swe-che", "asm-pyf-ncl",
            "fji-png-slb-cok", "nor-fin-hrv-svn", "pol-rou-ukr-ltu",
        ):
            model = f"fifa-earth-country-history-{group}.v1.json"
            built_model = output / "generation/calibration" / model
            filename = f"fifa_{group.replace('-', '_')}_model_v1.json"
            assert built_model.read_bytes() == (
                distributed_root / "generation/calibration" / filename
            ).read_bytes()
        for group in ("wsm-ton-vut", "lva-est"):
            model = f"generation/calibration/fifa-earth-{group}-model.v1.json"
            filename = f"fifa_{group.replace('-', '_')}_model_v1.json"
            assert (output / model).read_bytes() == (
                distributed_root / "generation/calibration" / filename
            ).read_bytes(), model
        for group in ("jpn-ind-mar-sen", "fro-usa-zaf"):
            model = f"fifa-earth-reviewed-country-history-{group}.v1.json"
            built_model = output / "generation/calibration" / model
            filename = f"fifa_{group.replace('-', '_')}_review_model_v1.json"
            installed_model = distributed_root / "generation/calibration" / filename
            assert built_model.read_bytes() == installed_model.read_bytes()

        # Legacy histories retain integer spellings (7 vs 7.0) and UTF-8.
        # Compare parsed files from the actual builder, including all 250 codes.
        for code in bundle.research.countries:
            rel = f"generation/country_histories/{code}.json"
            assert json.loads((output / rel).read_bytes()) == json.loads(
                (distributed_root / rel).read_bytes()
            ), code
        installed = {}
        for path in (distributed_root / "generation/calibration").glob("*.json"):
            model = json.loads(path.read_bytes())
            if "annual_report_years" in model:
                key = model.get("model_id") or model["calibration_model_id"]
                assert key not in installed
                installed[key] = model
        expected = {
            key: model for key, model in bundle.calibration_models.items()
            if "annual_report_years" in model
        }
        assert len(expected) == 127
        assert installed == expected
        for key, model in expected.items():
            built = output / "generation/calibration" / f"{key}.json"
            assert json.loads(built.read_bytes()) == model

        # The installed structural observations use compact JSON. Check the
        # exact data plus manifest bytes for every dataset tied to this seed.
        from scripts.normalize_fifa_structural_events import DEFAULT_SEED, build_datasets

        seed_copy = distributed_root / DEFAULT_SEED.relative_to(research_path.parent)
        assert seed_copy.read_bytes() == DEFAULT_SEED.read_bytes()
        for dataset_id in build_datasets():
            path = bundle.research.observation_datasets[dataset_id].relative_path
            built = json.loads((output / path).read_text(encoding="utf-8"))
            compact = json.dumps(built, ensure_ascii=False, separators=(",", ":")) + "\n"
            assert (distributed_root / path).read_bytes() == compact.encode(), path
            manifest = f"generation/observation_manifests/{dataset_id}.json"
            assert (output / manifest).read_bytes() == (distributed_root / manifest).read_bytes()
    assert WorldPackageCountryStore(output).semantic_payload() == (
        WorldPackageCountryStore(distributed_root).semantic_payload()
    )
    built_identity = output / "generation/player_identity.json"
    distributed_identity = distributed_root / "generation/player_identity.json"
    assert built_identity.is_file()
    assert distributed_identity.is_file()
    assert json.loads(built_identity.read_text()) == json.loads(
        distributed_identity.read_text()
    )


def test_flat_csv_import_refuses_to_strip_history_from_editable_clone(tmp_path):
    root, world_id = _build_portable_test_package(tmp_path, derived=True)
    registry = WorldPackageRegistryService(world_packages_root=root)
    validation = WorldPackageValidationService(registry)
    clone_service = WorldPackageCloneService(registry, validation)
    result = clone_service.clone_world(
        source_world_id=world_id,
        new_world_id="history_csv_guard",
        name="History CSV guard",
        description="Editable historical clone.",
        dry_run=False,
    )
    assert result.ok

    clone_root = root / "custom/history_csv_guard"
    countries = CountriesConfigService(package_root=clone_root)
    csv_text = countries.export_countries_csv()
    history_path = _stored_history_path(root / "custom", "history_csv_guard", "AAA")
    history_before = history_path.read_bytes()

    imported = countries.import_countries_csv(csv_text=csv_text, dry_run=False)
    assert imported.ok is False
    assert any(
        "history-bearing World Packages" in error.message
        for error in imported.errors
    )
    assert history_path.read_bytes() == history_before
    assert WorldPackageValidationService(registry).validate_package("history_csv_guard").status == "valid"


def test_source_and_calibration_symlink_shards_are_rejected(tmp_path):
    for kind in ("source", "calibration"):
        case = tmp_path / kind
        case.mkdir()
        root, world_id = _build_portable_test_package(case, derived=True)
        if kind == "source":
            target = root / world_id / "generation/sources/test.json"
        else:
            target = (
                root
                / world_id
                / "generation/calibration/synthetic-calibration.v1.json"
            )
        outside = case / f"outside-{kind}.json"
        outside.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(outside)

        registry = WorldPackageRegistryService(world_packages_root=root)
        validation = WorldPackageValidationService(registry).validate_package(world_id)
        assert validation is not None
        assert validation.status == "errors"
        assert any(
            "symlink" in check.message
            for check in validation.checks
            if check.status == "failed"
        )
        assert registry.get_package(world_id) is None


@pytest.mark.parametrize(
    ("catalog", "message"),
    [
        ("country_rating_sources.json", "source catalogue"),
        ("country_rating_observation_datasets.json", "observation dataset catalogue"),
        ("country_rating_calibration_models.json", "calibration catalogue"),
    ],
)
def test_legacy_history_catalogs_must_be_package_owned(tmp_path, catalog, message):
    root, world_id = _build_portable_test_package(tmp_path, derived=True)
    generation = root / world_id / "generation"
    for directory, legacy_file in (
        ("sources", "country_rating_sources.json"),
        ("observation_manifests", "country_rating_observation_datasets.json"),
    ):
        shards = generation / directory
        aggregate = {path.stem: json.loads(path.read_text()) for path in shards.glob("*.json")}
        (generation / legacy_file).write_text(json.dumps(aggregate))
        shutil.rmtree(shards)

    model_id = "synthetic-calibration.v1"
    model_file = f"{model_id}.json"
    (generation / "calibration" / model_file).rename(generation / model_file)
    shutil.rmtree(generation / "calibration")
    (generation / "country_rating_calibration_models.json").write_text(json.dumps({
        "models": {model_id: {"relative_path": f"generation/{model_file}"}},
    }))

    registry = WorldPackageRegistryService(world_packages_root=root)
    service = WorldPackageValidationService(registry)
    assert service.validate_package(world_id).status == "valid"
    assert registry.get_package(world_id) is not None

    original = generation / catalog
    outside = tmp_path / catalog
    original.rename(outside)
    original.symlink_to(outside)

    def assert_catalog_is_rejected():
        result = service.validate_package(world_id)
        assert result.status == "errors"
        assert any(
            check.status == "failed" and message in check.message and "symlink" in check.message
            for check in result.checks
        )
        assert registry.get_package(world_id) is None

    assert_catalog_is_rejected()
    outside.unlink()
    assert_catalog_is_rejected()  # A dangling link is not an absent optional catalog.
