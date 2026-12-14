"""One checked FIFA evidence view for a synchronous calibration export."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
import json
from threading import get_ident
from typing import Any

from scripts.build_fifa_country_evidence_index import build_index


_Index = dict[str, Any]
_reader: ContextVar[Callable[[], _Index] | None] = ContextVar("fifa_review_reader", default=None)


def review_evidence() -> _Index:
    """Standalone audits always use a fresh, fully validated canonical index."""
    reader = _reader.get()
    return build_index() if reader is None else reader()


@contextmanager
def calibration_evidence() -> Iterator[None]:
    """Reuse only the default index, leaving models, policies and other inputs independent."""
    owner = get_ident()
    source = build_index()

    def read() -> _Index:
        # A copied context cannot retain evidence after the operation or
        # supply the owner's data to another thread.
        if source is None or get_ident() != owner:
            return build_index()
        return deepcopy(source)

    token = _reader.set(read)
    try:
        yield
        # Repeat source, lineage and partition checks before any report file
        # is written. JSON comparison also distinguishes true from 1.
        if json.dumps(source, allow_nan=False) != json.dumps(build_index(), allow_nan=False):
            raise ValueError("FIFA evidence changed during calibration export")
    finally:
        source = None
        _reader.reset(token)
