"""Explicit native population for a new, reviewed FAX reference copy only."""

from dataclasses import dataclass
from typing import Literal

from beta_engine.application.calendar_initial_world_adoption_service import (
    CalendarInitialWorldAdoptionService,
    CalendarInitialWorldConfirmation,
    CalendarInitialWorldReviewRequest,
)
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


class FaxOpeningPopulation(FrozenInput):
    schema_version: Literal["fax_opening_population.v1"] = "fax_opening_population.v1"
    run_id: str
    branch_id: str
    saved_revision_id: str
    world_source_fingerprint: str
    calendar_source_fingerprint: str
    initial_world_fingerprint: str
    player_count: int
    opening_professional_count: int
    ready_for_long_acceptance: Literal[False] = False


@dataclass(slots=True)
class _ReviewedCopyAdoption(CalendarInitialWorldAdoptionService):
    """Only for the precise clean Package pair captured by the materializer."""

    reviewed_package_fingerprint: str

    def _accept_fax_target(self, request):
        return (
            request.lifecycle_policy.requires_turn_pro
            and request.expected_package_fingerprint
            == self.reviewed_package_fingerprint
        )


@dataclass(frozen=True)
class OpeningDocuments:
    calendar: CanonicalPackageDocument
    world: CanonicalPackageDocument


def _reviewed_packages(command, scope, revision, documents):
    calendar_document, world_document = documents.calendar, documents.world
    packages = load_saved_run_package_state(revision.payload, **scope)
    error = "Native opening requires the exact reviewed FAX World and Calendar"
    if (
        packages is None
        or not command.request.opening_plan
        or opening_plan_for(packages, calendar_document.package_id)
        != command.request.opening_plan
    ):
        raise ValueError(error)
    expected = {
        doc.package_id: doc.source_fingerprint
        for doc in (calendar_document, world_document)
    }
    if {v.package_id: v.source_fingerprint for v in packages.package_versions} != expected:
        raise ValueError(error)
    return packages


def _population_request(service, command, scope, revision, packages, world_document):
    draft = service.repository.get_viewer_branch_working_draft(**scope)
    return CalendarInitialWorldReviewRequest(
        command_id=service.id_factory("fax-native-opening"),
        expected_saved_head=revision.revision_id,
        expected_draft_version=draft.draft_version,
        expected_package_fingerprint=packages.fingerprint,
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id=world_document.package_id,
            seed=command.request.seed,
            target_pool_size=command.request.target_pool_size,
        ),
        lifecycle_policy=PlayerLifecyclePolicy(
            policy_id="fax-opening-native.v1",
            automatic_retirement_age=46,
            provenance="Reviewed disposable FAX opening",
            tour_entry_rule="turn_pro.v87",
        ),
        audit_label="FAX opening preparation",
        audit_reason="Generate native v87 population before Entry on the reviewed copy",
    )


def prepare_opening_population(
    service,
    command,
    *,
    scope,
    revision,
    documents: OpeningDocuments,
    draft_service,
):
    calendar_document, world_document = documents.calendar, documents.world
    packages = _reviewed_packages(command, scope, revision, documents)
    owner = _ReviewedCopyAdoption(
        service.repository, service.world_adapter, packages.fingerprint
    )
    request = _population_request(service, command, scope, revision, packages, world_document)
    preview = owner.review(**scope, request=request)
    result = owner.confirm(
        **scope,
        confirmation=CalendarInitialWorldConfirmation(
            review=request,
            expected_initial_world_fingerprint=preview["initial_world_fingerprint"],
        ),
    )
    saved = draft_service.save_initial_world(
        **scope,
        expected_draft_version=service.repository.get_viewer_branch_working_draft(
            **scope
        ).draft_version,
        expected_initial_world_fingerprint=result["fingerprint"],
    )
    return FaxOpeningPopulation(
        **scope,
        saved_revision_id=saved.saved_revision.revision_id,
        world_source_fingerprint=world_document.source_fingerprint,
        calendar_source_fingerprint=calendar_document.source_fingerprint,
        initial_world_fingerprint=result["fingerprint"],
        player_count=preview["player_count_after"],
        opening_professional_count=preview["opening_professional_count"],
    )
