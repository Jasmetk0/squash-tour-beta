"""Detached prestart History and timing proposal, never a Run write authority."""

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import Field, field_validator

from beta_engine.application.calendar_initial_world import (
    CalendarInitialWorldState,
    derive_calendar_bootstrap_lifecycle,
)
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    PreparedOpeningHistory,
    opening_events,
    prepare_opening_history,
    reviewed_plan,
)
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.application.pre_alpha_fax_reference_source import (
    PreAlphaFaxReferenceSourcePreviewService,
    PreparedFaxReferenceSources,
)
from beta_engine.application.prestart_entry_timing import (
    historical_entry_timing_payload,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.players.calendar_lifecycle import CalendarPlayerLifecycleState
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import RunPackageState

# The reviewed W1 plan's v1 clock remains exact even if stock defaults change.
_V1_OPENING_CLOCK = RunCalendar(61, 37, 2000, 50, schema_version="run_calendar.v1")


class FaxTimingReview(FrozenInput):
    command_id: str = Field(max_length=128)
    operator_label: str = Field(max_length=160)
    audit_reason: str = Field(max_length=1000)

    @field_validator("command_id", "operator_label", "audit_reason")
    @classmethod
    def require_review_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Historical timing review must not be blank")
        return value


@dataclass(frozen=True, slots=True)
class FaxPrestartHistoryProposal:
    history: PreparedOpeningHistory
    packages: RunPackageState


def _check_sources(sources, packages, world, life, clock):
    request = sources.preview.request
    if (
        request.opening_mode != "native_v87.v1"
        or request.finals_plan is not None
        or sources.calendar.package_id != CALENDAR
        or sources.world.package_id != request.world_package_id
        or not sources.preview.ready_to_materialize
        or PreAlphaFaxReferenceSourcePreviewService._preview_from_documents(
            request, sources.world, sources.calendar
        )
        != sources.preview
    ):
        raise ValueError(
            "Historical proposal requires the reviewed v87 World and Calendar"
        )
    source_snapshot = snapshot_new_run_packages(
        (sources.world, sources.calendar),
        packages.run_id,
        packages.branch_id,
        sort_versions=True,
    )
    if (
        packages != source_snapshot
        or packages.fingerprint != source_snapshot.fingerprint
        or not request.opening_plan
        or opening_plan_for(packages, CALENDAR) != request.opening_plan
    ):
        raise ValueError(
            "Historical proposal requires the exact installed two-Package snapshot"
        )

    owner = (packages.run_id, packages.branch_id)
    if (
        (world.run_id, world.branch_id) != owner
        or (life.run_id, life.branch_id) != owner
        or clock != _V1_OPENING_CLOCK
        or world.run_calendar != clock
        or life.week.calendar != clock
        or world.season != request.season
        or world.bootstrap_seed != request.seed
        or len(world.players) != request.target_pool_size
        or world.world_package_id != request.world_package_id
        or world.lifecycle_policy.automatic_retirement_age
        != request.automatic_retirement_age
        or world.lifecycle_policy.policy_id != "fax-opening-native.v1"
        or not world.lifecycle_policy.requires_turn_pro
        or world.initial_turn_pro is None
        or world.initial_turn_pro.history_branch_id != packages.branch_id
        or derive_calendar_bootstrap_lifecycle(world) != life
    ):
        raise ValueError(
            "Historical proposal requires the exact reviewed v87 opening lifecycle"
        )
    source = {"package_id": request.world_package_id}
    if (
        WorldPackageRunAdapter.project_countries(packages, **source).content_fingerprint
        != world.world_country_content_fingerprint
        or WorldPackageRunAdapter.project_generation(
            packages, **source
        ).content_fingerprint
        != world.world_generation_content_fingerprint
    ):
        raise ValueError(
            "Historical proposal InitialWorld differs from the installed World"
        )


def propose_fax_prestart_history(
    *,
    sources: PreparedFaxReferenceSources,
    installed: RunPackageState,
    world: CalendarInitialWorldState,
    lifecycle: CalendarPlayerLifecycleState,
    clock: RunCalendar,
    tuning: EntryTuningConfig,
    timing_reviews: Mapping[str, FaxTimingReview],
    following=None,
) -> FaxPrestartHistoryProposal:
    """Derive the stock History and timing edits from already authenticated inputs.

    This does not reserve IDs, sign a Saved revision, mint receipts or permit
    activating a Tour. The caller must own the verified source and write CAS.
    """
    _check_sources(sources, installed, world, lifecycle, clock)
    following = reviewed_plan(following) if following else None
    opening = tuple(opening_events(installed, lifecycle.week, following=following))
    reviews = dict(timing_reviews)
    if set(reviews) != {event.event_id for event, _, _ in opening} or len(
        {review.command_id for review in reviews.values()}
    ) != len(reviews):
        raise ValueError("Historical proposal needs one distinct review per Edition")
    prepared = prepare_opening_history(
        world, lifecycle, installed, tuning, following=following
    )
    if prepared.timings != tuple(
        (event.event_id, timing) for event, _, timing in opening
    ):
        raise ValueError(
            "Historical proposal timing order differs from reviewed Editions"
        )
    state = snapshot_new_run_packages(
        (sources.world, sources.calendar, prepared.document),
        installed.run_id,
        installed.branch_id,
        sort_versions=True,
    )
    for event, entity, timing in opening:
        play = RunWeekPosition(
            calendar=clock, season_index=0, week=event.start_season_week
        )
        payload, binding = historical_entry_timing_payload(
            state, entity, play, timing, **reviews[event.event_id].model_dump()
        )
        if binding.publication != prepared.publications[event.event_id]:
            raise ValueError("Historical binding differs from the proposed publication")
        state = state.model_copy(
            update={
                "entities": tuple(
                    row.model_copy(update={"payload": payload, "provenance": "manual"})
                    if row.run_local_id == entity.run_local_id
                    else row
                    for row in state.entities
                )
            }
        )
    return FaxPrestartHistoryProposal(
        history=prepared, packages=state.model_copy(deep=True)
    )
