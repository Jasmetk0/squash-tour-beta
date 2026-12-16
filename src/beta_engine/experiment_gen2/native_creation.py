"""Direct creation of a configured, unplayed custom Tour in an independent L5 file."""

import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.application.calendar_initial_health_service import (
    CalendarInitialHealthService,
)
from beta_engine.application.calendar_initial_world import (
    CalendarInitialWorldState,
    derive_calendar_bootstrap_lifecycle,
)
from beta_engine.application.calendar_initial_world_adoption_service import (
    CalendarInitialWorldAdoptionService,
)
from beta_engine.application.calendar_tour_service import initial_tour
from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
    RunCalendarInitialPoolPreviewService,
)
from beta_engine.application.run_package_service import package_entity_snapshot
from beta_engine.application.world_package_registry_service import (
    WorldPackageRegistryService,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_initial_health import (
    CalendarInitialHealthState,
)
from beta_engine.domain.players.calendar_lifecycle import CalendarPlayerLifecycleState
from beta_engine.domain.players.fax_sporting_root import NativeSportingRoot
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_containers import (
    INITIAL_BRANCH_DISPLAY_NAME,
    WORKING_RUN_STATUS,
    normalize_run_display_name,
)
from beta_engine.domain.run_packages import (
    AppliedPackageVersion,
    RunPackageState,
    canonical_hash,
)
from beta_engine.domain.run_revisions import initial_saved_revision_payload
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalCompetitionCheckpoint,
    GlobalTourState,
    upgrade,
)
from beta_engine.experiment_gen2.l5store import NATIVE_CREATION, NATIVE_SCHEMA, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


class NativeSetup(FrozenInput):
    """One initialization command shared by population and Health, before any Save."""

    generation: RunCalendarInitialPoolPreviewRequest
    lifecycle_policy: PlayerLifecyclePolicy = PlayerLifecyclePolicy(
        policy_id="gen2-native.v1",
        automatic_retirement_age=46,
        provenance="Custom native Tour initialization",
        tour_entry_rule="turn_pro.v87",
    )
    command_id: str = "gen2-create"
    audit_label: str = "Admin"
    audit_reason: str = "Create a configured native Gen II Tour"
    initialization_policy: str = "fresh_without_history.v1"

    def fingerprint(self, run_id, branch_id):
        return canonical_hash(
            {"run_id": run_id, "branch_id": branch_id, "request": self.model_dump(mode="json")}
        )


@dataclass(frozen=True)
class Opening:
    head_id: str
    clock: RunCalendar
    payload: dict
    world: CalendarInitialWorldState
    lifecycle: dict[int, CalendarPlayerLifecycleState]
    health: CalendarInitialHealthState
    cp: GlobalCompetitionCheckpoint
    state: GlobalTourState
    evidence = None
    source = None


def _snapshot(document, run_id, branch_id):
    """The World adapter supplies one complete independent document, no patch or merge."""
    if (
        document.children
        or not document.entities
        or any(not entity.valid or entity.references for entity in document.entities)
    ):
        raise ValueError("Creation requires a complete self-contained World")
    fingerprint = document.source_fingerprint
    version = AppliedPackageVersion(
        package_type=document.package_type,
        package_id=document.package_id,
        source_version=document.source_version,
        source_fingerprint=fingerprint,
        parent_source_fingerprint=document.parent_source_fingerprint,
        document_explicit_scope=document.explicit_scope,
        provenance=document.provenance,
        applied_entity_ids=tuple(sorted(e.source_entity_id for e in document.entities)),
    )
    return RunPackageState(
        run_id=run_id,
        branch_id=branch_id,
        package_versions=(version,),
        entities=tuple(
            package_entity_snapshot(document, entity, fingerprint, i)
            for i, entity in enumerate(document.entities, 1)
        ),
    )


def _identities(name, clock, setup, source):
    # Identical requests reproduce the same Run, independently of destination path.
    key = canonical_hash(
        {
            "schema": NATIVE_SCHEMA,
            "display_name": name,
            "calendar": clock.to_metadata(),
            "command": setup.model_dump(mode="json"),
            "world": source,
        }
    )
    return tuple(f"{kind}-{key[:32]}" for kind in ("run", "branch", "saved-revision"))


