"""Generate the v87 population projection from an authenticated owned PackageState."""

import platform

from beta_engine.application.calendar_initial_world import (
    derive_calendar_bootstrap_lifecycle,
)
from beta_engine.application.calendar_initial_world_adoption_service import (
    CalendarInitialWorldReviewRequest,
)
from beta_engine.application.fax_opening_population_candidate import (
    FAX_OPENING_LIFECYCLE,
    build_reviewed_fax_opening_population,
)
from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
    RunCalendarInitialPoolPreviewService,
)
from beta_engine.application.saved_initial_world_component import (
    INITIAL_WORLD_COMPONENT_KEY,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.turn_pro_model import default_turn_pro_model_policy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.run_revisions import canonical_json
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError

_PLAYER_LIFECYCLE_COMPONENT = "player_lifecycle"
_GENERATION_COMMAND = "generate_reviewed_fax_v87_population.v1"
_TURN_PRO_V87 = "d26158784871ee34eee24cbdb892c141bf5901363b472c64c9be9557e6a83871"
_FAX_LIFECYCLE_V1 = "9d250e8db31eb3fd6c8abc3071ee7b77bc9700dcd8ff66d21d869541fcf820f1"


def python_runtime():
    return {
        "implementation": platform.python_implementation(),
        "version": platform.python_version(),
    }


def build_initial_population(
    origin, parent, packages, source_request, *, recorded_runtime
):
    """Derive exact initial components, with no mutable registry, ORM or sporting runtime."""
    if recorded_runtime != python_runtime():
        raise G2IntegrityError(
            "Native FAX v87 population requires its recorded Python runtime"
        )
    if (
        default_turn_pro_model_policy().fingerprint != _TURN_PRO_V87
        or canonical_hash(FAX_OPENING_LIFECYCLE.model_dump(mode="json"))
        != _FAX_LIFECYCLE_V1
    ):
        raise G2IntegrityError(
            "Native FAX v87 population policy differs from its pinned recipe"
        )
    run_id, branch_id = origin["run_id"], origin["branch_id"]
    calendar = RunCalendar.from_metadata(origin["time_frame"])
    if (packages.run_id, packages.branch_id) != (run_id, branch_id):
        raise G2IntegrityError("Native FAX generation has a foreign Package owner")

    review = CalendarInitialWorldReviewRequest(
        command_id="fax-v87-"
        + canonical_hash(
            {
                "command": _GENERATION_COMMAND,
                "run_id": run_id,
                "branch_id": branch_id,
                "package_revision_id": parent[0],
                "package_root": parent[1],
            }
        )[:32],
        expected_saved_head=parent[0],
        expected_draft_version=0,
        expected_package_fingerprint=packages.fingerprint,
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id=source_request.world_package_id,
            seed=source_request.seed,
            target_pool_size=source_request.target_pool_size,
        ),
        lifecycle_policy=FAX_OPENING_LIFECYCLE,
        audit_label="Experimental native FAX setup",
        audit_reason="Derive the reviewed v87 opening population before prestart operations",
    )
    pool = RunCalendarInitialPoolPreviewService.preview_snapshot(
        WorldPackageRunAdapter,
        packages,
        calendar,
        review.generation,
        saved_revision_id=parent[0],
    )
    if pool.python_runtime != recorded_runtime["version"]:
        raise G2IntegrityError("Native FAX pool has another Python runtime")
    world = build_reviewed_fax_opening_population(
        run_id,
        branch_id,
        review,
        pool,
        history_branch_id=branch_id,
    )
    lifecycle = derive_calendar_bootstrap_lifecycle(world)
    if (
        world.initial_turn_pro is None
        or world.initial_turn_pro.model.fingerprint != _TURN_PRO_V87
        or world.initial_turn_pro.history_branch_id != branch_id
        or len(world.players) != source_request.target_pool_size
        or (lifecycle.run_id, lifecycle.branch_id) != (run_id, branch_id)
        or lifecycle.source_initial_world_fingerprint != world.fingerprint
        or lifecycle.week.calendar != calendar
        or lifecycle.week.ordinal != 0
    ):
        raise G2IntegrityError(
            "Native FAX v87 population has unmatched lifecycle authority"
        )

    life_states = [lifecycle.model_dump(mode="json")]
    return {
        INITIAL_WORLD_COMPONENT_KEY: {
            "fingerprint": world.fingerprint,
            "state": world.model_dump(mode="json"),
        },
        _PLAYER_LIFECYCLE_COMPONENT: {
            "fingerprint": digest_text(canonical_json(life_states)),
            "states": life_states,
        },
    }, {
        "command": _GENERATION_COMMAND,
        "run_id": run_id,
        "branch_id": branch_id,
        "expected_parent": list(parent),
        "python_runtime": recorded_runtime,
        "generation_review": review.model_dump(mode="json"),
        "pool_preview_fingerprint": pool.preview_fingerprint,
        "turn_pro_policy_fingerprint": _TURN_PRO_V87,
    }
