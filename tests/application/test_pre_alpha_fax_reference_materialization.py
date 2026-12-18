from __future__ import annotations

import pytest

from beta_engine.application.initial_world import InitialWorldState
from beta_engine.application.pre_alpha_fax_current_week_ranking_snapshots import (
    PreAlphaFaxCurrentWeekRankingSnapshotApplyRequest,
    PreAlphaFaxCurrentWeekRankingSnapshotService,
)
from beta_engine.application.pre_alpha_fax_reference_materialization import (
    PreAlphaFaxReferenceMaterializationService,
    PreAlphaFaxReferenceMaterializeCommand,
    PreAlphaFaxReferenceRequest,
)
from beta_engine.application.run_container_creation_service import (
    RunContainerCreationService,
)
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.season_player_bootstrap_service import SeasonActivePlayer
from beta_engine.domain.players.initial_pool import GeneratedPlayerAttributes
from beta_engine.domain.players.models import HiddenCareerTraits
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    PackageType,
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.infrastructure.db import (
    DatabaseSettings,
    SimulationPersistenceRepository,
    create_session_factory,
    create_sqlite_engine,
)
from beta_engine.infrastructure.db.models import (
    AuthoritativeWorldStateModel,
    PublishedOfficialRankingModel,
)


def _repository(database_url: str) -> SimulationPersistenceRepository:
    engine = create_sqlite_engine(DatabaseSettings(url=database_url))
    repository = SimulationPersistenceRepository(
        engine=engine,
        session_factory=create_session_factory(engine),
    )
    repository.bootstrap_schema()
    return repository


def _ids():
    counter = {"value": 0}
    def make(kind: str) -> str:
        counter["value"] += 1
        return f"{kind}-{counter['value']}"
    return make


def _player(index: int) -> SeasonActivePlayer:
    ability = 70 + index % 20
    return SeasonActivePlayer(
        player_id=f"P{index:04d}",
        name=f"Player {index:04d}",
        country_code="CZE",
        nationality="CZE",
        birth_year=1975,
        birth_year_week=1,
        age_years_at_season_start=25,
        age_weeks_at_season_start=1300,
        current_ability=ability,
        potential_ability=max(ability, 90),
        potential_tier="A",
        career_stage="prime",
        play_style="balanced",
        archetype="all_court",
        attributes=GeneratedPlayerAttributes(
            technique=ability,
            movement=ability,
            physical=ability,
            mental=ability,
            consistency=ability,
            clutch=ability,
            recovery=ability,
        ),
        hidden_career_traits=HiddenCareerTraits(
            potential_ceiling=max(ability, 90),
            growth_curve="steady",
            professionalism=0.9,
            ambition=0.9,
            travel_tolerance=0.9,
            schedule_aggression=0.9,
            injury_proneness=0.1,
            resilience=0.9,
        ),
        season="2000/2001",
        source_pool_player_id=f"P{index:04d}",
        source_generation_fingerprint=f"src-{index}",
        source_generation="initial_pool",
        manual_override=False,
        locked_from_initial_pool=True,
        bootstrap_fingerprint=f"boot-{index}",
        bootstrap_seed=200001,
        bootstrap_id="FAX-REFERENCE",
    )


class _WorldAdapter:
    def build_document(self, world_id: str) -> CanonicalPackageDocument:
        return CanonicalPackageDocument(
            package_type=PackageType.WORLD,
            package_id=world_id,
            source_version=1,
            provenance={"source": "test"},
            explicit_scope=("world",),
            entities=(
                PackageEntity(
                    source_entity_id="CZE",
                    entity_kind="world.country.v1",
                    entity_schema_version=1,
                    scope="world",
                    payload={
                        "code": "CZE",
                        "name": "Czechia",
                        "region": "EUROPE",
                        "population": 10_000_000,
                        "wealth_support": 5,
                        "squash_popularity": 5,
                        "squash_tradition": 5,
                        "system_quality": 5,
                        "travel_region": "EUROPE",
                    },
                ),
            ),
        )


