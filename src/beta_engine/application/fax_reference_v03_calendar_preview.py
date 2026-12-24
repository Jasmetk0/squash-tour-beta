"""Read-only projection of the FAX v0.3 design into shared Calendar entities.

No runtime source registration, template creation, persistence, or simulation
is performed here. The incomplete design must never replace the 80-Edition
release acceptance calendar.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from beta_engine.application.calendar_package_run_adapter import (
    CALENDAR_SCOPE,
    calendar_package_entities,
)
from beta_engine.application.fax_reference_v03_entry_plan import (
    FAX_V03_DESIGN_FINGERPRINT,
    build_fax_v03_preseason_plan,
)
from beta_engine.application.season_calendar_service import SeasonCalendarService
from beta_engine.application.world_package_run_adapter import WORLD_COUNTRY_ENTITY_KIND
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.season_weeks import season_week_to_calendar_position
from beta_engine.domain.countries import Country
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageType,
    canonical_hash,
)
from beta_engine.domain.tournaments.models import (
    SeasonCalendar,
    SeasonCalendarEvent,
    SeasonCalendarMetadata,
    SeasonCalendarValidationIssue,
)
from beta_engine.world_packages import OFFICIAL_FAX_WORLD_ID

FAX_V03_PREVIEW_PACKAGE_ID = "fax-reference-v03-preview-2000-2001"
FAX_V03_BOUND_PREVIEW_PACKAGE_ID = "fax-reference-v03-preseason-preview-2000-2001"
FAX_V03_PREVIEW_SEASON = "2000/2001"
FAX_V03_PREVIEW_HOST = "GER"
_CATEGORY = {
    "B": "BRONZE",
    "S": "SILVER",
    "G": "GOLD",
    "P": "PLATINUM",
    "E": "EMERALD",
    "D": "DIAMOND",
    "WC": "WORLD_CHAMPIONSHIP",
}
_BLOCKERS = (
    ("fax_v03_preseason", "Previous-season announcement and entry lifecycle not materialized."),
    ("fax_v03_finals", "Finals group phase, exceptional outcomes and race qualification not integrated."),
    ("fax_v03_native_slots", "Exact design days not mapped to native competition slots."),
    ("fax_v03_template_policy", "Authoritative template, match format and replacement policy not bound."),
    ("fax_v03_geography", "Preview uses a synthetic common host; no edition geography assigned."),
)


@dataclass(slots=True)
class FaxReferenceV03CalendarPreview:
    calendar_validation_service: SeasonCalendarService

    def build_document(
        self,
        *,
        design: dict[str, Any],
        world: CanonicalPackageDocument,
        run_calendar: RunCalendar | None = None,
        target_season_index: int | None = None,
    ) -> CanonicalPackageDocument:
        design = deepcopy(design)
        if canonical_hash(design) != FAX_V03_DESIGN_FINGERPRINT:
            raise ValueError("Unreviewed FAX v0.3 design fingerprint")
        if world.package_type != PackageType.WORLD or world.package_id != OFFICIAL_FAX_WORLD_ID:
            raise ValueError("FAX v0.3 preview requires the official FAX World Package")
        host_entities = [
            entity for entity in world.entities
            if entity.source_entity_id == FAX_V03_PREVIEW_HOST
            and entity.entity_kind == WORLD_COUNTRY_ENTITY_KIND
            and entity.valid
        ]
        if len(host_entities) != 1:
            raise ValueError("FAX v0.3 preview requires a valid GER country entity")
        host = Country.model_validate(host_entities[0].payload)
        if host.code != FAX_V03_PREVIEW_HOST:
            raise ValueError("FAX v0.3 preview host identity mismatch")

        if (run_calendar is None) != (target_season_index is None):
            raise ValueError("Provide both the explicit Run calendar and target season")
        preseason = None
        entry_by_id = {}
        if run_calendar is not None:
            preseason = build_fax_v03_preseason_plan(
                design=design, calendar=run_calendar, target_season_index=target_season_index,
            )
            if run_calendar.label(target_season_index) != FAX_V03_PREVIEW_SEASON:
                raise ValueError("Run target season differs from the preview source season")
            entry_by_id = {item.event_id: item for item in preseason.ordinary}

        events = []
        for row in design["editions"]:
            first_day = min(row["qualification_round_days"] + row["main_round_days"])
            last_day = max(row["main_round_days"])
            first_week = (first_day - 1) // 7 + 1
            last_week = (last_day - 1) // 7 + 1
            position = season_week_to_calendar_position(
                season=FAX_V03_PREVIEW_SEASON,
                season_week=first_week,
                season_start_year_week=design["calendar"]["season_start_year_week"],
            )
            points = {
                **design["main_ranking_points"][row["main_points_profile"]],
                **design["qualification_ranking_points"][row["qualification_points_profile"]],
            }
            event = SeasonCalendarEvent(
                event_id=f"FAX-V03-{row['id']}",
                season=FAX_V03_PREVIEW_SEASON,
                season_week=first_week,
                calendar_year=position.calendar_year,
                year_week=position.year_week,
                # Reserved non-authoritative identity, not a registered template.
                template_id=(
                    f"FAX-V03-PREVIEW-{row['main_points_profile']}-"
                    f"{row['qualification_draw_size']}-{row['qualifier_spots']}"
                ),
                event_name=f"FAX {row['id']} (design preview)",
                category=_CATEGORY[row["category_code"]],
                tour_level="WORLD_TOUR",
                host_country=host.code,
                region=host.region,
                duration_in_season_weeks=last_week - first_week + 1,
                start_season_week=first_week,
                end_season_week=last_week,
                main_draw_size=row["main_draw_size"],
                qualification_draw_size=row["qualification_draw_size"],
                seeds_count=row["main_seeds"],
                qualifier_spots=row["qualifier_spots"],
                wild_cards=row["main_wild_cards"],
                byes=row["main_byes"],
                ranking_status="ranked",
                ranking_configuration_legacy=False,
                ranking_points_table=points,
                event_level_overrides={
                    "ranking_points_geometry": design["ranking"]["ordinary_points_geometry"],
                    "fax_v03_design_preview": row,
                    **({
                        "fax_v03_preseason_preview": entry_by_id[f"FAX-V03-{row['id']}"].preview_payload(),
                    } if preseason is not None else {}),
                },
                travel_group=host.travel_region or host.region,
            )
            if not event.points_table_complete:
                raise ValueError(f"Incomplete FAX v0.3 points: {event.event_id}")
            events.append(event)

        warnings, errors = self.calendar_validation_service.validate_calendar_events(events)
        if errors:
            raise ValueError(f"Invalid FAX v0.3 ordinary Calendar geometry: {errors}")
        errors.extend(
            SeasonCalendarValidationIssue(severity="error", code=code, message=message)
            for code, message in _BLOCKERS
        )
        build_fingerprint = canonical_hash({
            "design": FAX_V03_DESIGN_FINGERPRINT,
            "world": world.source_fingerprint,
            "events": [event.model_dump(mode="json") for event in events],
            **({"publication_plan": preseason.publication_preview()} if preseason is not None else {}),
        })
        for event in events:
            event.calendar_fingerprint = build_fingerprint
        calendar = SeasonCalendar(
            season=FAX_V03_PREVIEW_SEASON,
            events=events,
            metadata=SeasonCalendarMetadata(
                season=FAX_V03_PREVIEW_SEASON,
                season_start_calendar_year=2000,
                season_start_year_week=design["calendar"]["season_start_year_week"],
                total_season_weeks=design["calendar"]["weeks_per_season"],
                event_count=len(events),
                build_fingerprint=build_fingerprint,
                source_template_count=0,
                dry_run=True,
            ),
            validation_warnings=warnings,
            validation_errors=errors,
        )
        return CanonicalPackageDocument(
            package_type=PackageType.CALENDAR,
            package_id=FAX_V03_BOUND_PREVIEW_PACKAGE_ID if preseason is not None else FAX_V03_PREVIEW_PACKAGE_ID,
            source_version=1,
            provenance={
                "adapter": "fax_reference_v03_blocked_preview.v2" if preseason is not None else "fax_reference_v03_blocked_preview.v1",
                "preview_only": True,
                "source_season": FAX_V03_PREVIEW_SEASON,
                "design_fingerprint": FAX_V03_DESIGN_FINGERPRINT,
                "world_source_fingerprint": world.source_fingerprint,
                "synthetic_preview_host": host.code,
                "source_calendar_fingerprint": canonical_hash(calendar.model_dump(mode="json")),
                "calendar_plan": design["calendar"],
                "ranking_plan": design["ranking"],
                "unprojected_finals_plan": design["finals"],
                **({"publication_plan_preview": preseason.publication_preview()} if preseason is not None else {}),
            },
            explicit_scope=(CALENDAR_SCOPE,),
            entities=calendar_package_entities(calendar),
        )
