"""Review the copied FAX World/Calendar without importing the Run writer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_serializer, model_validator

from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    FaxReferencePointBlocker,
    fax_reference_point_blocker,
)
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.application.pre_alpha_fax_reference_opening import with_opening_plan
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.models import SeasonCalendarEvent

FAX_ACCEPTANCE_FIRST_SEASON = "2000/2001"
FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS = 1000
FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS = 80


class WorldDocumentSource(Protocol):
    def build_document(self, package_id: str) -> CanonicalPackageDocument: ...


class CalendarDocumentSource(Protocol):
    def build_document(
        self, season: str, *, source_version: int = 1,
        finals_plan: FaxReferenceFinalsPlan | None = None,
    ) -> CanonicalPackageDocument: ...


class PreAlphaFaxReferenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    display_name: str = Field(min_length=1, max_length=160)
    world_package_id: str = Field(min_length=1, max_length=128)
    season: Literal["2000/2001"] = FAX_ACCEPTANCE_FIRST_SEASON
    seed: int = 200001
    target_pool_size: int = Field(
        default=FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS,
        ge=FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS,
    )
    best_n: int = Field(default=15, ge=1)
    automatic_retirement_age: int = Field(default=46, ge=16, le=120)

    opening_plan: dict[str, JsonValue] | None = None
    finals_plan: FaxReferenceFinalsPlan | None = None
    opening_mode: Literal["native_v87.v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_serializer(mode="wrap")
    def serialize_request(self, handler):
        # Preserve existing unplanned Preview fingerprints and HTTP payloads.
        result = handler(self)
        if self.opening_plan is None:
            result.pop("opening_plan", None)
        if self.finals_plan is None:
            result.pop("finals_plan", None)
        return result

    @model_validator(mode="after")
    def validate_release_scale(self) -> PreAlphaFaxReferenceRequest:
        if self.opening_mode and (
            self.opening_plan is None or self.seed < 0 or self.seed >= 2**63
            or self.target_pool_size > 10000 or self.automatic_retirement_age != 46
            or self.best_n != 15
        ):
            raise ValueError("Native FAX opening requires the reviewed plan, native generation limits, retirement 46 and Best 15")
        if self.target_pool_size < FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS:
            raise ValueError(
                f"Copied-FAX release reference requires at least "
                f"{FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS} initial players"
            )
        return self


class PreAlphaFaxReferencePreview(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["pre_alpha_fax_reference_preview.v1"] = (
        "pre_alpha_fax_reference_preview.v1"
    )
    request: PreAlphaFaxReferenceRequest
    world_source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    calendar_source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    world_entity_count: int = Field(ge=0)
    calendar_event_count: int = Field(ge=0)
    world_tour_edition_count: int = Field(ge=0)
    lower_tour_edition_count: int = Field(ge=0)
    required_world_tour_edition_count: int = FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS
    incomplete_points_event_ids: tuple[str, ...] = ()
    point_blockers: tuple[FaxReferencePointBlocker, ...] = ()
    ready_to_materialize: bool

    @property
    def preview_fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


@dataclass(frozen=True, slots=True)
class PreparedFaxReferenceSources:
    """One exact captured World/Calendar pair and its review."""

    world: CanonicalPackageDocument
    calendar: CanonicalPackageDocument
    preview: PreAlphaFaxReferencePreview


class _PreAlphaFaxReferenceSourceReview:
    """Shared source review for stock materialization and source-only callers."""

    __slots__ = ()
    world_adapter: WorldDocumentSource
    calendar_adapter: CalendarDocumentSource

    def _documents(
        self, request: PreAlphaFaxReferenceRequest
    ) -> tuple[CanonicalPackageDocument, CanonicalPackageDocument]:
        world = self.world_adapter.build_document(request.world_package_id)
        if request.finals_plan is None:
            calendar = self.calendar_adapter.build_document(request.season)
        else:
            if world.package_id != "official_fax_world" or world.source_version != 1:
                raise ValueError("The test Finals plan requires the copied FAX V1 World")
            calendar = self.calendar_adapter.build_document(
                request.season, finals_plan=request.finals_plan,
            )
        return world, with_opening_plan(world, calendar, request.opening_plan)

    @staticmethod
    def _calendar_counts(
        document: CanonicalPackageDocument,
    ) -> tuple[int, int, int]:
        events = tuple(
            entity
            for entity in document.entities
            if entity.entity_kind == "calendar.event.v1"
        )
        world_tour = sum(
            1 for entity in events if entity.payload.get("tour_level") == "WORLD_TOUR"
        )
        return len(events), world_tour, len(events) - world_tour

    def preview(
        self, request: PreAlphaFaxReferenceRequest
    ) -> PreAlphaFaxReferencePreview:
        return self.prepared_sources(request).preview

    def prepared_sources(self, request: PreAlphaFaxReferenceRequest) -> PreparedFaxReferenceSources:
        world, calendar = self._documents(request)
        return PreparedFaxReferenceSources(
            world=world, calendar=calendar,
            preview=self._preview_from_documents(request, world, calendar),
        )

    @classmethod
    def _preview_from_documents(
        cls,
        request: PreAlphaFaxReferenceRequest,
        world: CanonicalPackageDocument,
        calendar: CanonicalPackageDocument,
    ) -> PreAlphaFaxReferencePreview:
        event_count, world_tour, lower = cls._calendar_counts(calendar)
        blockers = []
        for entity in calendar.entities:
            if entity.entity_kind != "calendar.event.v1" or entity.payload.get("tour_level") != "WORLD_TOUR":
                continue
            event = SeasonCalendarEvent.model_validate(entity.payload)
            if event.event_id != entity.source_entity_id:
                raise ValueError("Copied-FAX Calendar Edition identity differs from its source")
            blocker = fax_reference_point_blocker(event)
            if blocker is not None:
                blockers.append(blocker)
        blockers.sort(key=lambda item: (item.season_week, item.event_id))
        incomplete_points = tuple(sorted(item.event_id for item in blockers))
        return PreAlphaFaxReferencePreview(
            request=request,
            world_source_fingerprint=world.source_fingerprint,
            calendar_source_fingerprint=calendar.source_fingerprint,
            world_entity_count=len(world.entities),
            calendar_event_count=event_count,
            world_tour_edition_count=world_tour,
            lower_tour_edition_count=lower,
            incomplete_points_event_ids=incomplete_points,
            point_blockers=tuple(blockers),
            ready_to_materialize=(
                len(world.entities) > 0
                and world_tour == FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS
                and request.target_pool_size >= FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS
                and not incomplete_points
            ),
        )

@dataclass(slots=True)
class PreAlphaFaxReferenceSourcePreviewService(_PreAlphaFaxReferenceSourceReview):
    """Source gate only: no Run persistence, authority adoption or writer."""

    world_adapter: WorldDocumentSource
    calendar_adapter: CalendarDocumentSource
