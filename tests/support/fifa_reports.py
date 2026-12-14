"""Private copies of expensive, deterministic FIFA reports for independent assertions."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterator
from copy import deepcopy
from typing import TypeVar

from pydantic import BaseModel

_Report = TypeVar("_Report", bound=dict)


def _model(value):
    if not isinstance(value, BaseModel):
        raise TypeError(f"Unexpected report value: {type(value)}")
    return value.model_dump(mode="json")


def _fingerprint(report: dict) -> bytes:
    data = json.dumps(report, default=_model, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).digest()


def report_copies(source: _Report) -> Iterator[Callable[[], _Report]]:
    """Delegate from a module fixture. Tests only receive a fresh function-scoped copy."""
    expected = _fingerprint(source)

    def fresh() -> _Report:
        # Keep nested references and validated model types intact within each copy.
        report = deepcopy(source)
        if report is source or _fingerprint(report) != expected:
            raise ValueError("Invalid copy of FIFA report")
        return report

    try:
        yield fresh
    finally:
        if _fingerprint(source) != expected:
            raise ValueError("FIFA report source changed during tests")
