"""Machine-readable pre-alpha FAX release-test input profile.

This service does not simulate or mutate a Run. It verifies the decided Master v72
minimum shape required before the long 50-season acceptance command is meaningful.
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field
from sqlalchemy import select, text

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    fax_reference_point_blocker,
)
from beta_engine.application.pre_alpha_fax_reference_finals import (
    FINALS_ID,
    FINALS_KEY,
    FINALS_NATIVE_BLOCKER,
    FaxReferenceFinalsPlan,
)
from beta_engine.application.pre_alpha_fax_reference_opening import (
    OPENING_BLOCKER,
    OPENING_DETAIL,
    opening_plan_for,
)
from beta_engine.application.pre_alpha_fax_reference_source import (
    FAX_ACCEPTANCE_FIRST_SEASON,
    FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS,
    FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS,
)
from beta_engine.application.run_calendar_read_authority import (
    resolve_saved_run_calendar,
)
from beta_engine.infrastructure.db.initial_world_state import (
    get_initial_world,
    load_saved_initial_world,
)
from beta_engine.infrastructure.db.models import (
    BranchSavedRevisionModel,
    BranchWorkingDraftModel,
    RunBranchModel,
    RunContainerModel,
)
from beta_engine.infrastructure.db.run_package_state import (
    get_run_package_state,
    load_saved_run_package_state,
)

FAX_ACCEPTANCE_START_SEASON = 2000
FAX_ACCEPTANCE_END_SEASON = 2049
FAX_ACCEPTANCE_SEASON_COUNT = 50


class PreAlphaFaxAcceptanceIssue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    severity: Literal["error", "info"]
    code: str = Field(min_length=1, max_length=96)
    message: str = Field(min_length=1, max_length=500)


class PreAlphaFaxAcceptanceProfile(BaseModel):
    """Read-only release-gate input evidence for one editable Run/Branch."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["pre_alpha_fax_acceptance_profile.v1"] = (
        "pre_alpha_fax_acceptance_profile.v1"
    )
    run_id: str
    branch_id: str
    ready_for_long_acceptance: bool
    editable_run: bool
    active_branch: bool

    timeline_start_season: int
    timeline_end_season: int
    timeline_season_count: int
    required_timeline_start_season: int = FAX_ACCEPTANCE_START_SEASON
    required_timeline_end_season: int = FAX_ACCEPTANCE_END_SEASON
    required_timeline_season_count: int = FAX_ACCEPTANCE_SEASON_COUNT

    initial_world_ready: bool
    initial_world_fingerprint: str | None = None
    initial_player_count: int = 0
    required_min_initial_players: int = FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS
    initial_world_package_id: str | None = None

    calendar_ready: bool
    calendar_package_id: str
    calendar_state_fingerprint: str | None = None
    calendar_fingerprint: str | None = None
    calendar_event_count: int = 0
    world_tour_edition_count: int = 0
    required_world_tour_edition_count: int = FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS
    lower_tour_edition_count: int = 0

    issues: tuple[PreAlphaFaxAcceptanceIssue, ...]

    @property
    def fingerprint(self) -> str:
        payload = self.model_dump(mode="json", exclude={"profile_fingerprint"})
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    @computed_field
    @property
    def profile_fingerprint(self) -> str:
        return self.fingerprint


def _saved_inputs_match(session, *, run_id, branch_id, world, package_state):
    # Authenticate the ORIGINAL entire Saved payload/hash and its Run clock via
    # the existing authority. No reconstructed hash or trusted client token.
    resolve_saved_run_calendar(session, run_id=run_id, branch_id=branch_id)
    branch = session.get(RunBranchModel, branch_id)
    head = session.get(BranchSavedRevisionModel, branch.saved_head_revision_id)
    if head is None:
        return False
    payload = json.loads(head.payload_json)
    if not isinstance(payload.get("content"), dict):
        raise ValueError("Saved acceptance inputs require an object content component")  # noqa: TRY004 - persisted corruption uses the API ValueError contract
    saved_world = load_saved_initial_world(payload, run_id=run_id, branch_id=head.branch_id)
    saved_packages = load_saved_run_package_state(payload, run_id=run_id, branch_id=head.branch_id)
    return saved_world == world and saved_packages == package_state


