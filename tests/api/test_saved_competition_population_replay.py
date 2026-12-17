"""Real W52 Saved competition: decode the exact HEAD population once per replay."""

import json
from unittest.mock import patch

import pytest

from beta_engine.api.deps import build_runtime
from beta_engine.infrastructure.db import (
    calendar_native_competition,
    calendar_sporting_checkpoint,
    initial_world_state,
    player_health_state,
    player_lifecycle_state,
)
from beta_engine.infrastructure.db.models import (
    BranchSavedRevisionModel,
    RunBranchModel,
)
from tests.api.test_calendar_global_slots import copy_database

pytestmark = pytest.mark.smoke


def test_competition_replay_uses_one_head_lifecycle_and_world_parse(
    tmp_path,
    prepared_slots,
    monkeypatch,
):
    path = tmp_path / "population.db"
    copy_database(prepared_slots, path)
    repo = build_runtime(database_url=f"sqlite:///{path}").repository
    with repo._session_factory() as session:
        branch = session.get(RunBranchModel, "branch")
        row = session.get(BranchSavedRevisionModel, branch.saved_head_revision_id)
        raw = row.payload_json  # Logical text for inline and Saved v2 storage.
    payload = json.loads(raw)
    checkpoint = calendar_sporting_checkpoint.parse_checkpoint_json(
        json.dumps(payload["content"]["calendar_player_sporting_checkpoint"]["state"])
    )
    load = player_lifecycle_state.load_saved_lifecycle
    head_reads = []

    def counted(source, **kwargs):
        if source is payload:
            head_reads.append(source)
        return load(source, **kwargs)

    # Count the World parse only during this HEAD population read. The separate
    # historical root replay keeps its own strict validation.
    original = player_health_state._load_saved_health_sources
    parses = []

    def observe(source, **kwargs):
        if source is not payload:
            return original(source, **kwargs)
        with patch.object(
            initial_world_state,
            "parse_initial_world_json",
            wraps=initial_world_state.parse_initial_world_json,
        ) as parse:
            result = original(source, **kwargs)
            parses.append(parse.call_count)
            return result

    monkeypatch.setattr(player_lifecycle_state, "load_saved_lifecycle", counted)
    monkeypatch.setattr(player_health_state, "_load_saved_health_sources", observe)
    calendar_native_competition.verify_competition_payload(payload, checkpoint)
    assert len(head_reads) == 1
    assert parses == [1]
    assert payload == json.loads(raw)
