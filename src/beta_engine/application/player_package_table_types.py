"""Shared diagnostics for data-only Player table transports."""
from __future__ import annotations

from typing import Literal, TypedDict


class PlayerTableIssue(TypedDict):
    row_number: int | None
    sheet: str | None
    field: str | None
    code: str
    message: str
    scope: Literal["document", "row"]


class TableFormatError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def table_issue(
    code: str, message: str, *, row: int | None = None,
    sheet: str | None = None, field: str | None = None,
    scope: Literal["document", "row"] = "document",
) -> PlayerTableIssue:
    return {
        "row_number": row, "sheet": sheet, "field": field,
        "code": code, "message": message, "scope": scope,
    }


