"""Canonical product-level Run container endpoints.

Legacy ``/runs`` remains the season-attempt API in R1.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status, Request

from beta_engine.api.deps import (
    ApiRuntime,
    get_runtime,
    get_run_branch_creation_service,
    get_run_container_creation_service,
    get_run_saved_revision_history_service,
    get_run_saved_revision_recovery_activity_service,
    get_run_saved_revision_restore_service,
    get_run_working_draft_service,
    get_simulation_api_service,
    get_pre_alpha_fax_reference_materialization_service,
)
from beta_engine.api.schemas import (
    CreateRunBranchRequest,
    CreateRunContainerRequest,
    RunCalendarCreationRequest,
    RunBranchResponse,
    RunContainerListResponse,
    RunContainerResponse,
    RestoreSavedRevisionRequest,
    RestoreSavedRevisionResponse,
    SavedRevisionRestorePreflightBlockerResponse,
    SavedRevisionRestorePreflightResponse,
    SavedRevisionHistoryDetailResponse,
    SavedRevisionHistoryEntryResponse,
    SavedRevisionHistoryListResponse,
    SavedRevisionHistoryPageResponse,
    SavedRevisionComponentComparisonResponse,
    SavedRevisionComparisonResponse,
    SavedRevisionAuditEventResponse,
    SavedRevisionRecoveryActivityResponse,
    SavedRevisionRecoveryCheckpointResponse,
    SavedRevisionResponse,
    SavedRevisionRestoreCheckpointResponse,
    SaveWorkingDraftRequest,
    SaveWorkingDraftResponse,
    StageViewerBranchRequest,
    ViewerBranchWorkingDraftResponse,
)
from beta_engine.application.api_services import SimulationApiService
from beta_engine.application.global_full_simulation_operations import (
    inspect_global_full_simulation_operations,
)
from beta_engine.application.run_branch_creation_service import (
    RunBranchCreationService,
)
from beta_engine.application.run_calendar_extension_readiness import inspect_run_calendar_extension_readiness
from beta_engine.application.run_calendar_extension_commit import (
    review_run_calendar_extension, save_run_calendar_extension,
)
from pydantic import BaseModel, Field
from beta_engine.application.run_calendar_target_preview import (
    preview_saved_run_calendar_target,
    preview_saved_run_calendar_extension,
    preview_run_calendar_configuration,
)
from beta_engine.application.run_container_creation_service import (
    RunContainerCreationService,
)
from beta_engine.application.run_saved_revision_history_service import (
    RunSavedRevisionHistoryService,
)
from beta_engine.application.run_saved_revision_recovery_activity_service import (
    RunSavedRevisionRecoveryActivity,
    RunSavedRevisionRecoveryActivityConflictError,
    RunSavedRevisionRecoveryActivityNotFoundError,
    RunSavedRevisionRecoveryActivityService,
)
from beta_engine.application.run_saved_revision_restore_service import (
    RunSavedRevisionRestoreService,
)
from beta_engine.application.run_working_draft_service import (
    RunWorkingDraftService,
)
from beta_engine.application.fax_opening_population import FaxOpeningPopulation
from beta_engine.application.pre_alpha_fax_reference_materialization import (
    PreAlphaFaxReferenceMaterializationService,
    PreAlphaFaxReferenceMaterializeCommand,
    PreAlphaFaxReferencePreview,
    PreAlphaFaxReferenceRequest,
    PreAlphaFaxReferenceMaterializationResult,
)
from beta_engine.domain.run_branches import BranchDisplayNameValidationError
from beta_engine.domain.run_containers import RunDisplayNameValidationError
from beta_engine.infrastructure.db import (
    BranchCreationIdentityConflictError,
    BranchDisplayNameConflictError,
    BranchSavedRevisionHistoryRecord,
    BranchSavedRevisionRecord,
    BranchSavedRevisionRestoreResult,
    RunBranchRecord,
    RunContainerRecord,
    RunDisplayNameConflictError,
    RunIdentityConflictError,
    SavedRevisionBranchForkConflictError,
    SavedRevisionBranchForkNotFoundError,
    SavedRevisionHistoryConflictError,
    SavedRevisionHistoryNotFoundError,
    SavedRevisionRestoreConflictError,
    SavedRevisionRestoreIdentityConflictError,
    SavedRevisionRestoreNotFoundError,
    SavedRevisionRestoreUnsupportedError,
    SavedRevisionRestoreVersionConflictError,
    ViewerBranchSaveResult,
    ViewerBranchWorkingDraftRecord,
    WorkingDraftConflictError,
    WorkingDraftIdentityConflictError,
    WorkingDraftNotFoundError,
    WorkingDraftVersionConflictError,
)

router = APIRouter(prefix="/run-containers", tags=["run-containers"])


@router.post(
    "/pre-alpha/fax-reference/preview",
    response_model=PreAlphaFaxReferencePreview,
)
def preview_pre_alpha_fax_reference(
    payload: PreAlphaFaxReferenceRequest,
    service: PreAlphaFaxReferenceMaterializationService = Depends(
        get_pre_alpha_fax_reference_materialization_service
    ),
):
    try:
        return service.preview(payload)
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "pre_alpha_fax_reference_preview_conflict",
                "message": str(exc),
            },
        ) from exc


@router.post(
    "/pre-alpha/fax-reference/materialize",
    response_model=PreAlphaFaxReferenceMaterializationResult | FaxOpeningPopulation,
    status_code=201,
)
def materialize_pre_alpha_fax_reference(
    payload: PreAlphaFaxReferenceMaterializeCommand,
    service: PreAlphaFaxReferenceMaterializationService = Depends(
        get_pre_alpha_fax_reference_materialization_service
    ),
):
    try:
        return service.materialize(payload)
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "pre_alpha_fax_reference_materialization_conflict",
                "message": str(exc),
            },
        ) from exc


def _response(record: RunContainerRecord) -> RunContainerResponse:
    payload = record.__dict__.copy()
    payload["metadata_json"] = payload.pop("metadata")
    payload["viewer_branch_id"] = record.viewer_branch_id
    return RunContainerResponse.model_validate(payload)


def _branch_response(record: RunBranchRecord) -> RunBranchResponse:
    payload = record.__dict__.copy()
    payload["metadata_json"] = payload.pop("metadata")
    payload["is_viewer_branch"] = record.is_viewer_branch
    return RunBranchResponse.model_validate(payload)


def _working_draft_response(
    record: ViewerBranchWorkingDraftRecord,
) -> ViewerBranchWorkingDraftResponse:
    return ViewerBranchWorkingDraftResponse(
        run_id=record.run_id,
        branch_id=record.branch_id,
        draft_id=record.draft_id,
        base_saved_revision_id=record.base_saved_revision_id,
        saved_viewer_branch_id=record.saved_viewer_branch_id,
        proposed_viewer_branch_id=record.proposed_viewer_branch_id,
        current_viewer_branch_id=record.current_viewer_branch_id,
        status=record.status,
        change_count=record.change_count,
        draft_version=record.draft_version,
        can_save=record.can_save,
    )


def _save_response(record: ViewerBranchSaveResult) -> SaveWorkingDraftResponse:
    revision = record.saved_revision
    return SaveWorkingDraftResponse(
        run_id=record.run_id,
        branch_id=record.branch_id,
        previous_viewer_branch_id=record.previous_viewer_branch_id,
        viewer_branch_id=record.viewer_branch_id,
        saved_revision=SavedRevisionResponse(
            revision_id=revision.revision_id,
            sequence=revision.sequence,
            parent_revision_id=revision.parent_revision_id,
            kind=revision.kind,
            payload_schema_version=revision.payload_schema_version,
            content_hash_algorithm=revision.content_hash_algorithm,
            content_hash=revision.content_hash,
            change_summary=revision.change_summary,
        ),
        working_draft=_working_draft_response(record.working_draft),
        audit_event_id=record.audit_event.audit_event_id,
    )


def _restore_preflight_response(record) -> SavedRevisionRestorePreflightResponse:
    return SavedRevisionRestorePreflightResponse(
        run_id=record.run_id,
        branch_id=record.branch_id,
        target_saved_revision_id=record.target_saved_revision_id,
        saved_head_revision_id=record.saved_head_revision_id,
        draft_version=record.draft_version,
        current_viewer_branch_id=record.current_viewer_branch_id,
        target_viewer_branch_id=record.target_viewer_branch_id,
        can_restore=record.can_restore,
        blockers=[
            SavedRevisionRestorePreflightBlockerResponse(
                code=item.code,
                message=item.message,
            )
            for item in record.blockers
        ],
    )


def _restore_response(
    record: BranchSavedRevisionRestoreResult,
) -> RestoreSavedRevisionResponse:
    revision = record.saved_revision
    checkpoint = record.safety_checkpoint
    return RestoreSavedRevisionResponse(
        run_id=record.run_id,
        branch_id=record.branch_id,
        previous_saved_head_revision_id=record.previous_saved_head_revision_id,
        target_saved_revision_id=record.target_saved_revision_id,
        previous_viewer_branch_id=record.previous_viewer_branch_id,
        viewer_branch_id=record.viewer_branch_id,
        safety_checkpoint=SavedRevisionRestoreCheckpointResponse(
            checkpoint_id=checkpoint.checkpoint_id,
            saved_revision_id=checkpoint.saved_revision_id,
            target_saved_revision_id=checkpoint.target_saved_revision_id,
            restore_saved_revision_id=checkpoint.restore_saved_revision_id,
            kind=checkpoint.kind,
            draft_id=checkpoint.draft_id,
            draft_version=checkpoint.draft_version,
            viewer_branch_id=checkpoint.viewer_branch_id,
            content_hash_algorithm=checkpoint.content_hash_algorithm,
            content_hash=checkpoint.content_hash,
        ),
        saved_revision=SavedRevisionResponse(
            revision_id=revision.revision_id,
            sequence=revision.sequence,
            parent_revision_id=revision.parent_revision_id,
            kind=revision.kind,
            payload_schema_version=revision.payload_schema_version,
            content_hash_algorithm=revision.content_hash_algorithm,
            content_hash=revision.content_hash,
            change_summary=revision.change_summary,
        ),
        working_draft=_working_draft_response(record.working_draft),
        audit_event_id=record.audit_event.audit_event_id,
    )


def _revision_history_entry_response(
    record: BranchSavedRevisionRecord,
    *,
    requested_branch_id: str,
    saved_head_revision_id: str,
) -> SavedRevisionHistoryEntryResponse:
    return SavedRevisionHistoryEntryResponse(
        revision_id=record.revision_id,
        revision_branch_id=record.branch_id,
        sequence=record.sequence,
        parent_revision_id=record.parent_revision_id,
        kind=record.kind,
        payload_schema_version=record.payload_schema_version,
        content_hash_algorithm=record.content_hash_algorithm,
        content_hash=record.content_hash,
        change_summary=record.change_summary,
        created_at=record.created_at,
        is_shared_revision=record.branch_id != requested_branch_id,
        is_branch_head=record.revision_id == saved_head_revision_id,
    )


def _revision_history_response(
    record,
) -> SavedRevisionHistoryListResponse | SavedRevisionHistoryPageResponse:
    saved_revisions = [
        _revision_history_entry_response(
            revision,
            requested_branch_id=record.branch_id,
            saved_head_revision_id=record.saved_head_revision_id,
        )
        for revision in record.saved_revisions
    ]
    if hasattr(record, "total_count"):
        return SavedRevisionHistoryPageResponse(
            run_id=record.run_id,
            branch_id=record.branch_id,
            saved_head_revision_id=record.saved_head_revision_id,
            saved_revisions=saved_revisions,
            total_count=record.total_count,
            has_more_older=record.has_more_older,
            next_before_sequence=record.next_before_sequence,
        )
    return SavedRevisionHistoryListResponse(
        run_id=record.run_id,
        branch_id=record.branch_id,
        saved_head_revision_id=record.saved_head_revision_id,
        saved_revisions=saved_revisions,
    )


def _revision_comparison_response(record) -> SavedRevisionComparisonResponse:
    return SavedRevisionComparisonResponse(
        run_id=record.run_id,
        branch_id=record.branch_id,
        saved_head_revision_id=record.saved_head_revision_id,
        from_revision=_revision_history_entry_response(
            record.from_revision,
            requested_branch_id=record.branch_id,
            saved_head_revision_id=record.saved_head_revision_id,
        ),
        to_revision=_revision_history_entry_response(
            record.to_revision,
            requested_branch_id=record.branch_id,
            saved_head_revision_id=record.saved_head_revision_id,
        ),
        run_changes=record.run_changes,
        branch_changes=record.branch_changes,
        components=[
            SavedRevisionComponentComparisonResponse(
                component_key=item.component_key,
                status=item.status,
                before_fingerprint=item.before_fingerprint,
                after_fingerprint=item.after_fingerprint,
            )
            for item in record.components
        ],
    )


def _recovery_activity_response(
    record: RunSavedRevisionRecoveryActivity,
) -> SavedRevisionRecoveryActivityResponse:
    return SavedRevisionRecoveryActivityResponse(
        run_id=record.run_id,
        branch_id=record.branch_id,
        saved_head_revision_id=record.saved_head_revision_id,
        safety_checkpoints=[
            SavedRevisionRecoveryCheckpointResponse.model_validate(
                checkpoint.__dict__
            )
            for checkpoint in record.safety_checkpoints
        ],
        audit_events=[
            SavedRevisionAuditEventResponse.model_validate(audit_event.__dict__)
            for audit_event in record.audit_events
        ],
    )


def _raise_saved_revision_history_http_error(exc: Exception) -> None:
    if isinstance(exc, SavedRevisionHistoryNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "saved_revision_history_not_found", "message": str(exc)},
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"code": "saved_revision_history_conflict", "message": str(exc)},
    ) from exc


def _raise_saved_revision_recovery_activity_http_error(exc: Exception) -> None:
    if isinstance(exc, RunSavedRevisionRecoveryActivityNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "saved_revision_recovery_activity_not_found",
                "message": str(exc),
            },
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "saved_revision_recovery_activity_conflict",
            "message": str(exc),
        },
    ) from exc


def _raise_saved_revision_restore_http_error(exc: Exception) -> None:
    if isinstance(exc, SavedRevisionRestoreNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "saved_revision_restore_not_found", "message": str(exc)},
        ) from exc
    if isinstance(exc, SavedRevisionRestoreVersionConflictError):
        code = "saved_revision_restore_version_conflict"
    elif isinstance(exc, SavedRevisionRestoreIdentityConflictError):
        code = "saved_revision_restore_identity_conflict"
    elif isinstance(exc, SavedRevisionRestoreUnsupportedError):
        code = "saved_revision_restore_unsupported"
    else:
        code = "saved_revision_restore_conflict"
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"code": code, "message": str(exc)},
    ) from exc


def _raise_working_draft_http_error(exc: Exception) -> None:
    if isinstance(exc, WorkingDraftNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "working_draft_not_found", "message": str(exc)},
        ) from exc
    if isinstance(exc, WorkingDraftVersionConflictError):
        code = "working_draft_version_conflict"
    elif isinstance(exc, WorkingDraftIdentityConflictError):
        code = "working_draft_identity_conflict"
    else:
        code = "working_draft_conflict"
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"code": code, "message": str(exc)},
    ) from exc


@router.post(
    "", response_model=RunContainerResponse, status_code=status.HTTP_201_CREATED
)
def create_run_container(
    payload: CreateRunContainerRequest,
    service: RunContainerCreationService = Depends(get_run_container_creation_service),
) -> RunContainerResponse:
    try:
        return _response(service.create_empty_run(
            display_name=payload.display_name,
            calendar=payload.calendar.to_calendar() if payload.calendar is not None else None,
        ))
    except RunDisplayNameConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "run_display_name_conflict", "message": str(exc)},
        ) from exc
    except RunIdentityConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "run_identity_conflict", "message": str(exc)},
        ) from exc
    except RunDisplayNameValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.post("/calendar/creation-preview")
def preview_run_calendar_creation(payload: RunCalendarCreationRequest):
    """Pure calendar preview: no Run, draft, players or task is created."""

    return preview_run_calendar_configuration(payload.to_calendar())


@router.get("/{run_id}/branches/{branch_id}/calendar/extension-preview")
def preview_run_calendar_extension(
    run_id: str,
    branch_id: str,
    new_season_count: int = Query(ge=1, le=2**31 - 1),
    runtime: ApiRuntime = Depends(get_runtime),
):
    """Read-only Saved calendar extension; does not approve or install it."""

    try:
        with runtime.repository._session_factory() as session:
            return preview_saved_run_calendar_extension(
                session, run_id=run_id, branch_id=branch_id,
                new_season_count=new_season_count,
            )
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "calendar_extension_preview_conflict", "message": str(exc)},
        ) from exc


@router.get("/{run_id}/calendar/extension-readiness")
def inspect_calendar_extension_readiness(
    run_id: str,
    new_season_count: int = Query(ge=1, le=2**31 - 1),
    runtime: ApiRuntime = Depends(get_runtime),
):
    """Read-only all-Branch Saved head audit, not an extension command."""
    try:
        with runtime.repository._session_factory() as session:
            # Audit the entire Branch cohort in one actual SQLite read snapshot.
            session.connection().exec_driver_sql("BEGIN")
            return inspect_run_calendar_extension_readiness(
                session, run_id=run_id, new_season_count=new_season_count
            )
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "calendar_extension_readiness_conflict", "message": str(exc)},
        ) from exc


class RunCalendarExtensionSaveRequest(BaseModel):
    command_id: str = Field(min_length=1, max_length=128)
    new_season_count: int = Field(ge=1, le=2**31 - 1)
    review_fingerprint: str = Field(min_length=64, max_length=64)
    explicit_confirmation: bool = False


@router.get("/{run_id}/calendar/extension-review")
def review_calendar_extension(
    run_id: str,
    new_season_count: int = Query(ge=1, le=2**31 - 1),
    runtime: ApiRuntime = Depends(get_runtime),
):
    """Read-only reviewed all-Branch cohort and exact Save fingerprint."""
    try:
        with runtime.repository._session_factory() as session:
            session.connection().exec_driver_sql("BEGIN")
            return review_run_calendar_extension(
                session, runtime.repository, run_id=run_id,
                new_season_count=new_season_count,
            )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={
            "code": "calendar_extension_review_conflict", "message": str(exc)
        }) from exc


@router.post("/{run_id}/calendar/extension-save")
def commit_calendar_extension(
    run_id: str,
    payload: RunCalendarExtensionSaveRequest,
    runtime: ApiRuntime = Depends(get_runtime),
):
    """Manual explicit Save; no sporting task, player or simulation starts."""
    try:
        return save_run_calendar_extension(
            runtime.repository, run_id=run_id,
            command_id=payload.command_id,
            new_season_count=payload.new_season_count,
            review_fingerprint=payload.review_fingerprint,
            explicit_confirmation=payload.explicit_confirmation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={
            "code": "calendar_extension_save_conflict", "message": str(exc)
        }) from exc


@router.get("", response_model=RunContainerListResponse)
def list_run_containers(
    service: SimulationApiService = Depends(get_simulation_api_service),
) -> RunContainerListResponse:
    return RunContainerListResponse(
        run_containers=[
            _response(record) for record in service.repository.list_run_containers()
        ]
    )


@router.get("/full-simulation/operations")
def list_global_full_simulation_operations(
    runtime: ApiRuntime = Depends(get_runtime),
):
    """Inspect persisted parent operations, not a live worker process."""
    try:
        return inspect_global_full_simulation_operations(
            runtime.repository._session_factory
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "global_full_simulation_operations_conflict",
                "message": str(exc),
            },
        ) from exc


@router.post("/{run_id}/branches/preview")
def preview_run_branch(
    run_id: str, payload: CreateRunBranchRequest,
    service: RunBranchCreationService = Depends(get_run_branch_creation_service),
) -> dict:
    try:
        return service.preview(
            run_id=run_id, source_branch_id=payload.source_branch_id,
            source_saved_revision_id=payload.source_saved_revision_id,
            display_name=payload.display_name,
        )
    except SavedRevisionBranchForkNotFoundError as exc:
        raise HTTPException(404, detail={"code": "saved_revision_branch_source_not_found", "message": str(exc)}) from exc
    except SavedRevisionBranchForkConflictError as exc:
        raise HTTPException(409, detail={"code": "saved_revision_branch_conflict", "message": str(exc)}) from exc


@router.post(
    "/{run_id}/branches",
    response_model=RunBranchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_run_branch(
    run_id: str,
    payload: CreateRunBranchRequest,
    service: RunBranchCreationService = Depends(get_run_branch_creation_service),
) -> RunBranchResponse:
    try:
        branch = service.create_from_saved_revision(
            run_id=run_id,
            source_branch_id=payload.source_branch_id,
            source_saved_revision_id=payload.source_saved_revision_id,
            display_name=payload.display_name,
            review=payload.review.model_dump() if payload.review else None,
        )
    except SavedRevisionBranchForkNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "saved_revision_branch_source_not_found", "message": str(exc)},
        ) from exc
    except BranchDisplayNameConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "branch_display_name_conflict", "message": str(exc)},
        ) from exc
    except BranchCreationIdentityConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "branch_identity_conflict", "message": str(exc)},
        ) from exc
    except SavedRevisionBranchForkConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "saved_revision_branch_conflict", "message": str(exc)},
        ) from exc
    except BranchDisplayNameValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return _branch_response(branch)


@router.get(
    "/{run_id}/branches/{branch_id}/working-draft",
    response_model=ViewerBranchWorkingDraftResponse,
)
def get_working_draft(
    run_id: str,
    branch_id: str,
    service: RunWorkingDraftService = Depends(get_run_working_draft_service),
) -> ViewerBranchWorkingDraftResponse:
    try:
        return _working_draft_response(
            service.get_viewer_branch_draft(
                run_id=run_id, branch_id=branch_id
            )
        )
    except (WorkingDraftNotFoundError, WorkingDraftConflictError) as exc:
        _raise_working_draft_http_error(exc)
        raise AssertionError("unreachable")


@router.put(
    "/{run_id}/branches/{branch_id}/working-draft/viewer-branch",
    response_model=ViewerBranchWorkingDraftResponse,
)
def stage_viewer_branch(
    run_id: str,
    branch_id: str,
    payload: StageViewerBranchRequest,
    service: RunWorkingDraftService = Depends(get_run_working_draft_service),
) -> ViewerBranchWorkingDraftResponse:
    try:
        return _working_draft_response(
            service.stage_viewer_branch(
                run_id=run_id,
                branch_id=branch_id,
                viewer_branch_id=payload.viewer_branch_id,
                expected_draft_version=payload.expected_draft_version,
            )
        )
    except (WorkingDraftNotFoundError, WorkingDraftConflictError) as exc:
        _raise_working_draft_http_error(exc)
        raise AssertionError("unreachable")


@router.post(
    "/{run_id}/branches/{branch_id}/working-draft/save",
    response_model=SaveWorkingDraftResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_working_draft(
    run_id: str,
    branch_id: str,
    payload: SaveWorkingDraftRequest,
    service: RunWorkingDraftService = Depends(get_run_working_draft_service),
) -> SaveWorkingDraftResponse:
    try:
        return _save_response(
            service.save(
                run_id=run_id,
                branch_id=branch_id,
                expected_draft_version=payload.expected_draft_version,
            )
        )
    except (WorkingDraftNotFoundError, WorkingDraftConflictError) as exc:
        _raise_working_draft_http_error(exc)
        raise AssertionError("unreachable")


@router.get(
    "/{run_id}/branches/{branch_id}/saved-revisions",
    response_model=SavedRevisionHistoryPageResponse,
)
def list_saved_revision_history(
    run_id: str,
    branch_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    before_sequence: int | None = Query(default=None, ge=1),
    service: RunSavedRevisionHistoryService = Depends(
        get_run_saved_revision_history_service
    ),
) -> SavedRevisionHistoryPageResponse:
    try:
        return _revision_history_response(
            service.list_history(
                run_id=run_id,
                branch_id=branch_id,
                limit=limit,
                before_sequence=before_sequence,
            )
        )
    except (
        SavedRevisionHistoryNotFoundError,
        SavedRevisionHistoryConflictError,
    ) as exc:
        _raise_saved_revision_history_http_error(exc)
        raise AssertionError("unreachable")


@router.get(
    "/{run_id}/branches/{branch_id}/saved-revision-recovery-activity",
    response_model=SavedRevisionRecoveryActivityResponse,
)
def get_saved_revision_recovery_activity(
    run_id: str,
    branch_id: str,
    service: RunSavedRevisionRecoveryActivityService = Depends(
        get_run_saved_revision_recovery_activity_service
    ),
) -> SavedRevisionRecoveryActivityResponse:
    try:
        return _recovery_activity_response(
            service.get_activity(run_id=run_id, branch_id=branch_id)
        )
    except (
        RunSavedRevisionRecoveryActivityNotFoundError,
        RunSavedRevisionRecoveryActivityConflictError,
    ) as exc:
        _raise_saved_revision_recovery_activity_http_error(exc)
        raise AssertionError("unreachable")


@router.get(
    "/{run_id}/branches/{branch_id}/saved-revisions/compare",
    response_model=SavedRevisionComparisonResponse,
)
def compare_saved_revisions(
    run_id: str,
    branch_id: str,
    from_revision_id: str = Query(min_length=1, max_length=128),
    to_revision_id: str = Query(min_length=1, max_length=128),
    service: RunSavedRevisionHistoryService = Depends(
        get_run_saved_revision_history_service
    ),
) -> SavedRevisionComparisonResponse:
    try:
        return _revision_comparison_response(
            service.compare_revisions(
                run_id=run_id,
                branch_id=branch_id,
                from_revision_id=from_revision_id,
                to_revision_id=to_revision_id,
            )
        )
    except (
        SavedRevisionHistoryNotFoundError,
        SavedRevisionHistoryConflictError,
        ValueError,
    ) as exc:
        _raise_saved_revision_history_http_error(exc)
        raise AssertionError("unreachable")


@router.get(
    "/{run_id}/branches/{branch_id}/saved-revisions/{revision_id}",
    response_model=SavedRevisionHistoryDetailResponse,
)
def get_saved_revision_history_detail(
    run_id: str,
    branch_id: str,
    revision_id: str,
    service: RunSavedRevisionHistoryService = Depends(
        get_run_saved_revision_history_service
    ),
) -> SavedRevisionHistoryDetailResponse:
    try:
        detail = service.get_revision(
            run_id=run_id,
            branch_id=branch_id,
            revision_id=revision_id,
        )
    except (
        SavedRevisionHistoryNotFoundError,
        SavedRevisionHistoryConflictError,
    ) as exc:
        _raise_saved_revision_history_http_error(exc)
        raise AssertionError("unreachable")

    entry = _revision_history_entry_response(
        detail.saved_revision,
        requested_branch_id=branch_id,
        saved_head_revision_id=detail.saved_head_revision_id,
    )
    return SavedRevisionHistoryDetailResponse(
        **entry.model_dump(),
        run_id=run_id,
        branch_id=branch_id,
        payload=detail.saved_revision.payload,
    )


@router.get(
    "/{run_id}/branches/{branch_id}/saved-revisions/{revision_id}/restore-preflight",
    response_model=SavedRevisionRestorePreflightResponse,
)
def preview_saved_revision_restore(
    run_id: str,
    branch_id: str,
    revision_id: str,
    service: RunSavedRevisionRestoreService = Depends(
        get_run_saved_revision_restore_service
    ),
) -> SavedRevisionRestorePreflightResponse:
    try:
        return _restore_preflight_response(
            service.preview_current_branch_restore(
                run_id=run_id,
                branch_id=branch_id,
                target_saved_revision_id=revision_id,
            )
        )
    except (
        SavedRevisionRestoreNotFoundError,
        SavedRevisionRestoreConflictError,
    ) as exc:
        _raise_saved_revision_restore_http_error(exc)
        raise AssertionError("unreachable")


@router.post(
    "/{run_id}/branches/{branch_id}/saved-revisions/{revision_id}/restore",
    response_model=RestoreSavedRevisionResponse,
    status_code=status.HTTP_201_CREATED,
)
def restore_saved_revision(
    run_id: str,
    branch_id: str,
    revision_id: str,
    payload: RestoreSavedRevisionRequest,
    service: RunSavedRevisionRestoreService = Depends(
        get_run_saved_revision_restore_service
    ),
) -> RestoreSavedRevisionResponse:
    try:
        return _restore_response(
            service.restore_current_branch(
                run_id=run_id,
                branch_id=branch_id,
                target_saved_revision_id=revision_id,
                expected_head_saved_revision_id=(
                    payload.expected_head_saved_revision_id
                ),
                expected_draft_version=payload.expected_draft_version,
                expected_current_viewer_branch_id=(
                    payload.expected_current_viewer_branch_id
                ),
                explicit_confirmation=payload.explicit_confirmation,
            )
        )
    except (
        SavedRevisionRestoreNotFoundError,
        SavedRevisionRestoreConflictError,
    ) as exc:
        _raise_saved_revision_restore_http_error(exc)
        raise AssertionError("unreachable")


@router.get("/full-simulation/tasks")
def get_global_full_simulation_tasks(request: Request, runtime: ApiRuntime = Depends(get_runtime)):
    from beta_engine.application.full_simulation_tasks import inspect_tasks
    try:
        return inspect_tasks(
            runtime.repository._session_factory,
            observer_instance=request.app.state.full_simulation_worker.instance,
            repository=runtime.repository,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(409, detail={"code":"full_simulation_task_conflict","message":str(exc)}) from exc


@router.get("/{run_id}/branches/{branch_id}/calendar/target-preview")
def get_run_calendar_target_preview(
    run_id: str,
    branch_id: str,
    season_index: int = Query(ge=0),
    week: int = Query(ge=1),
    advance_weeks: int = Query(default=0, ge=0),
    service: SimulationApiService = Depends(get_simulation_api_service),
) -> dict:
    """A persisted Saved-clock projection, NOT a sporting execution command."""

    try:
        with service.repository._session_factory() as session:
            return preview_saved_run_calendar_target(
                session, run_id=run_id, branch_id=branch_id,
                season_index=season_index, week=week,
                advance_weeks=advance_weeks,
            )
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "run_calendar_target_preview_conflict",
                "message": str(exc),
            },
        ) from exc


@router.get("/{run_id:path}", response_model=RunContainerResponse)
def get_run_container(
    run_id: str,
    service: SimulationApiService = Depends(get_simulation_api_service),
) -> RunContainerResponse:
    record = service.repository.get_run_container(run_id=run_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"run container {run_id} was not found",
        )
    return _response(record)
