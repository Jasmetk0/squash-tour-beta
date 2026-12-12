"""FIFA Earth histories: provenance must survive a real, scoped Run import."""
from __future__ import annotations

import hashlib
import json
from itertools import count
from pathlib import Path

import pytest

from beta_engine.application.earth_package_builder import load_earth_research_bundle
from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.application.world_package_registry_service import WorldPackageRegistryService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.infrastructure.db import (
    DatabaseSettings,
    SimulationPersistenceRepository,
    create_session_factory,
    create_sqlite_engine,
)
from scripts.materialize_fifa_batch3_histories import build_histories
from scripts.materialize_fifa_earth_prototype import materialise
from scripts.materialize_fifa_europe_surveys import _inputs, build_histories as build_europe

pytestmark = pytest.mark.pr_critical
PROTOTYPE = ("FRO", "IND", "JPN", "MAR", "SEN", "USA", "ZAF")
EUROPE = ("AUT", "BEL", "CHE", "DNK", "ITA", "NLD", "PRT", "SWE")
CODES = tuple(sorted(PROTOTYPE + EUROPE))


def _repository(url: str) -> SimulationPersistenceRepository:
    engine = create_sqlite_engine(DatabaseSettings(url=url))
    repository = SimulationPersistenceRepository(
        engine=engine, session_factory=create_session_factory(engine)
    )
    repository.bootstrap_schema()
    return repository


def test_fifa_history_selection_survives_sqlite_save_and_reopen(tmp_path):
    url = f"sqlite:///{tmp_path / 'fifa.db'}"
    repository = _repository(url)
    sequence = count(1)

    def allocate(kind: str) -> str:
        return f"fifa-{kind}-{next(sequence)}"

    created = RunContainerCreationService(repository, allocate).create_empty_run(
        display_name="FIFA Earth chronology"
    )
    target = {"run_id": created.run_id, "branch_id": created.viewer_branch_id}
    adapter = WorldPackageRunAdapter(WorldPackageRegistryService())
    document = adapter.build_document("fifa_earth")
    service = RunPackageService(repository)
    preview = service.preview(**target, document=document)
    applied = service.confirm(
        **target,
        document=document,
        command_id="apply-fifa-histories",
        selected_entities=tuple(f"fifa_earth/{code}" for code in CODES),
        expected_head_revision_id=preview.saved_head_revision_id,
        expected_draft_version=preview.draft_version,
        expected_state_fingerprint=preview.current_state_fingerprint,
        expected_preview_fingerprint=preview.preview_fingerprint,
    )
    saved = RunWorkingDraftService(repository, allocate).save(
        **target, expected_draft_version=applied.draft_version
    )
    reopened = RunPackageService(_repository(url)).get(**target)
    assert reopened is not None
    assert reopened.fingerprint == applied.state.fingerprint
    assert saved.saved_revision.payload["content"]["run_package_state"]["fingerprint"] == (
        reopened.fingerprint
    )
    projection = adapter.project_countries(reopened, package_id="fifa_earth")
    histories = {country.code: country.rating_history for country in projection.countries}
    assert sorted(histories) == list(CODES)
    fingerprint = document.source_fingerprint
    assert all(
        item.source_package_fingerprint == fingerprint
        for item in projection.provenance
    )
    assert histories["SEN"].years[1955].ratings["elite_support"].observation_ids == [
        "fifa-batch2-history-priors-v1#sen-baseline"
    ]
    assert histories["JPN"].years[1993].ratings["squash_popularity"].confidence == "low"

    usa = histories["USA"].years
    end = "fifa-structural-ussoccer-timeline-v1#usa-nasl-cessation-1985"
    assert end not in usa[1984].ratings["competition_quality"].observation_ids
    assert end in usa[1985].ratings["competition_quality"].observation_ids
    assert usa[1984].ratings["competition_quality"].anchor_years == [1984]
    assert usa[1984].ratings["competition_quality"].value == 3.4
    assert histories["FRO"].years[1985].ratings["squash_access"].confidence == "low"
    readmission = "fifa-structural-caf-south-africa-v1#zaf-readmission-1992"
    assert readmission not in histories["ZAF"].years[1991].ratings["elite_support"].observation_ids
    assert readmission in histories["ZAF"].years[1992].ratings["elite_support"].observation_ids

    # Independently regenerate all 3,024 numeric inputs from the original anchor values.
    anchors = json.loads(
        Path("config/earth_research/fifa_earth_prototype_anchors_v2.json").read_text(
            encoding="utf-8"
        )
    )
    prototype = materialise(anchors, earth_country_codes=set(anchors["countries"]))
    for code in PROTOTYPE:
        history = histories[code]
        expected = prototype["countries"][code]["years"]
        assert set(history.years) == set(expected) == set(range(1955, 2027))
        for year, entry in history.years.items():
            for name, rating in entry.ratings.items():
                reference = expected[year]["ratings"][name]
                assert rating.value == reference["value"]
                assert rating.anchor_years == reference["anchor_years"]

    _check_survey_histories(histories)


