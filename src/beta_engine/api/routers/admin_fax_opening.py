"""Reviewed prestart history and FAX opening operations on Saved run packages."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from beta_engine.api.deps import (
    ApiRuntime,
    get_run_package_service,
    get_run_working_draft_service,
    get_runtime,
)
from beta_engine.application.fax_opening_service import FaxOpeningService
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService


router = APIRouter()


@router.get("/calendar/{package_id}/editions/{event_id}/entry-timing/participation/{player_id}/{action}")
def inspect_prestart_participation(run_id: str, branch_id: str, package_id: str, event_id: str,
                                   player_id: str, action: str,
                                   service: RunPackageService = Depends(get_run_package_service)):
    from beta_engine.application.prestart_draw import inspect_saved_action

    try:
        return inspect_saved_action(service.repository, run_id=run_id, branch_id=branch_id,
                                    package_id=package_id, event_id=event_id, player_id=player_id, action=action)
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc


class FaxOpeningCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision_id: str = Field(min_length=1, max_length=128)
    explicit_confirmation: Literal[True]


@router.post("/fax-opening/{stage}")
def save_fax_opening_stage(
    run_id: str,
    branch_id: str,
    stage: Literal["history", "history-four", "history-seven", "history-eight-main", "history-eleven-notice", "draw", "health", "play", "native"],
    command: FaxOpeningCommand,
    draft: RunWorkingDraftService = Depends(get_run_working_draft_service),
):
    owner = FaxOpeningService(draft.repository, draft.id_factory)
    perform = {
        "history": owner.history,
        "history-four": owner.history_four,
        "history-seven": owner.history_seven,
        "history-eight-main": owner.history_eight_main,
        "history-eleven-notice": owner.history_eleven_notice,
        "draw": owner.draw,
        "health": owner.health,
        "play": owner.play,
        "native": owner.native,
    }
    try:
        return perform[stage](
            run_id=run_id,
            branch_id=branch_id,
            expected_revision_id=command.expected_revision_id,
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/fax-opening/publication")
def read_fax_opening_publication(
    run_id: str, branch_id: str, expected_revision_id: str,
    draft: RunWorkingDraftService = Depends(get_run_working_draft_service),
):
    try:
        return FaxOpeningService(draft.repository, draft.id_factory).publication(
            run_id=run_id, branch_id=branch_id, expected_revision_id=expected_revision_id)
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/fax-opening/adoptions")
def review_fax_opening_draws(
    run_id: str, branch_id: str, expected_revision_id: str,
    runtime: ApiRuntime = Depends(get_runtime),
):
    from beta_engine.application.fax_native_opening import adoption_inputs

    try:
        return adoption_inputs(runtime.repository, run_id=run_id, branch_id=branch_id,
                               expected_revision_id=expected_revision_id)
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/fax-opening/prestart-review")
def review_fax_prestart_history(
    run_id: str, branch_id: str, expected_revision_id: str,
    draft: RunWorkingDraftService = Depends(get_run_working_draft_service),
):
    try:
        return FaxOpeningService(draft.repository, draft.id_factory).prestart_review(
            run_id=run_id, branch_id=branch_id, expected_revision_id=expected_revision_id)
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/fax-opening/opening-main-review")
def review_fax_opening_mains(
    run_id: str, branch_id: str, expected_revision_id: str,
    runtime: ApiRuntime = Depends(get_runtime),
):
    from beta_engine.application.fax_opening_main_review import review_opening_mains

    try:
        return review_opening_mains(
            runtime.repository, run_id=run_id, branch_id=branch_id,
            expected_revision_id=expected_revision_id,
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/fax-opening/live-qualification-preview")
def preview_fax_live_qualification(
    run_id: str, branch_id: str, expected_revision_id: str,
    runtime: ApiRuntime = Depends(get_runtime),
):
    from beta_engine.application.fax_first_live_qualification import preview_first_live_qualification

    try:
        return preview_first_live_qualification(
            runtime.repository, run_id=run_id, branch_id=branch_id,
            expected_revision_id=expected_revision_id,
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
