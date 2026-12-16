"""Disposable content for a men's singles season. No historical inputs or results."""

import json
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.application.world_package_registry_service import WorldPackageRegistryService
from beta_engine.application.world_package_run_adapter import (
    WORLD_COUNTRY_ENTITY_KIND,
    WorldPackageRunAdapter,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.countries import CountriesConfig, Country
from beta_engine.domain.countries.rating_history import GAME_ATTRIBUTE_NAMES, RATING_SCALE_V2
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument, PackageEntity, PackageType, SourceReference,
)
from tests.support.world_packages import materialize_test_world_package

CLOCK = RunCalendar.earth_default(start_year=2020, season_count=2)
WORLD = "sample_squash_world"
EDITION = "sample-cup-01"
PROVENANCE = {"source": "synthetic_squash_packages.py", "synthetic": True,
              "competition": "mens_singles", "season_index": 0}


def _anchor(code, year, value):
    # Synthetic test observations only. No nation or real player's ability is estimated.
    return {
        "historical_entity": code, "territory_mapping_note": "Fictional stable test identity",
        "ratings": {
            name: {
                "value": value, "method": "sourced_estimate", "confidence": "low",
                "source_ids": ["synthetic_squash_packages.py"],
                "observation_ids": [f"synthetic#{code}-{year}-{name}"],
                "rationale": "Synthetic interpolation test input only", "anchor_years": [year],
            }
            for name in GAME_ATTRIBUTE_NAMES
        },
    }


def _country(code):
    population = {year: 10_000_000 + (year - 1955) * 1000 for year in range(1955, 2051)}
    return Country(
        code=code, name=f"Test {code}", region="REG", travel_region="TRV", timezone_area="TZ1",
        population=population[2020], default_population_year=2020,
        default_population=population[2020], population_by_year=population,
        rating_scale=RATING_SCALE_V2, **dict.fromkeys(GAME_ATTRIBUTE_NAMES, 6),
        rating_history={
            "reference_year": 2020, "data_cutoff": "2020-12-31",
            "years": {1955: _anchor(code, 1955, 4), 2020: _anchor(code, 2020, 6)},
        },
    )


def world_document(*, with_identity):
    """The entire disposable source is gone before Package Preview."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        package = materialize_test_world_package(
            root / "custom", CountriesConfig(countries=[_country("XAA"), _country("XBB")]),
            world_id=WORLD,
        )
        (package / "geography/timezone_areas.json").write_text(json.dumps({
            "timezone_areas": [{"code": "TZ1", "name": "Test time area"}],
        }), encoding="utf-8")
        if with_identity:
            (package / "generation").mkdir(exist_ok=True)
            (package / "generation/player_identity.json").write_text(json.dumps({
                "given_names": ["Sample"], "family_names": ["Fixture"],
                "play_styles": ["attacking", "retrieving"],
                "archetypes": ["all-court tactician"], "growth_curves": ["balanced"],
            }), encoding="utf-8")
        registry = WorldPackageRegistryService(world_packages_root=root)
        return WorldPackageRunAdapter(registry).build_document(WORLD)


@dataclass(frozen=True)
class _Leaf:
    kind: PackageType
    package: str
    key: str
    scope: str

    @property
    def reference(self):
        return SourceReference(
            source_package_id=self.package, source_entity_id=self.key,
            expected_entity_kind=f"sample.{self.scope}.v1",
        )

    def document(self, payload, *references):
        entity = PackageEntity(
            source_entity_id=self.key, entity_kind=self.reference.expected_entity_kind,
            scope=self.scope, payload=payload, references=references,
        )
        return CanonicalPackageDocument(
            package_type=self.kind, package_id=self.package, source_version=1,
            provenance=PROVENANCE, explicit_scope=(self.scope,), entities=(entity,),
        )


CATEGORY = _Leaf(PackageType.CATEGORY, "sample_classes", "open", "class")
RULES = _Leaf(PackageType.CATEGORY, "sample_rules", "main", "rules")
POINTS = _Leaf(PackageType.CATEGORY, "sample_awards", "table", "points")
SERIES = _Leaf(PackageType.SERIES, "sample_series", "cup", "series")
PLAN = _Leaf(PackageType.CALENDAR, "sample_calendar", EDITION, "plan")
HOST = SourceReference(
    source_package_id=WORLD, source_entity_id="XAA", expected_entity_kind=WORLD_COUNTRY_ENTITY_KIND,
)


def season_setup():
    category = CATEGORY.document({"discipline": "mens_singles"})
    rules = RULES.document({
        "main_entrant_count": 4, "ranked": True, "best_of": 5, "games_to": 11, "win_by": 2,
    })
    points = POINTS.document({
        "validity_weeks": 52, "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
    })
    series = SERIES.document({"name": "Synthetic Cup"}, CATEGORY.reference)
    calendar = PLAN.document(
        {"clock": CLOCK.to_metadata(), "season_index": 0, "week": 52,
         "announcement_week": 51, "start_slot": 1},
        SERIES.reference, RULES.reference, POINTS.reference, HOST,
    )
    return CanonicalPackageDocument(
        package_type=PackageType.SETUP, package_id="sample_season", source_version=1,
        provenance=PROVENANCE, explicit_scope=("season-0",),
        children=(world_document(with_identity=True), category, rules, points, series, calendar),
    )


def _entity(state, ref):
    key = ref.source_package_id, ref.source_entity_id
    entity = next((e for e in state.entities
                   if (e.source_package_id, e.source_entity_id) == key), None)
    if entity is None:
        raise ValueError(f"Unresolved {ref.source_package_id}/{ref.source_entity_id}")
    if entity.entity_kind != ref.expected_entity_kind:
        raise ValueError(f"Unexpected kind for {ref.source_package_id}/{ref.source_entity_id}")
    return entity


def _resolve(state, ref, owner=None, *, reviewed=None):
    if owner is not None and ref not in owner.references:
        raise ValueError(f"Unexpected reference in {owner.source_entity_id}")
    entity = _entity(state, ref)
    expected = entity.source_baseline_fingerprint
    if ref == POINTS.reference and reviewed is not None:
        expected = reviewed
    if entity.content_fingerprint != expected:
        raise ValueError(f"Unreviewed local content in {ref.source_package_id}")
    return entity


def edition_request(state, clock, *, plan_key=PLAN, reviewed_points=None):
    """Test-only mapping for an explicitly selected synthetic plan in Saved."""
    plan = _resolve(state, plan_key.reference)
    calendar = plan.payload
    if calendar["clock"] != clock:
        raise ValueError("Calendar mismatch requires explicit review")
    series_ref, = (r for r in plan.references
                   if r.source_package_id == SERIES.package
                   and r.expected_entity_kind == SERIES.reference.expected_entity_kind)
    series = _resolve(state, series_ref, plan)
    category = _resolve(state, CATEGORY.reference, series)
    assert category.payload["discipline"] == "mens_singles"
    rules = _resolve(state, RULES.reference, plan)
    points = _resolve(state, POINTS.reference, plan, reviewed=reviewed_points)
    host = _resolve(state, HOST, plan)
    position = {"calendar": clock, "season_index": calendar["season_index"]}
    return {
        "edition_id": plan.source_entity_id, "name": series.payload["name"],
        "host_country_code": host.source_entity_id, "start_slot": calendar["start_slot"],
        "week": {**position, "week": calendar["week"]},
        "announcement_week": {**position, "week": calendar["announcement_week"]},
        **rules.payload, **points.payload,
    }
