"""FastAPI application entrypoint for the beta engine."""

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from beta_engine.api.deps import build_runtime
from beta_engine.api.routes import router as api_router
from beta_engine.api.storage_fault_handlers import install_storage_fault_handlers
from beta_engine.infrastructure.db.saved_v2_store import SavedV2IntegrityError

DEV_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


def _install_dev_cors(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=DEV_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def create_app(
    *,
    database_url: str | None = None,
    countries_config_path: str | None = None,
    manual_player_overrides_config_path: str | None = None,
    tournament_templates_config_path: str | None = None,
    calendar_config_dir: str | None = None,
    initial_player_pool_config_path: str | None = None,
    season_active_players_config_path: str | None = None,
    season_calendar_registry_path: str | None = None,
    season_category_points_registry_path: str | None = None,
    planning_season_calendar_registry_path: str | None = None,
    calendar_templates_registry_path: str | None = None,
    season_builder_apply_audit_log_path: str | None = None,
    planning_calendar_apply_audit_log_path: str | None = None,
    planning_calendar_apply_backup_dir: str | None = None,
    season_entry_lists_registry_path: str | None = None,
    season_draws_registry_path: str | None = None,
    season_matches_registry_path: str | None = None,
    season_event_results_registry_path: str | None = None,
    season_point_awards_registry_path: str | None = None,
    season_ranking_snapshots_registry_path: str | None = None,
    points_config_path: str | None = None,
    entry_tuning_config_path: str | None = None,
    world_packages_root: str | None = None,
    gen2_admin_store: str | None = None,
    gen2_admin_run_id: str | None = None,
    gen2_admin_branch_id: str | None = None,
) -> FastAPI:
    gen2_options = (gen2_admin_store, gen2_admin_run_id, gen2_admin_branch_id)
    if any(value is not None for value in gen2_options):
        if not all(gen2_options) or database_url is not None:
            raise ValueError("Gen II Admin needs a store, Run and Branch, without a stock database")
        from beta_engine.api.gen2_admin import create_gen2_admin_app

        pilot = create_gen2_admin_app(*gen2_options)
        _install_dev_cors(pilot)
        return pilot

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.runtime = build_runtime(database_url=database_url)
        from beta_engine.application.full_simulation_tasks import FullSimulationTaskWorker
        app.state.full_simulation_worker = FullSimulationTaskWorker(app.state.runtime.repository._session_factory)
        try:
            yield
        finally:
            app.state.full_simulation_worker.close()

    app = FastAPI(title="Squash Tour Beta Engine", version="0.1.0", lifespan=lifespan)
    _install_dev_cors(app)

    @app.exception_handler(SavedV2IntegrityError)
    async def _saved_v2_integrity(_request: Request, exc: SavedV2IntegrityError):
        # Physical Saved v2 storage failed authentication: fail closed as a
        # conflict on every endpoint, never as a partial or unverified read.
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    install_storage_fault_handlers(app)
    if countries_config_path is not None:
        app.state.countries_config_path = countries_config_path
    if manual_player_overrides_config_path is not None:
        app.state.manual_player_overrides_config_path = manual_player_overrides_config_path
    if tournament_templates_config_path is not None:
        app.state.tournament_templates_config_path = tournament_templates_config_path
    if calendar_config_dir is not None:
        app.state.calendar_config_dir = calendar_config_dir
    if initial_player_pool_config_path is not None:
        app.state.initial_player_pool_config_path = initial_player_pool_config_path
    if season_active_players_config_path is not None:
        app.state.season_active_players_config_path = season_active_players_config_path
    if season_calendar_registry_path is not None:
        app.state.season_calendar_registry_path = season_calendar_registry_path
    if season_category_points_registry_path is not None:
        app.state.season_category_points_registry_path = season_category_points_registry_path
    if planning_season_calendar_registry_path is not None:
        app.state.planning_season_calendar_registry_path = planning_season_calendar_registry_path
    if calendar_templates_registry_path is not None:
        app.state.calendar_templates_registry_path = calendar_templates_registry_path
    if season_builder_apply_audit_log_path is not None:
        app.state.season_builder_apply_audit_log_path = season_builder_apply_audit_log_path
    if planning_calendar_apply_audit_log_path is not None:
        app.state.planning_calendar_apply_audit_log_path = planning_calendar_apply_audit_log_path
    if planning_calendar_apply_backup_dir is not None:
        app.state.planning_calendar_apply_backup_dir = planning_calendar_apply_backup_dir
    if season_entry_lists_registry_path is not None:
        app.state.season_entry_lists_registry_path = season_entry_lists_registry_path
    if season_draws_registry_path is not None:
        app.state.season_draws_registry_path = season_draws_registry_path
    if entry_tuning_config_path is not None:
        app.state.entry_tuning_config_path = entry_tuning_config_path
    if season_matches_registry_path is not None:
        app.state.season_matches_registry_path = season_matches_registry_path
    if season_event_results_registry_path is not None:
        app.state.season_event_results_registry_path = season_event_results_registry_path
    if season_point_awards_registry_path is not None:
        app.state.season_point_awards_registry_path = season_point_awards_registry_path
    if season_ranking_snapshots_registry_path is not None:
        app.state.season_ranking_snapshots_registry_path = season_ranking_snapshots_registry_path
    if points_config_path is not None:
        app.state.points_config_path = points_config_path
    if world_packages_root is not None:
        app.state.world_packages_root = world_packages_root
    app.include_router(api_router)
    return app


app = create_app(
    gen2_admin_store=os.environ.get("SQUASH_GEN2_ADMIN_SQLITE"),
    gen2_admin_run_id=os.environ.get("SQUASH_GEN2_ADMIN_RUN_ID"),
    gen2_admin_branch_id=os.environ.get("SQUASH_GEN2_ADMIN_BRANCH_ID"),
)