def _prepare(name, clock, generation):
    name = normalize_run_display_name(name)
    adapter = WorldPackageRunAdapter(WorldPackageRegistryService())
    document = adapter.build_document(generation.world_package_id)
    setup = NativeSetup(generation=generation)
    run, branch, head = _identities(name, clock, setup, document.source_fingerprint)
    packages = _snapshot(document, run, branch)
    pool = RunCalendarInitialPoolPreviewService.preview_snapshot(adapter, packages, clock, generation)
    world = CalendarInitialWorldAdoptionService.build_population(run, branch, setup, pool)
    life = derive_calendar_bootstrap_lifecycle(world)
    health = CalendarInitialHealthService.fresh_state(world, life, setup)
    bootstrap = PlayerSportingBootstrapPolicy.model_validate(world.initial_turn_pro.sporting_bootstrap_policy)
    root = NativeSportingRoot(
        run_id=run,
        branch_id=branch,
        week=life.week,
        source_saved_head=head,
        source_initial_world_fingerprint=world.fingerprint,
        source_health_fingerprint=health.fingerprint,
        package_fingerprint=packages.fingerprint,
        bootstrap_policy=bootstrap,
        players=tuple(derive_bootstrap_record(p, bootstrap) for p in world.players),
    )
    state, cp = upgrade(initial_tour(clock, root, life, life.week), root, head)
    payload = initial_saved_revision_payload(
        run_id=run,
        display_name=name,
        run_status=WORKING_RUN_STATUS,
        timeline_start_season=clock.start_year,
        timeline_end_season=clock.start_year + clock.season_count - 1,
        branch_id=branch,
        branch_display_name=INITIAL_BRANCH_DISPLAY_NAME,
        branch_status="active",
        run_calendar_metadata=clock.to_metadata(),
    )
    payload["content"] = {
        key: {"state": value.model_dump(mode="json"), "fingerprint": value.fingerprint}
        for key, value in (("initial_world", world), ("run_package_state", packages))
    }
    origin = {
        "run_id": run,
        "branch_id": branch,
        "revision_id": head,
        "display_name": name,
        "calendar": clock.to_metadata(),
        "command": setup.model_dump(mode="json"),
        "package_fingerprint": packages.fingerprint,
        "population_fingerprint": world.fingerprint,
        "lifecycle_fingerprint": life.fingerprint,
        "health_fingerprint": health.fingerprint,
        "sporting_root_fingerprint": root.fingerprint,
        "tour_root_fingerprint": state.competition_root_tour.fingerprint,
        "checkpoint_fingerprint": cp.fingerprint,
        "opening_state_fingerprint": canonical_hash(state.model_dump(mode="json")),
    }
    return Opening(head, clock, payload, world, {0: life}, health, cp, state), origin


