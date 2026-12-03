"""Build genuine older MatchInputSnapshot generations for stored-replay tests.

The current writer only emits `match_input_snapshot.v11`. Older stored records keep
their original schema identity and hash payload, so a fixture must hash them under
the old generation's rules instead of relabelling a v11 snapshot.
"""
from __future__ import annotations

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches import MatchEngine, MatchInputSnapshot

_SUPPORTED = {"match_input_snapshot.v8", "match_input_snapshot.v10"}


def legacy_match_input_snapshot(
    current: MatchInputSnapshot,
    *,
    schema_version: str,
    match_engine_version: str | None = None,
) -> MatchInputSnapshot:
    """Return `current` re-identified as a hash-valid older generation.

    v10 drops the v11 Health projection; v8 additionally predates protected rally
    rules. Both are validated by the production model on construction.
    """

    if schema_version not in _SUPPORTED:
        raise ValueError(f"unsupported legacy fixture generation {schema_version}")
    engine_version = match_engine_version or current.match_engine_version
    rules = (
        current.effective_rally_rules
        if schema_version == "match_input_snapshot.v10"
        else None
    )
    hash_payload = MatchInputSnapshot._hash_payload(
        schema_version=schema_version,
        match_id=current.match_id,
        simulation_seed=current.simulation_seed,
        match_engine_version=engine_version,
        effective_match_format=current.effective_match_format,
        effective_match_timing=current.effective_match_timing,
        effective_match_stamina=current.effective_match_stamina,
        rally_calibration_profile=current.rally_calibration_profile,
        effective_match_gameplans=current.effective_match_gameplans,
        effective_rally_rules=rules,
        context=current.context,
        unsupported_future_inputs=(),
    )
    payload = current.model_dump(mode="json")
    payload.pop("effective_match_health")
    payload.update(
        schema_version=schema_version,
        match_engine_version=engine_version,
        effective_rally_rules=(
            None if rules is None else rules.model_dump(mode="json")
        ),
        snapshot_hash=MatchInputSnapshot._content_hash(hash_payload),
    )
    return MatchInputSnapshot.model_validate(payload)


def store_legacy_generation_result(
    service,
    *,
    event_id: str,
    match_id: str,
    schema_version: str,
    match_engine_version: str = "match_engine_v10",
) -> MatchInputSnapshot:
    """Rewrite one completed stored match as an older snapshot generation.

    The authoritative logs are regenerated once, here in the fixture, so they are
    anchored to the legacy snapshot hash exactly as the historical writer stored
    them. Replay under test must then read them without any engine rerun.
    """

    registry = service._load_registry()
    package = registry.matches_by_event_id[event_id]
    stored = next(
        match
        for match in package.qualification_matches + package.main_draw_matches
        if match.match_id == match_id
    )
    assert stored.match_input_snapshot is not None
    assert stored.simulated_result is not None
    legacy = legacy_match_input_snapshot(
        stored.match_input_snapshot,
        schema_version=schema_version,
        match_engine_version=match_engine_version,
    )
    result = MatchEngine(rng=DeterministicRng(legacy.simulation_seed)).simulate(
        legacy.context,
        log_anchor_hash=legacy.snapshot_hash,
        effective_match_timing=legacy.effective_match_timing,
        effective_match_stamina=legacy.effective_match_stamina,
        rally_calibration_profile=legacy.rally_calibration_profile,
        effective_match_gameplans=legacy.effective_match_gameplans,
        effective_rally_rules=stored.match_input_snapshot.effective_rally_rules,
    )
    result_fp = service._fingerprint(
        {
            "event_id": event_id,
            "match_id": match_id,
            "match_input_snapshot_hash": legacy.snapshot_hash,
            "result": result.model_dump(mode="json"),
        }
    )
    scoreline = service._scoreline(result.winner_player_id, result.sets)
    stored.match_input_snapshot = legacy
    stored.winner_player_id = result.winner_player_id
    stored.loser_player_id = result.loser_player_id
    stored.scoreline = scoreline
    stored.simulated_result = stored.simulated_result.model_copy(
        update={
            "winner_player_id": result.winner_player_id,
            "loser_player_id": result.loser_player_id,
            "scoreline": scoreline,
            "games": [item.model_dump(mode="json") for item in result.sets],
            "points_summary": {
                "sets_won": result.sets_won,
                "best_of": result.best_of,
                "games_to": result.games_to,
                "win_by": result.win_by,
            },
            "retired": result.retired_player_id is not None,
            "walkover": False,
            "simulation_fingerprint": result_fp,
            "seed": legacy.simulation_seed,
            "rally_log": result.rally_log,
            "timeline_log": result.timeline_log,
            "stamina_log": result.stamina_log,
            "match_log_hash": result.stamina_log.match_log_hash,
            "rally_elapsed_seconds": result.rally_log.rally_elapsed_seconds,
            "match_elapsed_seconds": result.timeline_log.total_elapsed_seconds,
        }
    )
    stored.result_fingerprint = result_fp
    stored.simulation_seed = legacy.simulation_seed
    service._save_registry(registry)
    return legacy
