"""Shared wire contract for the two otherwise independent Tour apps."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


def conflict(exc):
    return HTTPException(
        status_code=409, detail={"code": "calendar_tour_conflict", "message": str(exc)}
    )