class _CalendarAdapter:
    def __init__(self, count: int = 80):
        self.count = count

    def build_document(self, season: str) -> CanonicalPackageDocument:
        metadata = PackageEntity(
            source_entity_id="calendar.metadata",
            entity_kind="calendar.metadata.v1",
            entity_schema_version=1,
            scope="season_calendar",
            payload={
                "season": season,
                "metadata": None,
                "validation_warnings": [],
                "validation_errors": [],
            },
        )
        events = []
        for index in range(1, self.count + 1):
            event = SeasonCalendarEvent.model_validate(
                {
                    "event_id": f"FAX-WT-{index:03d}",
                    "season": season,
                    "season_week": ((index - 1) % 61) + 1,
                    "template_id": "FAX-REFERENCE",
                    "event_name": f"FAX World Tour {index:03d}",
                    "category": "REFERENCE",
                    "tour_level": "WORLD_TOUR",
                    "host_country": "CZE",
                    "region": "EUROPE",
                    "main_draw_size": 8,
                    "qualification_draw_size": 0,
                    "seeds_count": 2,
                    "qualifier_spots": 0,
                    "wild_cards": 0,
                    "byes": 0,
                    "ranking_status": "unranked",
                    "ranking_configuration_legacy": False,
                }
            )
            events.append(
                PackageEntity(
                    source_entity_id=event.event_id,
                    entity_kind="calendar.event.v1",
                    entity_schema_version=1,
                    scope="season_calendar",
                    payload=event.model_dump(mode="json"),
                )
            )
        return CanonicalPackageDocument(
            package_type=PackageType.CALENDAR,
            package_id="calendar-2000-2001",
            source_version=1,
            provenance={"source": "explicit-pre-alpha-test-reference"},
            explicit_scope=("season_calendar",),
            entities=(metadata, *events),
        )


class _InitialWorldService:
    def preview(self, *, run_id: str, branch_id: str, request):
        players = tuple(_player(i) for i in range(1, request.generation.target_pool_size + 1))
        return InitialWorldState(
            run_id=run_id,
            branch_id=branch_id,
            players=players,
            policies=(OfficialRankingPolicy(policy_id="msa-official-2000-01", best_n=15),),
            source_kind="run_world_generated_pool.v1",
            source_season="2000/2001",
            source_fingerprint="a" * 64,
            world_package_id=request.generation.world_package_id,
            world_country_content_fingerprint="b" * 64,
            world_generation_content_fingerprint="c" * 64,
            run_world_pool_preview_fingerprint="a" * 64,
            bootstrap_seed=request.generation.seed,
            bootstrap_fingerprint="d" * 64,
            adopted_by_command_id=request.command_id,
            audit_label=request.audit_label,
            audit_reason=request.audit_reason,
            adoption_request_fingerprint=request.fingerprint_for_scope(
                run_id=run_id, branch_id=branch_id
            ),
        )


