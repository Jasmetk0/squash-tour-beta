"""Shared wire contract for the two otherwise independent Tour apps."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


class TourSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_draft_version: int = Field(ge=1)
    expected_calendar_tour_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


def conflict(exc):
    return HTTPException(
        status_code=409, detail={"code": "calendar_tour_conflict", "message": str(exc)}
    )
