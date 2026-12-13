"""EXPERIMENT — DO NOT MERGE. Cold decoding of private W20 FAX checkpoints."""

import gc
import os
import threading
from contextlib import contextmanager
from functools import lru_cache
from typing import Annotated


@lru_cache(maxsize=1)
def _event_schema():
    """#2114 discriminator. Cache only the compiled schema, never an input or a result."""
    from pydantic import Field, TypeAdapter

    from beta_engine.domain.players.calendar_followup_knockout import (
        CalendarFollowupKnockout,
    )
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
        CalendarNativeSportingWeek,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    event = GlobalSlot | CalendarNativeSportingWeek | CalendarFollowupKnockout
    return TypeAdapter(Annotated[event, Field(discriminator="schema_version")])


def read_event(text, *, reuse=False):
    from beta_engine.domain.tournaments.calendar_global_slots import REUSE_SLOT_PLANS

    return _event_schema().validate_json(text, context=REUSE_SLOT_PLANS if reuse else None)


@contextmanager
def batch_collections():
    """Only for an explicitly opted-in, standalone main-thread L5 process.

    Reference counting continues. Keep the existing mandatory full collection
    before L5 freezes the live heap in _step_scope. Restore the caller's policy
    even on validation failure. Do not change GC thresholds, hooks or freeze state.
    """
    if (
        not gc.isenabled()
        or threading.current_thread() is not threading.main_thread()
        or threading.active_count() != 1
        or os.getenv("G2_GC_FREEZE") == "0"
        or os.getenv("G2_SCOPE") == "fresh"
    ):
        yield
        return
    gc.disable()
    try:
        yield
    finally:
        gc.enable()