def _check_survey_histories(histories):
    # Pre-change 945b1ae5. Hash year, attribute, value in tenths, both endpoints
    # and every original survey ID eligible at the two documented report dates.
    baseline = hashlib.sha256()
    for code in EUROPE:
        history = histories[code]
        assert set(history.years) == set(range(1955, 2027))
        for year, entry in sorted(history.years.items()):
            for name, rating in sorted(entry.ratings.items()):
                assert rating.method == "derived_estimate"
                pro = name in {"development_quality", "competition_quality", "elite_support"}
                if year < 2007:
                    assert rating.confidence == "low"
                    assert rating.source_ids == ["fifa-europe-survey-priors"]
                    assert rating.observation_ids == [
                        f"fifa-europe-survey-priors-v1#{code.lower()}-backcast"
                    ]
                    assert "2006" in rating.rationale
                    survey_ids = []
                else:
                    sources = ["fifa-big-count-2006"]
                    if year >= 2024 and pro:
                        sources.append("fifa-professional-2023")
                    assert rating.source_ids == sources
                    if name in {"competition_quality", "elite_support"}:
                        assert rating.confidence == ("low" if year < 2024 else "medium")
                    survey_ids = rating.observation_ids
                row = [code, year, name, round(rating.value * 10), rating.anchor_years, survey_ids]
                baseline.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
    assert baseline.hexdigest() == "0318b5622d5df122f14a8e06abf64db684b683ae2ee7b0ca7b8450bbcb3347a5"


def test_fifa_batch3_histories_are_reproducible_from_reviewed_inputs():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    rebuilt = build_histories(bundle)
    assert set(rebuilt) == {"USA", "FRO", "ZAF"}
    for code, history in rebuilt.items():
        assert history == bundle.research.countries[code]
        expected = json.dumps(history.model_dump(mode="json"), indent=2) + "\n"
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == expected.encode()


def test_survey_histories_rebuild_without_reading_values_from_output():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    histories = build_europe(bundle)
    assert sorted(histories) == list(EUROPE)
    _check_survey_histories(histories)
    for code, history in histories.items():
        expected = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == expected.encode()

    # Equal survey year and metric do not permit transferring another association's count.
    model = bundle.calibration_models["fifa-earth-country-history-ita-nld-bel-prt.v1"]
    specs = model["survey_inputs"]
    direct = {
        spec[key]: code
        for code, spec in specs.items()
        for key in ("all_players", "registered", "clubs", "pro_players", "pro_clubs")
    }
    swapped = {**specs["ITA"], "clubs": specs["BEL"]["clubs"]}
    with pytest.raises(ValueError, match="ITA: invalid survey input for clubs"):
        _inputs("ITA", swapped, bundle.observations, direct)
    wrong_metric = {**specs["ITA"], "clubs": specs["ITA"]["registered"]}
    with pytest.raises(ValueError, match="ITA: invalid survey input for clubs"):
        _inputs("ITA", wrong_metric, bundle.observations, direct)
