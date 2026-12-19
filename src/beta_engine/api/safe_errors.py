"""Safe HTTP error helpers that keep internal diagnostics in server logs."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from fastapi import HTTPException

_TRACEBACK_HEADER = "Traceback (most recent call last):"
_FILE_FRAME_RE = re.compile(r'File\s+"[^"]*",\s+line\s+\d+,\s+in\s+\S+')
_WINDOWS_PATH_RE = re.compile(r"[A-Za-z]:\\(?:[^\s'\"<>|:*?]+\\)*[^\s'\"<>|:*?]*")
_SINGLE_UNIX_ROOT_RE = re.compile(
    r"(?<![A-Za-z0-9_.:/-])/(?:etc|var|usr|opt|home|root|tmp|proc|sys)\b(?:/[^\s'\",;:)\]]*)?"
)
_UNIX_PATH_RE = re.compile(r"(?<![A-Za-z0-9_.:/-])/(?:[A-Za-z0-9._-]+/)+[A-Za-z0-9._-]*")
_MAX_PUBLIC_ERROR_LENGTH = 300


@dataclass(frozen=True, slots=True)
class ErrorDetail:
    """Stable public error payload returned by internal HTTP 500 boundaries."""

    code: str
    message: str


def safe_internal_http_error(
    logger: logging.Logger,
    operation: str,
    detail: ErrorDetail,
) -> HTTPException:
    """Log the active traceback server-side and return a constant HTTP 500 error."""
    logger.exception("Unhandled %s failure", operation)
    return HTTPException(
        status_code=500,
        detail={"code": detail.code, "message": detail.message},
    )


def _contains_traceback(text: str) -> bool:
    return _TRACEBACK_HEADER in text or _FILE_FRAME_RE.search(text) is not None


def _strip_paths(text: str) -> str:
    cleaned = _WINDOWS_PATH_RE.sub("[redacted path]", text)
    cleaned = _SINGLE_UNIX_ROOT_RE.sub("[redacted path]", cleaned)
    return _UNIX_PATH_RE.sub("[redacted path]", cleaned)


def sanitize_public_error_message(message: str | None, fallback: str) -> str:
    """Strip internal paths and traceback text while preserving clean domain messages."""
    if not isinstance(message, str):
        return fallback
    stripped = message.strip()
    if not stripped or _contains_traceback(stripped):
        return fallback
    cleaned = " ".join(_strip_paths(stripped).split())
    if not cleaned:
        return fallback
    if len(cleaned) > _MAX_PUBLIC_ERROR_LENGTH:
        return f"{cleaned[:_MAX_PUBLIC_ERROR_LENGTH].rstrip()}..."
    return cleaned
