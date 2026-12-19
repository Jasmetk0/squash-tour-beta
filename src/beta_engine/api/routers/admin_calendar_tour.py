"""Production Admin boundary for configured Run-calendar Tour execution."""

from typing import Annotated
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from beta_engine.api.deps import ApiRuntime, get_run_working_draft_service, get_runtime
from beta_engine.api.safe_errors import (
    ErrorDetail,
    safe_internal_http_error,
    sanitize_public_error_message,
)
from beta_engine.application.atp_next_gen_edition import (
    ATPNextGenEditionPreviewRequest,
    preview_atp_next_gen_edition,
)
from beta_engine.application.atp_sourced_edition import inspect_atp_sourced_editions, preview_atp_sourced_edition
from beta_engine.application.atp_knockout_schedule_preview import ATPKnockoutSchedulePreviewRequest, preview_atp_knockout_schedule
from beta_engine.application.saved_atp_scheduled_feeders import preview_saved_atp_feeders
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourCommit,
    CalendarTourService,
)
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.application.calendar_native_prospect_intake import inspect_native_prospect_intake

router = APIRouter(
    prefix="/admin/runs/{run_id}/branches/{branch_id}/calendar-tour",
    tags=["admin-calendar-tour"],
)
_logger = logging.getLogger(__name__)


def conflict(exc):
    message = sanitize_public_error_message(
        str(exc), "Calendar tour request conflicts with the current Run state"
    )
    return HTTPException(
        status_code=409, detail={"code": "calendar_tour_conflict", "message": message}
    )