@pytest.mark.pr_critical
def test_materializes_persisted_copied_fax_reference_that_passes_release_input_gate(tmp_path) -> None:
    repository = _repository(f"sqlite:///{tmp_path / 'fax-reference.db'}")
    service = PreAlphaFaxReferenceMaterializationService(
        repository=repository,
        id_factory=_ids(),
        world_adapter=_WorldAdapter(),
        calendar_adapter=_CalendarAdapter(),
        initial_world_service=_InitialWorldService(),
    )
    request = PreAlphaFaxReferenceRequest(
        display_name="Copied FAX Release Reference",
        world_package_id="official_fax_world",
        target_pool_size=1000,
    )
    preview = service.preview(request)

    assert preview.ready_to_materialize is True
    assert preview.world_entity_count == 1
    assert preview.world_tour_edition_count == 80
    assert preview.calendar_event_count == 80
    assert len(preview.preview_fingerprint) == 64

    result = service.materialize(
        PreAlphaFaxReferenceMaterializeCommand(
            request=request,
            expected_preview_fingerprint=preview.preview_fingerprint,
        )
    )

    assert result.acceptance_profile.ready_for_long_acceptance is True
    assert result.acceptance_profile.timeline_season_count == 50
    assert result.acceptance_profile.initial_player_count == 1000
    assert result.acceptance_profile.world_tour_edition_count == 80
    assert result.acceptance_profile.calendar_package_id == "calendar-2000-2001"
    assert len(result.initial_ranking_fingerprint) == 64
    assert result.authoritative_world_initialized is True

    with repository._session_factory() as session:
        world = session.get(
            AuthoritativeWorldStateModel,
            (result.run_id, result.branch_id),
        )
        publication = session.get(
            PublishedOfficialRankingModel,
            (result.run_id, result.branch_id, 0),
        )
        assert world is not None
        assert world.current_ordinal == 0
        assert world.ranking_fingerprint == result.initial_ranking_fingerprint
        assert publication is not None
        assert publication.snapshot_fingerprint == result.initial_ranking_fingerprint

    revision_state = repository.get_branch_revision_state(branch_id=result.branch_id)
    assert revision_state.saved_head_revision_id == result.saved_revision_id
    assert revision_state.working_draft.status == "clean"
    assert repository.verify_branch_saved_revision_hash(
        revision_id=result.saved_revision_id
    )

    ranking_bootstrap = PreAlphaFaxCurrentWeekRankingSnapshotService(
        repository._session_factory
    )
    ranking_preview = ranking_bootstrap.preview(
        run_id=result.run_id,
        branch_id=result.branch_id,
    )
    assert ranking_preview.current_week.model_dump(mode="json") == {
        "season_index": 0,
        "week": 1,
    }
    assert len(ranking_preview.event_ids) == 2
    assert set(ranking_preview.event_phases.values()) == {
        "ranking_snapshot_required"
    }
    assert ranking_preview.event_ids_requiring_adoption == ranking_preview.event_ids
    assert ranking_preview.ranking_snapshot_fingerprint == (
        result.initial_ranking_fingerprint
    )

    ranking_apply = ranking_bootstrap.apply(
        run_id=result.run_id,
        branch_id=result.branch_id,
        request=PreAlphaFaxCurrentWeekRankingSnapshotApplyRequest(
            command_id="fax-week1-ranking-snapshots",
            expected_preview_fingerprint=ranking_preview.preview_fingerprint,
        ),
    )
    assert ranking_apply.adopted_event_ids == ranking_preview.event_ids
    assert ranking_apply.exact_retry_event_ids == ()
    assert set(ranking_apply.post_apply_phases.values()) == {
        "entry_field_required"
    }
    assert ranking_apply.all_ranking_snapshots_ready is True

    retry = ranking_bootstrap.apply(
        run_id=result.run_id,
        branch_id=result.branch_id,
        request=PreAlphaFaxCurrentWeekRankingSnapshotApplyRequest(
            command_id="fax-week1-ranking-snapshots",
            expected_preview_fingerprint=ranking_preview.preview_fingerprint,
        ),
    )
    assert retry.adopted_event_ids == ()
    assert retry.exact_retry_event_ids == ranking_preview.event_ids
    assert set(retry.post_apply_phases.values()) == {"entry_field_required"}


def test_preview_rejects_non_reference_world_tour_count_without_creating_run(tmp_path) -> None:
    repository = _repository(f"sqlite:///{tmp_path / 'fax-reference-invalid.db'}")
    service = PreAlphaFaxReferenceMaterializationService(
        repository=repository,
        id_factory=_ids(),
        world_adapter=_WorldAdapter(),
        calendar_adapter=_CalendarAdapter(count=79),
        initial_world_service=_InitialWorldService(),
    )
    request = PreAlphaFaxReferenceRequest(
        display_name="Invalid Copied FAX",
        world_package_id="official_fax_world",
    )
    preview = service.preview(request)

    assert preview.ready_to_materialize is False
    assert preview.world_tour_edition_count == 79

    with pytest.raises(ValueError, match="exactly 80"):
        service.materialize(
            PreAlphaFaxReferenceMaterializeCommand(
                request=request,
                expected_preview_fingerprint=preview.preview_fingerprint,
            )
        )
    assert repository.list_run_containers() == []


