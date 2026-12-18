"""Checked detached append of the reviewed FAX prestart Draw Package."""

import hashlib
import json
from dataclasses import dataclass

from beta_engine.application.calendar_initial_world import (
    CalendarInitialWorldState,
    derive_calendar_bootstrap_lifecycle,
)
from beta_engine.application.fax_opening_draw import DRAWS, build_draws
from beta_engine.application.fax_opening_history import CALENDAR, HISTORY
from beta_engine.application.saved_initial_world_component import (
    load_saved_initial_world,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    RunPackageState,
    canonical_hash,
)
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state

_PLAY_COMPONENTS = frozenset(
    {
        "calendar_tour_authority",
        "calendar_player_sporting_checkpoint",
        "player_health_state",
        "simulation_slot_match_state",
    }
)


@dataclass(frozen=True, slots=True)
class FaxPrestartDrawProposal:
    document: CanonicalPackageDocument
    packages: RunPackageState

    def package_component(self) -> dict:
        return {
            "fingerprint": self.packages.fingerprint,
            "state": self.packages.model_dump(mode="json"),
        }


def _verified_opening_lifecycle(payload, world):
    turn_pro = world.initial_turn_pro
    if (
        world.run_calendar != RunCalendar.fax_default()
        or world.lifecycle_policy.policy_id != "fax-opening-native.v1"
        or not world.lifecycle_policy.requires_turn_pro
        or turn_pro is None
        or turn_pro.history_branch_id != world.branch_id
    ):
        raise ValueError("Draw proposal needs the original reviewed FAX opening World")
    lifecycle = derive_calendar_bootstrap_lifecycle(world)
    rows = [lifecycle.model_dump(mode="json")]
    # Stock lifecycle capture uses default ASCII JSON and covers the row array.
    encoded = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    expected = {"fingerprint": hashlib.sha256(encoded).hexdigest(), "states": rows}
    if canonical_hash(payload["content"].get("player_lifecycle")) != canonical_hash(
        expected
    ):
        raise ValueError(
            "Draw proposal requires its exact sole Saved opening lifecycle"
        )
    return lifecycle


def propose_fax_prestart_draw(
    payload: dict,
    *,
    run_id: str,
    branch_id: str,
    expected_payload_fingerprint: str,
    expected_last_allocated_id: int,
) -> FaxPrestartDrawProposal:
    """Derive the exact append; caller authenticates the payload and allocator pin.

    The expected payload fingerprint binds this detached view, not an L5
    header or a Saved receipt. The high-water mark must come from the reviewed
    isolated setup, never be inferred from live entities of an ordinary Run.
    No Save, allocator reservation, or live Draw/Wild Card action is performed.
    """
    if canonical_hash(payload) != expected_payload_fingerprint:
        raise ValueError("Draw proposal source payload changed since review")
    scope = {"run_id": run_id, "branch_id": branch_id}
    packages = load_saved_run_package_state(payload, **scope)
    if packages is None:
        raise ValueError("Draw proposal requires exact Saved Packages")
    versions = packages.package_versions
    names = {version.package_id for version in versions}
    if DRAWS in names or any(e.source_package_id == DRAWS for e in packages.entities):
        raise ValueError("Draw Package already exists")
    if len(versions) != 3 or names != {"official_fax_world", CALENDAR, HISTORY}:
        raise ValueError(
            "Draw proposal requires only World, Calendar and reviewed History"
        )
    if any(payload["content"].get(key) is not None for key in _PLAY_COMPONENTS):
        raise ValueError(
            "Draw proposal cannot modify a started or prepared sporting Run"
        )
    entity_count = len(packages.entities)
    if (
        type(expected_last_allocated_id) is not int
        or expected_last_allocated_id != entity_count
        or any(
            row.run_local_id != index for index, row in enumerate(packages.entities, 1)
        )
    ):
        raise ValueError(
            "Draw proposal requires its exact gapless setup allocator high-water"
        )

    world = load_saved_initial_world(payload, **scope)
    if not isinstance(world, CalendarInitialWorldState):
        raise TypeError("Draw proposal requires a Saved Calendar InitialWorld")
    lifecycle = _verified_opening_lifecycle(payload, world)
    document = build_draws(payload, packages, world, lifecycle)
    if document.package_id != DRAWS or document.source_version != 1:
        raise ValueError("Draw proposal did not reproduce the reviewed Package")
    # Shared freezer validates complete self-contained records and rejects refs.
    append = snapshot_new_run_packages((document,), **scope, sort_versions=True)
    entities = packages.entities + tuple(
        row.model_copy(
            update={"run_local_id": expected_last_allocated_id + row.run_local_id}
        )
        for row in append.entities
    )
    updated = RunPackageState(
        **scope,
        package_versions=tuple(
            sorted(
                (*versions, *append.package_versions),
                key=lambda row: (row.package_id, row.source_version),
            )
        ),
        entities=entities,
    )
    return FaxPrestartDrawProposal(document, updated.model_copy(deep=True))
