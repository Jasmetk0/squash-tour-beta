"""Memory retention policy for private replay projections, not persisted data."""

from types import SimpleNamespace
import weakref

import pytest

from beta_engine.experiment_gen2.runtime_l2 import _prune_slot_projections
from beta_engine.experiment_gen2 import runtime_l5

pytestmark = pytest.mark.pr_critical


class Token:
    pass


def test_prune_slot_projections_keeps_exact_preview_and_live_slot_only():
    state, checkpoint, saved_slot, preview, detached = [Token() for _ in range(5)]
    inputs = (state, checkpoint, Token(), Token(), Token(), Token())
    last = ("saved-head", inputs, preview)
    projections = {
        "last_frozen_slot": last,
        "validated_slot_texts": {"live": saved_slot, "preview": preview, "detached": detached},
    }
    _prune_slot_projections(projections, (saved_slot,), state=state,
                            checkpoint=checkpoint, head="saved-head")
    assert projections["last_frozen_slot"] is last
    assert projections["validated_slot_texts"] == {"live": saved_slot, "preview": preview}
    # Even equal Saved identity is insufficient after the checkpoint changes.
    _prune_slot_projections(projections, (saved_slot,), state=state,
                            checkpoint=Token(), head="saved-head")
    assert "last_frozen_slot" not in projections
    assert projections["validated_slot_texts"] == {"live": saved_slot}


@pytest.mark.parametrize("change", ["state", "checkpoint", "head"])
def test_stale_preview_does_not_pin_old_graph(change):
    state, checkpoint, slot = Token(), Token(), Token()
    inputs = (state, checkpoint, Token(), Token(), Token(), Token())
    slot_ref = weakref.ref(slot)
    projections = {"last_frozen_slot": ("old", inputs, slot),
                   "validated_slot_texts": {"slot": slot}}
    del slot
    current_state = Token() if change == "state" else state
    current_checkpoint = Token() if change == "checkpoint" else checkpoint
    head = "new" if change == "head" else "old"
    _prune_slot_projections(projections, (), state=current_state,
                            checkpoint=current_checkpoint, head=head)
    assert "last_frozen_slot" not in projections
    assert projections["validated_slot_texts"] == {}
    assert slot_ref() is None


def test_l5_prune_scope_limits_encoded_bytes_even_for_live_records(monkeypatch):
    monkeypatch.setattr(runtime_l5, "MAX_L5_RESULT_MATCH_CACHE_BYTES", 10)
    held = [Token() for _ in range(3)]
    payloads = [b"a" * 7, b"b" * 5, b"c" * 4]
    memo = {id(record): (record, payload) for record, payload in zip(held, payloads)}
    runtime = runtime_l5.L5Runtime.__new__(runtime_l5.L5Runtime)
    runtime.state = None
    runtime.cp = SimpleNamespace(events=())
    runtime.head_id = "head"
    runtime._result_fps = {}
    runtime._persist = ({"fingerprints": {}, "tournaments": {}, "result_match_json": memo},
                        {"identity": {}})
    runtime._prune_scope()
    assert list(memo) == [id(held[1]), id(held[2])]
    assert [value[1] for value in memo.values()] == payloads[1:]
    # A single encoding over the retained-byte budget is never kept.
    memo[id(held[0])] = (held[0], b"x" * 11)
    runtime._prune_scope()
    assert not memo


def test_trim_preserves_exact_cached_bytes_when_under_budget(monkeypatch):
    monkeypatch.setattr(runtime_l5, "MAX_L5_RESULT_MATCH_CACHE_BYTES", 8)
    record = Token()
    memo = {id(record): (record, b"12345678")}
    original = memo[id(record)]
    runtime_l5._trim_result_match_cache(memo)
    assert memo[id(record)] is original


def test_evicted_actual_global_result_encodings_recompute_exact_hash(
    tmp_path, prepared_slots_v2, monkeypatch
):
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalTournamentResult, completed_tournaments,
        global_replay_projection_scope, _incremental_result_fingerprint,
        _replay_projections,
    )
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
    from beta_engine.infrastructure.db.models import CalendarPlayerSportingCheckpointModel
    from tests.api.test_calendar_global_slots import copy_database, ApiServer

    # Genuine overlapping v2 Editions through HTTP/SQLite and their actual
    # MatchEngine results, rather than a canonical v4 shape that bypasses
    # GlobalTournamentResult's incremental encoding path.
    path = tmp_path / "evicted-match-encodings.db"
    copy_database(prepared_slots_v2, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        with server.app.state.runtime.repository._session_factory() as session:
            raw = session.get(CalendarPlayerSportingCheckpointModel, ("run", "branch")).payload_json
    results = completed_tournaments(parse_checkpoint_json(raw).events)
    assert results and all(type(value) is GlobalTournamentResult for value in results)

    monkeypatch.setattr(runtime_l5, "MAX_L5_RESULT_MATCH_CACHE_BYTES", 0)
    with global_replay_projection_scope():
        scope = _replay_projections.get()
        for result in results:
            for sporting in (False, True):
                payload = result.model_dump(mode="json")
                if sporting:
                    payload.pop("prepared_awards", None)
                expected = canonical_hash(payload)
                assert _incremental_result_fingerprint(result, scope, sporting) == expected
                memo = scope["result_match_json"]
                assert memo and sum(len(encoded) for _, encoded in memo.values()) > 0
                runtime_l5._trim_result_match_cache(memo)
                assert not memo
                assert _incremental_result_fingerprint(result, scope, sporting) == expected
                assert memo