@router.get("")
def inspect(
    run_id: str, branch_id: str, runtime: Annotated[ApiRuntime, Depends(get_runtime)]
):
    try:
        return CalendarTourService(runtime.repository).inspect(
            run_id=run_id, branch_id=branch_id
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/save-status")
def save_status(
    run_id: str,
    branch_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    expected_draft_version: Annotated[int, Query(ge=1)],
    expected_calendar_tour_fingerprint: Annotated[str, Query(pattern="^[0-9a-f]{64}$")],
):
    """Read-only: whether a Save with exactly these expectations took effect."""
    from beta_engine.application.calendar_tour_save_status import SaveExpectation, save_status as status_of

    try:
        return status_of(
            runtime.repository,
            run_id=run_id,
            branch_id=branch_id,
            expected=SaveExpectation(
                draft_version=expected_draft_version,
                tour_fingerprint=expected_calendar_tour_fingerprint,
            ),
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/prospect-intake/preflight")
def native_prospect_intake_preflight(
    run_id: str, branch_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
):
    try:
        return inspect_native_prospect_intake(
            runtime.repository, run_id=run_id, branch_id=branch_id,
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/prospect-intake/transition-readiness")
def native_transition_readiness(
    run_id: str,
    branch_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
):
    from beta_engine.application.calendar_native_transition_readiness import (
        inspect_native_transition_readiness,
    )

    try:
        return inspect_native_transition_readiness(
            runtime.repository, run_id=run_id, branch_id=branch_id
        )
    except (KeyError, ValueError, TypeError) as exc:
        _logger.warning("Transition readiness conflict", exc_info=True)
        raise HTTPException(
            status_code=409,
            detail={
                "code": "calendar_tour_conflict",
                "message": "Transition readiness conflicts with the current Run state",
            },
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise safe_internal_http_error(
            _logger,
            "native transition readiness",
            ErrorDetail(
                code="internal_calendar_tour_error",
                message="Internal transition readiness failure",
            ),
        ) from exc


class NativeSportingBirthPreviewRequest(BaseModel):
    """Read-only, stale-HEAD-checked review; never an activation command."""

    model_config = ConfigDict(extra="forbid", strict=True)
    expected_saved_head: str = Field(min_length=1)
    expected_checkpoint_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_tour_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    seed: int


@router.post("/prospect-intake/sporting-preflight")
def native_prospect_sporting_preflight(
    run_id: str,
    branch_id: str,
    payload: NativeSportingBirthPreviewRequest,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
):
    try:
        return inspect_native_prospect_intake(
            runtime.repository, run_id=run_id, branch_id=branch_id,
            development_seed=payload.seed,
            expected_saved_head=payload.expected_saved_head,
            expected_checkpoint_fingerprint=payload.expected_checkpoint_fingerprint,
            expected_tour_fingerprint=payload.expected_tour_fingerprint,
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/records")
def signed_career_records(
    run_id: str,
    branch_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    as_of_season_index: int | None = Query(default=None, ge=0),
    from_season_index: int = Query(default=0, ge=0),
    country_code: str | None = Query(default=None),
    leaderboard_limit: int = Query(default=20, ge=1, le=100),
):
    try:
        return CalendarTourService(runtime.repository).records(
            run_id=run_id, branch_id=branch_id,
            as_of_season_index=as_of_season_index,
            from_season_index=from_season_index,
            country_code=country_code, leaderboard_limit=leaderboard_limit,
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/players/{player_id}/career")
def player_career(
    run_id: str,
    branch_id: str,
    player_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    as_of_ordinal: int | None = Query(default=None, ge=0),
):
    try:
        return CalendarTourService(runtime.repository).player_career(
            run_id=run_id, branch_id=branch_id, player_id=player_id,
            as_of_ordinal=as_of_ordinal,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc.args[0])) from exc
    except (ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/seasons")
def season_archive(
    run_id: str,
    branch_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
):
    try:
        return CalendarTourService(runtime.repository).season_archive(
            run_id=run_id, branch_id=branch_id
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/seasons/{season_index}")
def season_summary(
    run_id: str,
    branch_id: str,
    season_index: int,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    compare_to: int | None = Query(default=None, ge=0),
):
    try:
        return CalendarTourService(runtime.repository).season_summary(
            run_id=run_id, branch_id=branch_id,
            season_index=season_index, compare_to=compare_to,
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.post("/atp-next-gen-2025/preview")
def atp_next_gen_preview(
    run_id: str,
    branch_id: str,
    payload: ATPNextGenEditionPreviewRequest,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
):
    try:
        return preview_atp_next_gen_edition(
            runtime.repository, run_id=run_id, branch_id=branch_id, request=payload,
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.get("/atp-source-editions")
def atp_source_editions(run_id: str, branch_id: str,
                        runtime: Annotated[ApiRuntime, Depends(get_runtime)]):
    try:
        return inspect_atp_sourced_editions(runtime.repository, run_id=run_id, branch_id=branch_id)
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.post("/atp-source-editions/{occurrence_id}/preview")
def atp_source_edition_preview(run_id: str, branch_id: str, occurrence_id: str,
                               payload: ATPNextGenEditionPreviewRequest,
                               runtime: Annotated[ApiRuntime, Depends(get_runtime)]):
    try:
        return preview_atp_sourced_edition(runtime.repository, run_id=run_id, branch_id=branch_id,
                                         occurrence_id=occurrence_id, request=payload)
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.post('/atp-source-editions/{occurrence_id}/schedule-preview')
def atp_knockout_round_schedule_preview(run_id: str, branch_id: str, occurrence_id: str,
                                       payload: ATPKnockoutSchedulePreviewRequest,
                                       runtime: Annotated[ApiRuntime, Depends(get_runtime)]):
    try:
        return preview_atp_knockout_schedule(runtime.repository, run_id=run_id, branch_id=branch_id,
                                              occurrence_id=occurrence_id, request=payload)
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.post('/atp-source-editions/{occurrence_id}/feeder-preview')
def atp_saved_scheduled_feeder_preview(run_id: str, branch_id: str, occurrence_id: str,
                                      payload: ATPKnockoutSchedulePreviewRequest,
                                      runtime: Annotated[ApiRuntime, Depends(get_runtime)]):
    try:
        return preview_saved_atp_feeders(runtime.repository,run_id=run_id,branch_id=branch_id,
                                        occurrence_id=occurrence_id,request=payload)
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.post("/preview")
def preview(
    run_id: str,
    branch_id: str,
    payload: CalendarTourCommand,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
):
    try:
        return CalendarTourService(runtime.repository).preview(
            run_id=run_id, branch_id=branch_id, command=payload
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.post("/execute", status_code=201)
def execute(
    run_id: str,
    branch_id: str,
    payload: CalendarTourCommit,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
    include_inspection: bool = Query(False),
):
    try:
        return CalendarTourService(runtime.repository).execute(
            run_id=run_id, branch_id=branch_id, request=payload,
            include_inspection=include_inspection,
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


class TourSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_draft_version: int = Field(ge=1)
    expected_calendar_tour_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.get("/players/{player_id}")
def player(
    run_id: str,
    branch_id: str,
    player_id: str,
    runtime: Annotated[ApiRuntime, Depends(get_runtime)],
):
    try:
        return CalendarTourService(runtime.repository).player(
            run_id=run_id, branch_id=branch_id, player_id=player_id
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc


@router.post("/save", status_code=201)
def save(
    run_id: str,
    branch_id: str,
    payload: TourSaveRequest,
    service: Annotated[RunWorkingDraftService, Depends(get_run_working_draft_service)],
):
    try:
        result = service.save_calendar_tour(
            run_id=run_id, branch_id=branch_id, **payload.model_dump()
        )
        # Save still captures and authenticates the complete immutable payload.
        # This command receipt needs its identity/hash, not another transfer of
        # every population snapshot and rally log. History/detail owns that read.
        revision = result.saved_revision
        from sqlalchemy import text

        from beta_engine.application.calendar_tour_save_projection import (
            saved_inspection_value_fingerprint,
        )

        with service.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            continuity = saved_inspection_value_fingerprint(
                session, revision.payload, expected_head=revision.revision_id,
            )
        saved_projection = None
        draft = result.working_draft
        if (continuity is not None and draft.status == "clean" and draft.change_count == 0
            and draft.base_saved_revision_id == revision.revision_id):
            content = revision.payload["content"]
            saved_projection = {
                "schema_version": "calendar_tour_saved_projection.v1",
                "payload_fingerprint": continuity,
                "run_id": run_id, "branch_id": branch_id,
                "previous_saved_head_revision_id": revision.parent_revision_id,
                "saved_head_revision_id": revision.revision_id,
                "draft_version": draft.draft_version,
                "checkpoint_fingerprint": content["calendar_player_sporting_checkpoint"]["fingerprint"],
                "tour_fingerprint": content["calendar_tour_authority"]["fingerprint"],
            }
        return {
            "schema_version": "calendar_tour_save_receipt.v1",
            "run_id": result.run_id,
            "branch_id": result.branch_id,
            "viewer_branch_id": result.viewer_branch_id,
            "previous_viewer_branch_id": result.previous_viewer_branch_id,
            "saved_revision": {
                key: getattr(revision, key)
                for key in (
                    "revision_id",
                    "run_id",
                    "branch_id",
                    "sequence",
                    "parent_revision_id",
                    "kind",
                    "payload_schema_version",
                    "content_hash_algorithm",
                    "content_hash",
                    "created_at",
                    "change_summary",
                )
            },
            "working_draft": result.working_draft,
            "saved_projection": saved_projection,
            "audit_event": result.audit_event,
        }
    except (KeyError, ValueError, TypeError) as exc:
        raise conflict(exc) from exc