@pytest.mark.pr_critical
@pytest.mark.parametrize("changed_source", ["world", "calendar"])
def test_materialization_installs_reviewed_documents_even_if_source_changes_during_creation(
    tmp_path, monkeypatch, changed_source,
):
    repository = _repository(f"sqlite:///{tmp_path / 'source-race.db'}")
    world = _WorldAdapter()
    calendar = _CalendarAdapter()
    original_builder = (world if changed_source == "world" else calendar).build_document
    changed = False

    def document_after_source_change(*args, **kwargs):
        document = original_builder(*args, **kwargs)
        return document.model_copy(update={"provenance": {"source": "changed after review"}}) if changed else document

    monkeypatch.setattr(world if changed_source == "world" else calendar, "build_document", document_after_source_change)
    create = RunContainerCreationService.create_empty_run

    def create_and_change_source(self, **kwargs):
        nonlocal changed
        run = create(self, **kwargs)
        changed = True
        return run

    monkeypatch.setattr(RunContainerCreationService, "create_empty_run", create_and_change_source)
    service = PreAlphaFaxReferenceMaterializationService(
        repository, _ids(), world, calendar, _InitialWorldService(),
    )
    request = PreAlphaFaxReferenceRequest(display_name="Reviewed source race", world_package_id="official_fax_world")
    preview = service.preview(request)
    result = service.materialize(PreAlphaFaxReferenceMaterializeCommand(
        request=request, expected_preview_fingerprint=preview.preview_fingerprint,
    ))
    installed = RunPackageService(repository).get(run_id=result.run_id, branch_id=result.branch_id)
    fingerprints = {row.package_id: row.source_fingerprint for row in installed.package_versions}
    assert fingerprints[request.world_package_id] == preview.world_source_fingerprint
    assert fingerprints["calendar-2000-2001"] == preview.calendar_source_fingerprint
    changed_document = document_after_source_change(request.world_package_id if changed_source == "world" else request.season)
    assert changed_document.source_fingerprint not in fingerprints.values()


@pytest.mark.pr_critical
@pytest.mark.parametrize("changed_source", ["world", "calendar"])
def test_changed_source_before_materialization_rejects_preview_without_creating_run(
    tmp_path, monkeypatch, changed_source,
):
    repository = _repository(f"sqlite:///{tmp_path / 'stale-source.db'}")
    world, calendar = _WorldAdapter(), _CalendarAdapter()
    service = PreAlphaFaxReferenceMaterializationService(
        repository, _ids(), world, calendar, _InitialWorldService(),
    )
    request = PreAlphaFaxReferenceRequest(display_name="Stale source", world_package_id="official_fax_world")
    preview = service.preview(request)
    adapter = world if changed_source == "world" else calendar
    original = adapter.build_document
    monkeypatch.setattr(adapter, "build_document", lambda *a, **kw: original(*a, **kw).model_copy(update={"provenance": {"source": "new source version"}}))
    with pytest.raises(ValueError, match="changed since review"):
        service.materialize(PreAlphaFaxReferenceMaterializeCommand(
            request=request, expected_preview_fingerprint=preview.preview_fingerprint,
        ))
    assert repository.list_run_containers() == []


@pytest.mark.pr_critical
def test_approved_opening_binds_only_the_original_w1_pair_and_calendar(tmp_path):
    from beta_engine.application.pre_alpha_fax_reference_opening import with_opening_plan
    from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
    from tests.support.fax_reference import fax_opening_plan

    source = _source(tmp_path)
    world = _WorldAdapter().build_document("official_fax_world")
    calendar = source.build_document("2000/2001")
    plan = fax_opening_plan()
    bound = with_opening_plan(world, calendar, plan)
    assert bound.source_fingerprint != calendar.source_fingerprint
    assert bound.entities == calendar.entities
    assert "fax_reference_opening" not in calendar.provenance
    plan["edition_ids"].clear()
    assert bound.provenance["fax_reference_opening"] == fax_opening_plan()
    with pytest.raises(ValueError, match="already carries"):
        with_opening_plan(world, bound, None)
    with pytest.raises(ValueError, match="restricted"):
        with_opening_plan(world.model_copy(update={"package_id": "other"}), calendar, fax_opening_plan())
    with pytest.raises(ValueError, match="restricted"):
        with_opening_plan(world, source.build_document("2000/2001", source_version=2), fax_opening_plan())
    for change in ({"year_week": 38}, {"qualification_draw_size": 24}, {"start_season_week": 2}):
        altered = calendar.model_copy(deep=True)
        gold = next(e for e in altered.entities if e.source_entity_id == "FAX-ACCEPT-WT-001")
        gold.payload.update(change)
        with pytest.raises(ValueError, match="opening pair"):
            with_opening_plan(world, altered, fax_opening_plan())