def validate_origin(rt):
    """Check the captured source and sporting owner without consulting the current registry."""
    origin = rt.summary["facts"]["native_creation"]
    chain = rt.store.authenticated_lineage(rt.run_id, rt.pointer_id)
    initial = chain[-1][2]
    if (
        initial["kind"] != NATIVE_CREATION
        or initial["change_summary"]["native_creation"] != origin
        or initial["top"] != rt.header["top"]
        or "migrated_from" in rt.summary["facts"]
    ):
        raise G2IntegrityError("Native opening differs from its authenticated root")
    root = rt.cp.competition_root
    packages = load_saved_run_package_state(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
    if not packages or len(packages.package_versions) != 1 or not rt.world:
        raise G2IntegrityError("Native creation requires one frozen World")
    setup = NativeSetup.model_validate(origin["command"])
    ids = _identities(
        origin["display_name"], rt.clock, setup, packages.package_versions[0].source_fingerprint
    )
    if (
        not isinstance(root, NativeSportingRoot)
        or ids != (rt.run_id, rt.branch_id, origin["revision_id"])
        or rt.header["payload_schema_version"] != NATIVE_SCHEMA
        or (origin["run_id"], origin["branch_id"]) != (rt.run_id, rt.branch_id)
        or root.source_saved_head != origin["revision_id"]
        or root.fingerprint != origin["sporting_root_fingerprint"]
        or rt.state.competition_root_tour.fingerprint != origin["tour_root_fingerprint"]
        or rt.state.competition_root_tour.checkpoint_fingerprint != origin["sporting_root_fingerprint"]
        or rt.state.competition_root_saved_head != origin["revision_id"]
        or root.week.ordinal != 0
        or root.week.calendar != rt.clock
        or origin["calendar"] != rt.clock.to_metadata()
        or origin["package_fingerprint"] != packages.fingerprint
        or root.package_fingerprint != packages.fingerprint
        or origin["population_fingerprint"] != rt.world.fingerprint
        or root.source_initial_world_fingerprint != rt.world.fingerprint
        or origin["health_fingerprint"] != root.source_health_fingerprint
        or origin["lifecycle_fingerprint"] != rt.state.competition_root_tour.lifecycle_fingerprint
        or rt.payload["run"]["run_id"] != rt.run_id
        or rt.payload["run"]["viewer_branch_id"] != rt.branch_id
        or rt.payload["branch"]["branch_id"] != rt.branch_id
        or rt.payload["run"]["display_name"] != origin["display_name"]
        or not rt.world.lifecycle_policy.requires_turn_pro
        or setup.generation.seed != rt.world.bootstrap_seed
        or setup.lifecycle_policy != rt.world.lifecycle_policy
        or setup.fingerprint(rt.run_id, rt.branch_id) != rt.world.adoption_request_fingerprint
        or setup.generation.target_pool_size != len(rt.world.players)
        or setup.generation.world_package_id != rt.world.world_package_id
    ):
        raise G2IntegrityError("Native creation source mismatch")
    if rt.header["kind"] == NATIVE_CREATION:
        _check_opening(rt, root, origin)


def _check_opening(rt, root, origin):
    if (
        rt.cp.events
        or rt.state.receipts
        or rt.state.transitions
        or rt.state.editions
        or len(rt.lifecycle) != 1
        or len(rt._saved_health) != 1
        or rt.cp.week != root.week
        or rt.state.week != root.week
        or rt.head_id != origin["revision_id"]
        or rt.cp_fp != origin["checkpoint_fingerprint"]
        or canonical_hash(rt.state.model_dump(mode="json")) != origin["opening_state_fingerprint"]
        or rt.lifecycle[0].fingerprint != origin["lifecycle_fingerprint"]
        or rt.health.request_fingerprint != rt.world.adoption_request_fingerprint
        or rt.health.source_initial_world_fingerprint != rt.world.fingerprint
        or rt.state.lifecycle_fingerprint != rt.lifecycle[0].fingerprint
        or rt.health.fingerprint != origin["health_fingerprint"]
    ):
        raise G2IntegrityError("Native creation does not reproduce its reviewed opening")


def _require_unused_destination(target):
    # A surviving journal or WAL belongs to another database, even if its main file is absent.
    for suffix in ("", "-journal", "-wal", "-shm"):
        path = target.with_name(target.name + suffix)
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)


def create(
    target: Path,
    *,
    name: str,
    clock: RunCalendar,
    generation: RunCalendarInitialPoolPreviewRequest,
    confirmation: str | None = None,
):
    """Preview without I/O to the destination, or atomically publish exactly the reviewed opening."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, write_initial_root

    target = target.absolute()
    _require_unused_destination(target)
    opening, origin = _prepare(name, clock, generation)
    review = canonical_hash(origin)
    if confirmation is None:
        return {**origin, "preview_fingerprint": review, "preview_only": True}
    if confirmation != review:
        raise ValueError("Creation inputs changed. Review the current opening again.")
    run, branch = origin["run_id"], origin["branch_id"]
    facts = {
        "initial_ranking_ordinal": 0,
        "root_prefix_verified": True,
        "root_counts": {"receipts": 0, "transitions": 0, "rankings": 1},
        "native_creation": origin,
    }
    with TemporaryDirectory(dir=target.parent, prefix=".gen2-create-") as folder:
        path = Path(folder) / "new.sqlite"
        with closing(L5Store(path, create=True, run_id=run)) as store:
            with closing(L5Runtime(store, run, branch)) as rt:
                written = write_initial_root(
                    opening,
                    rt,
                    run,
                    branch,
                    facts,
                    kind=NATIVE_CREATION,
                    change={"native_creation": origin},
                    payload_schema=NATIVE_SCHEMA,
                )
        with closing(L5Store(path, run_id=run)) as store:
            with closing(L5Runtime.open(store, run, branch)) as rt:
                if rt.pending or rt.head_id != opening.head_id or rt.head_root != written["root"]:
                    raise G2IntegrityError("Creation produced an unexpected Saved head")
                audit_checkpoint(store, run, rt.head_id, rt.head_root)
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise G2IntegrityError("Invalid SQLite file")
        _require_unused_destination(target)
        os.link(path, target)
    return {**origin, "root": written["root"], "preview_fingerprint": review, "preview_only": False}
