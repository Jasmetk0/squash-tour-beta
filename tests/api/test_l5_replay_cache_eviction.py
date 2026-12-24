"""Real Saved v2 overlapping Editions exercise pure encoding recomputation."""

import pytest

from beta_engine.experiment_gen2 import runtime_l5

pytestmark = pytest.mark.smoke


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
