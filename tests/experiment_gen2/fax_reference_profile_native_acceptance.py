"""Opt-in real reference FAX setup on native L5, without any legacy Run.

The provisional points profile is explicit and copied into disposable storage.
The existing owner-reviewed W1 plan is reused; no new sporting dates or
tuning policy are approved here. This checks setup, not playable activation.
"""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from time import perf_counter

from beta_engine.application.fax_opening_history import CALENDAR, HISTORY
from beta_engine.application.fax_prestart_history_proposal import FaxTimingReview
from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    PreAlphaFaxAcceptanceCalendarSource,
)
from beta_engine.application.pre_alpha_fax_reference_source import (
    PreAlphaFaxReferenceRequest,
    PreAlphaFaxReferenceSourcePreviewService,
)
from beta_engine.application.saved_initial_world_component import (
    INITIAL_WORLD_COMPONENT_KEY,
    load_saved_initial_world,
)
from beta_engine.application.season_calendar_service import SeasonCalendarService
from beta_engine.application.season_category_points_service import SeasonCategoryPointsService
from beta_engine.application.tournament_templates_service import TournamentTemplatesConfigService
from beta_engine.application.world_package_registry_service import WorldPackageRegistryService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.domain.tournaments.prestart_entry import BINDING
from beta_engine.experiment_gen2.fax_neutral_setup import (
    admit_reviewed_sources,
    confirm_fresh_opening_health,
    confirm_reviewed_prestart_draw,
    confirm_reviewed_prestart_entry,
    create_neutral_setup,
    generate_reviewed_population,
    install_reviewed_packages,
    install_reviewed_prestart_history,
    prepare_prestart_review_fingerprint,
    preview_fresh_opening_health,
    preview_reviewed_prestart_draw,
    preview_reviewed_prestart_entry,
)
from beta_engine.experiment_gen2.l5store import L5Store
from tests.experiment_gen2.test_fax_neutral_setup import (
    _assert_fresh_without_orm,
    _owner,
    _position,
)
from tests.support.fax_reference import (
    FAX_REFERENCE_V1_SOURCE_TREE_HASH,
    compute_source_tree_hash,
    copy_reference_source,
    fax_opening_plan,
)


