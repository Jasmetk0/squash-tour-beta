"""FIFA Earth batch 2: provenance must survive a real, scoped Run import."""
from __future__ import annotations

import json
from itertools import count
from pathlib import Path

import pytest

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
from scripts.materialize_fifa_earth_prototype import materialise

pytestmark = pytest.mark.pr_critical
CODES = ("IND", "JPN", "MAR", "SEN")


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

    # Independently regenerate all 1,728 numeric inputs from the untouched prototype.
    anchors = json.loads(
        Path("config/earth_research/fifa_earth_prototype_anchors_v2.json").read_text(
            encoding="utf-8"
        )
    )
    prototype = materialise(anchors, earth_country_codes=set(anchors["countries"]))
    for code, history in histories.items():
        expected = prototype["countries"][code]["years"]
        assert set(history.years) == set(expected) == set(range(1955, 2027))
        for year, entry in history.years.items():
            for name, rating in entry.ratings.items():
                reference = expected[year]["ratings"][name]
                assert rating.value == reference["value"]
                assert rating.anchor_years == reference["anchor_years"]