@pytest.mark.pr_critical
def test_opening_history_guard_follows_the_pair_without_blocking_other_weeks():
    from types import SimpleNamespace

    from beta_engine.application.pre_alpha_fax_reference_opening import guard_current_week_bootstrap
    from beta_engine.domain.rankings.official import RankingWeek
    from tests.support.fax_reference import fax_opening_plan

    package_id = "calendar-2000-2001"
    plan = fax_opening_plan()
    original = SimpleNamespace(package_id=package_id, provenance={"fax_reference_opening": plan})
    edited = SimpleNamespace(package_id=package_id, provenance={})
    state = SimpleNamespace(package_versions=(original, edited))
    moved = SimpleNamespace(event_id=plan["edition_ids"][0], season_week=2)
    other = SimpleNamespace(event_id="FAX-ACCEPT-WT-004", season_week=3)
    projection = SimpleNamespace(calendar=SimpleNamespace(events=(moved, other)))

    def check(week):
        guard_current_week_bootstrap(state, package_id, projection, RankingWeek(season_index=0, week=week))

    for week in (1, 2):
        with pytest.raises(ValueError, match="FAX_PRESTART_EVIDENCE_REQUIRED"):
            check(week)
    check(3)
    plan["draw_year_week"] = 37
    with pytest.raises(ValueError, match="exact owner-reviewed"):
        check(1)


def test_pure_source_review_matches_stock_and_preserves_compatibility():
    import subprocess
    import sys

    from beta_engine.application.pre_alpha_fax_reference_source import (
        PreAlphaFaxReferenceRequest as SourceRequest,
        PreAlphaFaxReferenceSourcePreviewService,
    )

    subprocess.run(
        [sys.executable, "-c", """
import sys
import beta_engine.application.pre_alpha_fax_reference_source
assert "sqlalchemy" not in sys.modules
assert "beta_engine.application.pre_alpha_fax_reference_materialization" not in sys.modules
"""],
        check=True,
        timeout=30,
    )
    assert SourceRequest is PreAlphaFaxReferenceRequest
    request = SourceRequest(display_name="Source-only review", world_package_id="official_fax_world")
    for edition_count in (79, 80):
        world, calendar = _WorldAdapter(), _CalendarAdapter(edition_count)
        preview = PreAlphaFaxReferenceSourcePreviewService(world, calendar)
        writer = PreAlphaFaxReferenceMaterializationService(None, None, world, calendar, None)
        source = preview.preview(request)
        stock = writer.preview(request)
        assert source.model_dump_json() == stock.model_dump_json()
        assert source.preview_fingerprint == stock.preview_fingerprint
        assert source.ready_to_materialize is (edition_count == 80)


def test_prepared_sources_keeps_exact_single_capture_from_each_adapter():
    from beta_engine.application.pre_alpha_fax_reference_source import PreAlphaFaxReferenceSourcePreviewService

    request = PreAlphaFaxReferenceRequest(display_name="Exact pair", world_package_id="official_fax_world")
    world = _WorldAdapter().build_document(request.world_package_id)
    calendar = _CalendarAdapter().build_document(request.season)
    seen = []

    class Adapter:
        def __init__(self, value):
            self.value = value

        def build_document(self, source_id):
            seen.append(source_id)
            return self.value

    result = PreAlphaFaxReferenceSourcePreviewService(Adapter(world), Adapter(calendar)).prepared_sources(request)
    assert seen == [request.world_package_id, request.season]
    assert result.world is world
    assert result.calendar is calendar
    assert result.preview.world_source_fingerprint == world.source_fingerprint
    assert result.preview.calendar_source_fingerprint == calendar.source_fingerprint