def test_provisional_reference_profile_native_prestart_entry_draw_health(tmp_path):
    started = perf_counter()
    root = Path(__file__).resolve().parents[2]
    builtin = root / "config/world_packages/official_fax_world"
    point_source = root / "config/points/fax_reference_2000_2001_v1.json"
    templates_path = root / "config/tournament_templates/mvp_templates.json"
    points_digest = sha256(point_source.read_bytes()).hexdigest()
    templates_digest = sha256(templates_path.read_bytes()).hexdigest()
    copied = copy_reference_source(
        repository_root=root,
        destination=tmp_path / "world-packages/official_fax_world",
    )
    assert copied.source_tree_hash == FAX_REFERENCE_V1_SOURCE_TREE_HASH
    registry = tmp_path / "points.json"
    copyfile(point_source, registry)
    templates = TournamentTemplatesConfigService(config_path=templates_path)
    points = SeasonCategoryPointsService(templates, registry_path=registry)
    service = PreAlphaFaxReferenceSourcePreviewService(
        WorldPackageRunAdapter(WorldPackageRegistryService(world_packages_root=copied.root.parent)),
        PreAlphaFaxAcceptanceCalendarSource(
            template_service=templates,
            calendar_validation_service=SeasonCalendarService(
                template_service=templates, category_points_service=points,
            ),
        ),
    )
    request = PreAlphaFaxReferenceRequest(
        display_name="Disposable provisional FAX v1",
        world_package_id=copied.world_id,
        seed=200001,
        target_pool_size=1000,
        opening_mode="native_v87.v1",
        opening_plan=fax_opening_plan(),
    )
    preview = service.preview(request)
    assert preview.ready_to_materialize and not preview.point_blockers
    assert preview.world_tour_edition_count == 80
    path = tmp_path / "native.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        origin = store.read_header(scope["run_id"], *_position(created))
        assert origin["parent_revision_id"] is origin["parent_root"] is None
        assert origin["components"] == {}
        admitted = admit_reviewed_sources(
            store, **scope, expected_head=_position(created), request=request,
            source_service=service, expected_preview_fingerprint=preview.preview_fingerprint,
        )
        installed = install_reviewed_packages(store, **scope, expected_head=_position(admitted))
        populated = generate_reviewed_population(store, **scope, expected_head=_position(installed))
        assert populated["steps"] == 3 and populated["phase"] == "v87_population_prepared"
        chain = store.authenticated_lineage(**scope)
        head = chain[0][2]
        world = load_saved_initial_world({
            "run": {"run_calendar": populated["origin"]["time_frame"]},
            "content": {
                INITIAL_WORLD_COMPONENT_KEY: store.get_json(head["components"][INITIAL_WORLD_COMPONENT_KEY]),
                "player_lifecycle": store.get_json(head["components"]["player_lifecycle"]),
            },
        }, **scope)
        assert len({p.player_id for p in world.players}) == len(world.players) == 1000
        assert world.bootstrap_seed == request.seed and world.initial_turn_pro
        reviews = {
            eid: FaxTimingReview(
                command_id=f"reference-v1-{eid}",
                operator_label="Explicit internal reference witness",
                audit_reason="Reuse the previously owner-reviewed W1 opening plan only",
            )
            for eid in request.opening_plan["edition_ids"]
        }
        tuning = EntryTuningConfig()
        saved = install_reviewed_prestart_history(
            store, **scope, expected_head=_position(populated),
            tuning=tuning, timing_reviews=reviews,
            expected_review_fingerprint=prepare_prestart_review_fingerprint(tuning, reviews),
        )
        assert saved["steps"] == 4 and saved["phase"] == "reviewed_prestart_history_installed"
        all_headers = store.authenticated_lineage(**scope)
        assert all_headers[1:] == chain
        final = all_headers[0][2]
        assert final["tour_fingerprint"] is final["checkpoint_fingerprint"] is None
        assert store.read_header(scope["run_id"], *_position(created)) == origin
        key = RUN_PACKAGE_COMPONENT_KEY
        state = load_saved_run_package_state(
            {"content": {key: store.get_json(final["components"][key])}}, **scope,
        )
        assert {v.package_id for v in state.package_versions} == {request.world_package_id, CALENDAR, HISTORY}
        events = [row for row in state.entities if row.entity_kind == "calendar.event.v1"]
        assert len(events) == 80
        bound = {row.source_entity_id for row in events if BINDING in row.payload["event_level_overrides"]}
        assert bound == set(request.opening_plan["edition_ids"])
        for row in events:
            table = row.payload["ranking_points_table"]
            if row.payload["category"] == "GOLD":
                assert [table[k] for k in ("qualification_winner", "qualification_final", "qualification_semifinal")] == [40, 20, 10]
            else:
                assert row.payload["category"] == "PLATINUM"
                assert [table[k] for k in ("qualification_winner", "qualification_final", "qualification_semifinal", "qualification_round")] == [70, 35, 18, 9]
        # Require explicit separate reviews of History's proposed decisions,
        # later Draws and identity-only Health. Preview does not move HEAD.
        for phase, preview_command, confirm_command in (
            ("entry", preview_reviewed_prestart_entry, confirm_reviewed_prestart_entry),
            ("draw", preview_reviewed_prestart_draw, confirm_reviewed_prestart_draw),
            ("health", preview_fresh_opening_health, confirm_fresh_opening_health),
        ):
            stage_start = perf_counter()
            prior_chain = store.authenticated_lineage(**scope)
            args = dict(**scope, expected_head=_position(saved))
            store.db.execute("PRAGMA query_only=ON")
            review = preview_command(store, **args)
            store.db.execute("PRAGMA query_only=OFF")
            assert store.authenticated_lineage(**scope) == prior_chain
            if phase == "entry":
                assert review["slots"] == 2 and review["verdicts"] > 0
                print(f"Entry: {review['slots']} slots, {review['verdicts']} verdicts")
            elif phase == "draw":
                assert review["draw_entities"] == 6
                print(f"Draw: {review['draw_entities']} reviewed package entities")
            else:
                assert review["player_count"] == 1000
                print(f"Health: {review['player_count']} fresh identity profiles")
            saved = confirm_command(store, **args, expected_review_fingerprint=review["review_fingerprint"])
            chain_after = store.authenticated_lineage(**scope)
            assert chain_after[1:] == prior_chain
            assert chain_after[0][2]["checkpoint_fingerprint"] is None
            assert chain_after[0][2]["tour_fingerprint"] is None
            print(f"{phase} review and Save seconds: {perf_counter()-stage_start:.3f}")
        assert saved["steps"] == 7 and saved["phase"] == "fresh_opening_health_confirmed"
        assert store.revision_count() == 8
        assert list(store.db.execute("PRAGMA quick_check")) == [("ok",)]
        assert list(store.db.execute("PRAGMA foreign_key_check")) == []
        assert not store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone()
        print(f"Native reference: 1000 players; 80 editions; {len(bound)} signed opening bindings; 8 immutable revisions")
        print(f"World source: {preview.world_source_fingerprint}; Calendar source: {preview.calendar_source_fingerprint}")
        print(f"Saved head: {saved['head']}; root: {saved['root']}; setup seconds: {perf_counter()-started:.3f}")
    # Reopen in an independent process without stock ORM, after removing the
    # disposable live points input. Earlier saved snapshots must suffice.
    assert sha256(registry.read_bytes()).hexdigest() == points_digest
    registry.unlink()
    before = sha256(path.read_bytes()).hexdigest()
    replay_started = perf_counter()
    _assert_fresh_without_orm(path, scope, saved, timeout=180)
    assert sha256(path.read_bytes()).hexdigest() == before
    assert sha256(point_source.read_bytes()).hexdigest() == points_digest
    assert sha256(templates_path.read_bytes()).hexdigest() == templates_digest
    assert compute_source_tree_hash(copied.root) == compute_source_tree_hash(builtin) == copied.source_tree_hash
    print(f"Cold replay seconds: {perf_counter()-replay_started:.3f}; primary bytes: {path.stat().st_size}; sha256: {before}")
