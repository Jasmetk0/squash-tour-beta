"""Routing contracts only; real weekly bytes are checked by the S0 verifier."""
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
from beta_engine.experiment_gen2 import runtime_l5


@pytest.mark.parametrize("writer,enabled,expected", [
    (True, "0", "full"), (True, "1", "composed"),
    (False, "0", "composed"), (False, "1", "composed"),
    (True, "unknown", "full"),
])
def test_week_encoder_respects_opt_in_and_original_fallback(monkeypatch, writer, enabled, expected):
    monkeypatch.setenv("SQUASH_GEN2_CPP_WEEK_COMPOSITION", enabled)
    # This fixture only checks routing; no claimed sporting model validation.
    week = CalendarNativeSportingWeek.model_construct()
    monkeypatch.setattr(CalendarNativeSportingWeek, "model_dump",
                        lambda self, **kwargs: {"week": "fixture"})
    monkeypatch.setattr(runtime_l5, "model_bytes", lambda obj: b"composed")
    monkeypatch.setattr(runtime_l5, "u_text", lambda obj: "full")
    rt = SimpleNamespace(_slot_encoding=None, _native_writer=object() if writer else None)
    assert runtime_l5.L5Runtime._canonical_text(rt, week) == expected


def test_non_week_and_existing_slot_encoding_preserve_original_paths(monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_CPP_WEEK_COMPOSITION", "1")
    monkeypatch.setattr(runtime_l5, "model_bytes", lambda obj: pytest.fail("unexpected composed path"))
    class Other(BaseModel):
        name: str
    rt = SimpleNamespace(_slot_encoding=None, _native_writer=object())
    assert runtime_l5.L5Runtime._canonical_text(rt, Other(name="ž")) == '{"name":"ž"}'
    rt._slot_encoding = SimpleNamespace(compose=lambda *args: "existing")
    assert runtime_l5.L5Runtime._canonical_text(rt, Other(name="ž")) == "existing"
