"""Owner-reviewed dates for the disposable FAX opening pair, never sporting evidence."""

from copy import deepcopy

from beta_engine.application.calendar_package_run_adapter import (
    CALENDAR_EVENT_ENTITY_KIND,
    CalendarPackageRunAdapter,
    RunCalendarProjection,
)
from beta_engine.application.pre_alpha_fax_reference_finals import guard_finals_bootstrap
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageType,
    RunPackageState,
    canonical_hash,
)

# Canonical JSON digest of tests/support/fax_reference_opening_v1.json.
# A changed plan requires a separately approved version, even if dates are plausible.
OPENING_V1 = "a1ebbba477f368c3ee789dae896f1f02ff27e640fd244aa49ffe77dc5fe7cd18"
OPENING_KEY = "fax_reference_opening"
OPENING_BLOCKER = "FAX_PRESTART_EVIDENCE_REQUIRED"
OPENING_DETAIL = (
    "The copied FAX W1 pair requires the YW29 announcement, the YW31 ranking "
    "and Turn Pro before application or wild card. The W1 publication (YW37) "
    "cannot establish that history."
)


def _require_approved_plan(plan: object) -> None:
    if canonical_hash(plan) != OPENING_V1:
        raise ValueError("Expected the exact owner-reviewed FAX opening plan v1")


def _opening_shape(document: CanonicalPackageDocument) -> dict:
    opening = {}
    for entity in document.entities:
        if entity.entity_kind != CALENDAR_EVENT_ENTITY_KIND:
            continue
        row = entity.payload
        if row.get("tour_level") != "WORLD_TOUR" or row.get("start_season_week") != 1:
            continue
        opening[entity.source_entity_id] = (
            row["season"], row["calendar_year"], row["year_week"],
            row["season_week"], row["end_season_week"],
            row["category"], row["main_draw_size"], row["qualification_draw_size"],
            row["qualifier_spots"], row["ranking_status"],
        )
    return opening


def _require_test_packages(world, calendar, plan):
    error = "The opening plan is restricted to the copied FAX V1 test Calendar"
    if (world.package_type, world.package_id, world.source_version) != (
        PackageType.WORLD, "official_fax_world", 1,
    ):
        raise ValueError(error)
    calendar_id = CalendarPackageRunAdapter.package_id_for_season(plan["season"])
    if (calendar.package_type, calendar.package_id, calendar.source_version) != (
        PackageType.CALENDAR, calendar_id, 1,
    ):
        raise ValueError(error)
    if calendar.provenance.get("non_canonical_release_fixture") is not True:
        raise ValueError(error)


def _require_opening_pair(calendar, plan):
    gold, platinum = plan["edition_ids"]
    play = (plan["season"], plan["calendar_year"], plan["play_year_week"], 1, 1)
    if _opening_shape(calendar) != {
        gold: (*play, "GOLD", 24, 16, 4, "ranked"),
        platinum: (*play, "PLATINUM", 32, 24, 4, "ranked"),
    }:
        raise ValueError("The approved FAX opening pair differs from the copied W1 Editions")


def with_opening_plan(
    world: CanonicalPackageDocument, calendar: CanonicalPackageDocument, plan: dict | None,
) -> CanonicalPackageDocument:
    """Bind the plan to the captured document before Preview or any materialization write."""
    if OPENING_KEY in calendar.provenance:
        raise ValueError("The source Calendar already carries a FAX opening plan")
    if plan is None:
        return calendar
    plan = deepcopy(plan)
    _require_approved_plan(plan)
    _require_test_packages(world, calendar, plan)
    _require_opening_pair(calendar, plan)
    return calendar.model_copy(update={
        "provenance": {**calendar.provenance, OPENING_KEY: plan},
    })


def opening_plan_for(state: RunPackageState, package_id: str) -> dict | None:
    """Keep the original restriction through later edits of this Calendar."""
    for version in state.package_versions:
        if version.package_id == package_id and OPENING_KEY in version.provenance:
            plan = version.provenance[OPENING_KEY]
            _require_approved_plan(plan)
            return plan
    return None


def guard_current_week_bootstrap(
    state: RunPackageState, package_id: str, projection: RunCalendarProjection, week: RankingWeek,
) -> None:
    """A current-week bulk operation cannot authenticate pre-start history."""
    guard_finals_bootstrap(projection.calendar.events, week)
    plan = opening_plan_for(state, package_id)
    if plan is None:
        return
    if week.week == 1 or any(
        event.season_week == week.week and event.event_id in plan["edition_ids"]
        for event in projection.calendar.events
    ):
        raise ValueError(f"{OPENING_BLOCKER}: {OPENING_DETAIL}")
