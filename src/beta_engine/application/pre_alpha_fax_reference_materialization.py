"""Reviewed materialization of a disposable copied-FAX pre-alpha reference Run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_serializer, model_validator

from beta_engine.application.fax_opening_population import (
    FaxOpeningPopulation, OpeningDocuments, prepare_opening_population,
)
from beta_engine.application.initial_official_ranking_publication import (
    InitialOfficialRankingPublicationService,
)
from beta_engine.application.initial_world import derive_initial_ranking_inputs
from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    FaxReferencePointBlocker,
    fax_reference_point_blocker,
)
from beta_engine.application.pre_alpha_fax_acceptance_profile import (
    FAX_ACCEPTANCE_FIRST_SEASON,
    FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS,
    FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS,
    PreAlphaFaxAcceptanceProfile,
    PreAlphaFaxAcceptanceProfileService,
)
from beta_engine.application.pre_alpha_fax_reference_finals import (
    FINALS_NATIVE_BLOCKER,
    FaxReferenceFinalsPlan,
)
from beta_engine.application.pre_alpha_fax_reference_opening import (
    OPENING_BLOCKER,
    with_opening_plan,
)
from beta_engine.application.ranking_bootstrap_command import RankingBootstrapCommand
from beta_engine.application.run_container_creation_service import (
    RunContainerCreationService,
)
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.application.run_world_initial_pool_preview_service import (
    RunWorldInitialPoolPreviewRequest,
)
from beta_engine.application.run_world_initial_world_service import (
    RunWorldInitialWorldAdoptionRequest,
    RunWorldInitialWorldService,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.domain.rankings.command_audit import RankingCommandAudit
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.models import SeasonCalendarEvent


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


class PreAlphaFaxReferenceMaterializeCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    request: PreAlphaFaxReferenceRequest
    expected_preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class PreAlphaFaxReferenceMaterializationResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["pre_alpha_fax_reference_materialization.v1"] = (
        "pre_alpha_fax_reference_materialization.v1"
    )
    run_id: str
    branch_id: str
    saved_revision_id: str
    world_source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    calendar_source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    initial_world_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    initial_ranking_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    authoritative_world_initialized: bool
    acceptance_profile: PreAlphaFaxAcceptanceProfile


@dataclass(slots=True)
class PreAlphaFaxReferenceMaterializationService:
    """Compose existing production boundaries into one reviewed disposable Run bootstrap.

    The source World/Calendar remain immutable inputs. The new Product Run is editable
    and owns copied Package snapshots plus an independently generated InitialWorld.
    Each component is saved through the ordinary Working Draft boundary.
    """

    repository: object
    id_factory: object
    world_adapter: WorldPackageRunAdapter
    calendar_adapter: CalendarDocumentSource
    initial_world_service: RunWorldInitialWorldService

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
        world, calendar = self._documents(request)
        return self._preview_from_documents(request, world, calendar)

    def _preview_from_documents(
        self,
        request: PreAlphaFaxReferenceRequest,
        world: CanonicalPackageDocument,
        calendar: CanonicalPackageDocument,
    ) -> PreAlphaFaxReferencePreview:
        event_count, world_tour, lower = self._calendar_counts(calendar)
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

    def materialize(
        self, command: PreAlphaFaxReferenceMaterializeCommand
    ) -> PreAlphaFaxReferenceMaterializationResult | FaxOpeningPopulation:
        # Review and install the SAME captured documents. Re-reading a live source
        # after creating the Run could otherwise install unreviewed changed bytes.
        world_document, calendar_document = self._documents(command.request)
        preview = self._preview_from_documents(
            command.request, world_document, calendar_document
        )
        if preview.preview_fingerprint != command.expected_preview_fingerprint:
            raise ValueError("Copied-FAX reference preview changed since review")
        if not preview.ready_to_materialize:
            raise ValueError(
                "Copied-FAX source is not ready: the reviewed World Package must be "
                "non-empty and the calendar must contain exactly "
                f"{FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS} World Tour Editions with "
                "complete authored ranking points tables. Incomplete Editions: "
                + ", ".join(preview.incomplete_points_event_ids)
            )

        create = RunContainerCreationService(
            repository=self.repository,
            id_factory=self.id_factory,
        )
        run = create.create_empty_run(display_name=command.request.display_name)
        branch_id = run.viewer_branch_id
        if branch_id is None:
            raise ValueError("Created copied-FAX Run has no initial Branch")

        package_service = RunPackageService(self.repository)
        draft_service = RunWorkingDraftService(
            repository=self.repository,
            id_factory=self.id_factory,
        )

        world_preview = package_service.preview(
            run_id=run.run_id,
            branch_id=branch_id,
            document=world_document,
        )
        world_apply = package_service.confirm(
            run_id=run.run_id,
            branch_id=branch_id,
            document=world_document,
            command_id=self.id_factory("fax-world-package-command"),
            expected_head_revision_id=world_preview.saved_head_revision_id,
            expected_draft_version=world_preview.draft_version,
            expected_state_fingerprint=world_preview.current_state_fingerprint,
            expected_preview_fingerprint=world_preview.preview_fingerprint,
        )
        saved_world = draft_service.save(
            run_id=run.run_id,
            branch_id=branch_id,
            expected_draft_version=world_apply.draft_version,
        )

        calendar_preview = package_service.preview(
            run_id=run.run_id,
            branch_id=branch_id,
            document=calendar_document,
        )
        calendar_apply = package_service.confirm(
            run_id=run.run_id,
            branch_id=branch_id,
            document=calendar_document,
            command_id=self.id_factory("fax-calendar-package-command"),
            expected_head_revision_id=saved_world.saved_revision.revision_id,
            expected_draft_version=calendar_preview.draft_version,
            expected_state_fingerprint=calendar_preview.current_state_fingerprint,
            expected_preview_fingerprint=calendar_preview.preview_fingerprint,
        )
        saved_calendar = draft_service.save(
            run_id=run.run_id,
            branch_id=branch_id,
            expected_draft_version=calendar_apply.draft_version,
        )
        if command.request.opening_mode:
            return prepare_opening_population(
                self, command, scope={"run_id": run.run_id, "branch_id": branch_id},
                revision=saved_calendar.saved_revision,
                documents=OpeningDocuments(calendar=calendar_document, world=world_document),
                draft_service=draft_service,
            )

        adoption_request = RunWorldInitialWorldAdoptionRequest(
            command_id=self.id_factory("fax-initial-world-command"),
            generation=RunWorldInitialPoolPreviewRequest(
                world_package_id=command.request.world_package_id,
                season=command.request.season,
                seed=command.request.seed,
                target_pool_size=command.request.target_pool_size,
            ),
            audit_label="Pre-alpha copied-FAX reference materializer",
            audit_reason=(
                "Materialize reviewed disposable copied-FAX release-test InitialWorld"
            ),
            official_run=False,
            best_n=command.request.best_n,
            automatic_retirement_age=command.request.automatic_retirement_age,
        )
        initial_world = self.initial_world_service.preview(
            run_id=run.run_id,
            branch_id=branch_id,
            request=adoption_request,
        )
        adopted = self.repository.adopt_initial_world(
            initial_world,
            lifecycle_policy=PlayerLifecyclePolicy(
                policy_id="pre-alpha-fax-reference-lifecycle.v1",
                automatic_retirement_age=command.request.automatic_retirement_age,
                provenance=(
                    "Reviewed copied-FAX pre-alpha release-test reference policy"
                ),
            ),
        )
        state = self.repository.get_branch_revision_state(branch_id=branch_id)
        draft_service.save_initial_world(
            run_id=run.run_id,
            branch_id=branch_id,
            expected_draft_version=state.working_draft.draft_version,
            expected_initial_world_fingerprint=adopted.fingerprint,
        )

        ranking_policy, ranking_players = derive_initial_ranking_inputs(adopted)
        ranking_command = RankingBootstrapCommand(
            command_id=self.id_factory("fax-initial-ranking-command"),
            run_id=run.run_id,
            branch_id=branch_id,
            policy=ranking_policy,
            players=ranking_players,
            discipline="none",
            initial_world_fingerprint=adopted.fingerprint,
            audit=RankingCommandAudit(
                actor_label="Pre-alpha copied-FAX materializer",
                reason="Derive and publish the canonical Week 1 ranking from the saved InitialWorld.",
            ),
        )
        ranking_preview = self.repository.prepare_official_ranking(
            run_id=run.run_id,
            branch_id=branch_id,
            command=ranking_command,
            preview=True,
        )
        ranking = self.repository.prepare_official_ranking(
            run_id=run.run_id,
            branch_id=branch_id,
            command=ranking_command,
            expected_snapshot_fingerprint=ranking_preview.fingerprint,
        )
        ranking_save_preview = self.repository.preview_ranking_save(
            run_id=run.run_id,
            branch_id=branch_id,
        )
        if not ranking_save_preview["can_save"]:
            raise ValueError("Initial copied-FAX ranking is not independently saveable")
        saved_ranking = draft_service.save_ranking(
            run_id=run.run_id,
            branch_id=branch_id,
            expected_draft_version=ranking_save_preview["draft_version"],
            expected_ranking_fingerprint=ranking_save_preview[
                "ranking_fingerprint"
            ],
        )
        publication = InitialOfficialRankingPublicationService(
            self.repository._session_factory
        ).publish(
            run_id=run.run_id,
            branch_id=branch_id,
            expected_ranking_fingerprint=ranking.fingerprint,
        )

        acceptance = PreAlphaFaxAcceptanceProfileService(
            self.repository._session_factory
        ).inspect(run_id=run.run_id, branch_id=branch_id)
        # Storing an approved schedule is allowed before its sporting history
        # exists. Only this exact, expected blocker permits a blocked copy.
        errors = [issue.code for issue in acceptance.issues if issue.severity == "error"]
        expected = [OPENING_BLOCKER] if command.request.opening_plan is not None else []
        if command.request.finals_plan is not None:
            expected.append(FINALS_NATIVE_BLOCKER)
        if errors != expected:
            blockers = ", ".join(errors) or "missing opening plan restriction"
            raise ValueError(
                "Materialized copied-FAX Run failed its own long-acceptance input gate: "
                + blockers
            )

        return PreAlphaFaxReferenceMaterializationResult(
            run_id=run.run_id,
            branch_id=branch_id,
            saved_revision_id=saved_ranking.saved_revision.revision_id,
            world_source_fingerprint=world_document.source_fingerprint,
            calendar_source_fingerprint=calendar_document.source_fingerprint,
            initial_world_fingerprint=adopted.fingerprint,
            initial_ranking_fingerprint=ranking.fingerprint,
            authoritative_world_initialized=(publication.week.ordinal == 0),
            acceptance_profile=acceptance,
        )
