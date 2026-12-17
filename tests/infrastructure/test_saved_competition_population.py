"""Saved competition Health and lifecycle must remain one coupled strict read."""

import hashlib
import json

import pytest

from beta_engine.domain.players.calendar_native_health_transition import (
    advance_native_health_week,
)
from beta_engine.infrastructure.db import player_health_state, player_lifecycle_state
from tests.domain.test_calendar_prospect_admission_bundle import health_for
from tests.infrastructure.test_calendar_native_v4_saved_lifecycle import _signed_fixture
from tests.infrastructure.test_player_health_persistence import _history

pytestmark = pytest.mark.pr_critical


def test_competition_uses_one_lifecycle_and_checks_signed_birth_each_time(monkeypatch):
    # This fixture supplies a stub InitialWorld but uses the real signed birth,
    # Tour, lifecycle and Health history loaders.
    payload, life, _ = _signed_fixture(monkeypatch)
    first = health_for(life[0])
    health = (
        first,
        advance_native_health_week(
            previous_health=first,
            previous_lifecycle=life[0],
            next_lifecycle=life[1],
        ),
    )
    component = player_health_state._component(health)
    payload["content"]["player_health_state"] = component
    original = player_lifecycle_state.load_saved_lifecycle
    calls = []

    def counted(*args, **kwargs):
        loaded = original(*args, **kwargs)
        calls.append(loaded)
        return loaded

    monkeypatch.setattr(player_lifecycle_state, "load_saved_lifecycle", counted)

    def read():
        return player_health_state._load_saved_health_sources(
            payload,
            run_id="r",
            branch_id="b",
            require_population=True,
        )

    _, loaded, saved = read()
    assert loaded == life and saved == health
    assert len(calls) == 1 and calls[0] is loaded
    # Rehash a forged link, so rejecting it requires the coupled owner check,
    # not just the digest of the Health component.
    component["states"][-1]["source_lifecycle_fingerprint"] = "0" * 64
    component["fingerprint"] = hashlib.sha256(
        json.dumps(
            component["states"],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    with pytest.raises(ValueError, match="actual Signed lifecycle"):
        read()
    assert len(calls) == 2 and calls[1] is not loaded


@pytest.mark.parametrize("with_legacy_health", [False, True])
def test_absent_or_legacy_health_only_requires_population_for_competition(
    with_legacy_health,
):
    content = {"player_lifecycle": {"fingerprint": "bad", "states": []}}
    expected = None
    if with_legacy_health:
        expected = _history()
        content["player_health_state"] = player_health_state._component(expected)
    payload = {"content": content}
    scope = {"run_id": "run", "branch_id": "branch"}
    assert player_health_state.load_saved_health(payload, **scope) == expected
    with pytest.raises(
        ValueError, match="Saved player-lifecycle identity or fingerprint"
    ):
        player_health_state._load_saved_health_sources(
            payload,
            **scope,
            require_population=True,
        )