def _finals_issue(package_state, package_id, events):
    plans = [
        version.provenance[FINALS_KEY] for version in package_state.package_versions
        if version.package_id == package_id and FINALS_KEY in version.provenance
    ]
    if not plans and not any(
        e.event_id == FINALS_ID or FINALS_KEY in e.event_level_overrides
        for e in events if e.tour_level == "WORLD_TOUR"
    ):
        return None
    try:
        if not plans:
            raise ValueError("Missing Calendar provenance for the test Finals")
        plan = FaxReferenceFinalsPlan.model_validate(plans[-1])
        plan.validate_calendar(events)
    except ValueError:
        return PreAlphaFaxAcceptanceIssue(
            severity="error", code="FAX_FINALS_PLAN_INVALID",
            message="Review the Finals field, source Editions and awards against the copied Calendar plan.",
        )
    return PreAlphaFaxAcceptanceIssue(
        severity="info", code="FAX_FINALS_PLANNED",
        message=(
            f"{plan.finals_event_id} is scheduled in W{plan.play_week} for {plan.capacity} players. "
            f"Race Best {plan.race_best_n} requires the W{plan.cutoff_week} publication. "
            "Calendar inputs alone do not establish qualification or results."
        ),
    )


class PreAlphaFaxAcceptanceProfileService:
    """Inspect only canonical Run-owned state; never use live source registries."""

    def __init__(self, session_factory):
        self._session_factory = session_factory

    def inspect(self, *, run_id: str, branch_id: str) -> PreAlphaFaxAcceptanceProfile:
        issues: list[PreAlphaFaxAcceptanceIssue] = []
        package_id = CalendarPackageRunAdapter.package_id_for_season(
            FAX_ACCEPTANCE_FIRST_SEASON
        )

        with self._session_factory() as session:
            # SQLite SELECT alone does not establish a repeatable read snapshot.
            session.execute(text("BEGIN"))
            run = session.get(RunContainerModel, run_id)
            branch = session.get(RunBranchModel, branch_id)
            if run is None:
                raise KeyError(f"Run {run_id!r} was not found")
            if branch is None or branch.run_id != run_id:
                raise KeyError(
                    f"Branch {branch_id!r} was not found in Run {run_id!r}"
                )

            if branch.read_only:
                issues.append(PreAlphaFaxAcceptanceIssue(
                    severity="error", code="FAX_ACCEPTANCE_BRANCH_READ_ONLY",
                    message="The release-test Branch must be writable.",
                ))
            draft = session.scalar(select(BranchWorkingDraftModel).where(
                BranchWorkingDraftModel.branch_id == branch_id,
            ))
            if (
                not branch.saved_head_revision_id or draft is None
                or draft.run_id != run_id or draft.status != "clean"
                or draft.change_count != 0
                or draft.base_revision_id != branch.saved_head_revision_id
            ):
                issues.append(PreAlphaFaxAcceptanceIssue(
                    severity="error", code="FAX_ACCEPTANCE_SAVED_DRAFT_REQUIRED",
                    message="Save a clean Working Draft based on this Branch's Saved HEAD before acceptance.",
                ))

            editable_run = not bool(run.read_only)
            active_branch = branch.status == "active"
            if not editable_run:
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_RUN_READ_ONLY",
                        message="The release-test copy must be an editable Run.",
                    )
                )
            if not active_branch:
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_BRANCH_INACTIVE",
                        message="The release-test Branch must be active.",
                    )
                )

            timeline_start = int(run.timeline_start_season)
            timeline_end = int(run.timeline_end_season)
            timeline_count = timeline_end - timeline_start + 1
            if (
                timeline_start != FAX_ACCEPTANCE_START_SEASON
                or timeline_end != FAX_ACCEPTANCE_END_SEASON
                or timeline_count != FAX_ACCEPTANCE_SEASON_COUNT
            ):
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_TIMELINE_INVALID",
                        message=(
                            "The release-test Run must cover the canonical 50-season "
                            "timeline 2000/01–2049/50."
                        ),
                    )
                )

            world = get_initial_world(
                session, run_id=run_id, branch_id=branch_id
            )
            initial_count = len(world.players) if world is not None else 0
            if world is None:
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_INITIAL_WORLD_MISSING",
                        message="Adopt and save a Run-owned Initial World before the long acceptance.",
                    )
                )
            elif initial_count < FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS:
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_INITIAL_PLAYER_COUNT_LOW",
                        message=(
                            f"Initial World has {initial_count} active players; "
                            f"Master v72 requires at least {FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS}."
                        ),
                    )
                )

            package_state = get_run_package_state(
                session, run_id=run_id, branch_id=branch_id
            )
            if world is not None and package_state is not None and not _saved_inputs_match(
                session, run_id=run_id, branch_id=branch_id,
                world=world, package_state=package_state,
            ):
                issues.append(PreAlphaFaxAcceptanceIssue(
                    severity="error", code="FAX_ACCEPTANCE_INPUTS_NOT_SAVED",
                    message="Live Initial World or Package inputs differ from the authenticated Saved HEAD.",
                ))
            calendar = None
            if package_state is None:
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_CALENDAR_PACKAGE_MISSING",
                        message=(
                            f"Run has no applied {package_id} Calendar Package."
                        ),
                    )
                )
            else:
                try:
                    calendar = CalendarPackageRunAdapter.project_calendar(
                        package_state, package_id=package_id
                    )
                except ValueError as exc:
                    issues.append(
                        PreAlphaFaxAcceptanceIssue(
                            severity="error",
                            code="FAX_ACCEPTANCE_CALENDAR_PACKAGE_INVALID",
                            message=str(exc),
                        )
                    )

            if package_state is not None and opening_plan_for(package_state, package_id) is not None:
                issues.append(PreAlphaFaxAcceptanceIssue(
                    severity="error", code=OPENING_BLOCKER, message=OPENING_DETAIL,
                ))

            events = tuple(calendar.calendar.events) if calendar is not None else ()
            world_tour = tuple(
                event for event in events if event.tour_level == "WORLD_TOUR"
            )
            lower_tour = tuple(
                event for event in events if event.tour_level != "WORLD_TOUR"
            )
            if calendar is not None and len(world_tour) != FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS:
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_WORLD_TOUR_EDITION_COUNT",
                        message=(
                            f"First-season Calendar has {len(world_tour)} World Tour Editions; "
                            f"the reference release-test template requires "
                            f"{FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS}."
                        ),
                    )
                )

            incomplete_points = tuple(
                event for event in world_tour if fax_reference_point_blocker(event) is not None
            )
            if incomplete_points:
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="error",
                        code="FAX_ACCEPTANCE_RANKING_POINTS_INCOMPLETE",
                        message=(
                            f"{len(incomplete_points)} World Tour Editions have incomplete "
                            "ranking points tables; review the missing stages before "
                            "starting acceptance. Missing points are not zero awards."
                        ),
                    )
                )

            if calendar is not None:
                finals_issue = _finals_issue(package_state, package_id, calendar.calendar.events)
                if finals_issue is not None:
                    issues.append(finals_issue)
                    if finals_issue.code == "FAX_FINALS_PLANNED":
                        # The Saved feeder currently requires actual Q slots and v3/v12 inputs.
                        # NativeCanonicalRoundSchedule also requires a Q round. Keep this
                        # independent of the W1 gate until a Main-only bridge is verified.
                        issues.append(PreAlphaFaxAcceptanceIssue(
                            severity="error", code=FINALS_NATIVE_BLOCKER,
                            message=(
                                "The Saved FAX Q/Main path cannot adopt a Finals Draw without "
                                "Qualification. A frozen Race and Main-only execution are required."
                            ),
                        ))
                issues.append(
                    PreAlphaFaxAcceptanceIssue(
                        severity="info",
                        code="FAX_ACCEPTANCE_LOWER_TOURS_ABSTRACT",
                        message=(
                            f"{len(lower_tour)} non-World-Tour Editions are present; "
                            "Master v72 permits lower Tours to remain abstract in this release test."
                        ),
                    )
                )

            errors = tuple(issue for issue in issues if issue.severity == "error")
            return PreAlphaFaxAcceptanceProfile(
                run_id=run_id,
                branch_id=branch_id,
                ready_for_long_acceptance=not errors,
                editable_run=editable_run,
                active_branch=active_branch,
                timeline_start_season=timeline_start,
                timeline_end_season=timeline_end,
                timeline_season_count=timeline_count,
                initial_world_ready=world is not None,
                initial_world_fingerprint=(world.fingerprint if world is not None else None),
                initial_player_count=initial_count,
                initial_world_package_id=(world.world_package_id if world is not None else None),
                calendar_ready=calendar is not None,
                calendar_package_id=package_id,
                calendar_state_fingerprint=(
                    calendar.run_package_state_fingerprint
                    if calendar is not None
                    else None
                ),
                calendar_fingerprint=(
                    calendar.content_fingerprint if calendar is not None else None
                ),
                calendar_event_count=len(events),
                world_tour_edition_count=len(world_tour),
                lower_tour_edition_count=len(lower_tour),
                issues=tuple(issues),
            )
