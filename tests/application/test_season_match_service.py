from __future__ import annotations

import json
from pathlib import Path

import pytest

from beta_engine.application.season_draw_service import (
    DrawGenerateRequest,
    SeasonDrawService,
)
from beta_engine.application.season_entry_list_service import EntryListGenerateRequest
from beta_engine.application.season_match_service import (
    MatchPackageGenerateRequest,
    MatchSimulateRequest,
    ProgressionCommandRequest,
    SeasonMatchService,
    SimulateRoundRequest,
)
from beta_engine.domain.matches import (
    MatchEngine,
    MatchFormat,
    MatchTimingOverride,
    PlayerRestartTimingProfile,
    RestartIntent,
)
from tests.application.test_season_entry_list_service import (
    first_event_id,
    make_service,
)
from tests.support.legacy_match_snapshot import store_legacy_generation_result


def make_match_service(tmp_path: Path, *, active: bool = True, draw: bool = True) -> tuple[SeasonMatchService, str]:
    entry_service = make_service(tmp_path, calendar=True, active=active)
    event_id = first_event_id(entry_service)
    if active:
        entry_service.generate_entry_list(event_id=event_id, request=EntryListGenerateRequest(seed=123, dry_run=False, overwrite_existing=False))
    draw_service = SeasonDrawService(entry_list_service=entry_service, calendar_service=entry_service.calendar_service, draws_path=tmp_path / "draws.json")
    if active and draw:
        draw_service.generate_draw_package(event_id=event_id, request=DrawGenerateRequest(seed=222, dry_run=False, overwrite_existing=False))
    service = SeasonMatchService(draw_service=draw_service, active_players_service=entry_service.active_players_service, matches_path=tmp_path / "matches.json")
    return service, event_id


def test_missing_prerequisites_block_match_generation(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path / "missing-draw", active=True, draw=False)
    with pytest.raises(ValueError, match="No persisted draw package"):
        service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest())

    service, event_id = make_match_service(tmp_path / "missing-active", active=False, draw=False)
    # Seed a minimal persisted draw path is not possible without active entries, so no draw remains the first hard prerequisite.
    with pytest.raises(ValueError, match="No persisted draw package"):
        service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest())

    service, event_id = make_match_service(tmp_path / "draw-errors", active=True, draw=True)
    registry = service.draw_service._load_registry()
    package = registry.draws_by_event_id[event_id]
    package.validation_errors.append(service.draw_service._issue("error", "synthetic_draw_error", "synthetic", event_id=event_id))
    service.draw_service._save_registry(registry)
    with pytest.raises(ValueError, match="validation errors"):
        service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest())


def test_dry_run_persist_overwrite_and_determinism(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path)

    first = service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=True))
    second = service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=True))
    different = service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=102, dry_run=True))

    assert first.match_package is not None and second.match_package is not None and different.match_package is not None
    assert first.match_package.model_dump() == second.match_package.model_dump()
    assert first.metadata and second.metadata and first.metadata.build_fingerprint == second.metadata.build_fingerprint
    assert different.metadata and different.metadata.build_fingerprint != first.metadata.build_fingerprint
    assert service.get_match_package(event_id=event_id).match_package_exists is False

    persisted = service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    assert persisted.match_package and persisted.match_package.persisted is True
    assert service.get_match_package(event_id=event_id).match_package_exists is True
    with pytest.raises(ValueError, match="already exists"):
        service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    overwritten = service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=102, dry_run=False, overwrite_existing=True))
    assert overwritten.metadata and overwritten.metadata.seed == 102


def test_status_classification_and_warnings(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path)

    package = service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=True)).match_package

    assert package is not None
    matches = package.qualification_matches + package.main_draw_matches
    assert package.summary.total_matches == len(matches)
    assert any(match.status == "pending" and match.top_player_id and match.bottom_player_id for match in matches)
    assert any(match.status == "blocked_waiting_for_sources" for match in matches)
    assert any(issue.code in {"blocked_matches_waiting_for_sources", "qualification_promotion_not_connected"} for issue in package.validation_warnings)
    assert any(issue.code == "ranking_race_not_implemented" for issue in package.validation_warnings)


def test_simulate_selected_next_deterministic_propagates_and_preserves_points(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path)
    service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    active_before = service.active_players_service.get_active_players(season="2000/2001").players
    points_before = {player.player_id: (player.ranking_points, player.race_points) for player in active_before}

    package = service.get_match_package(event_id=event_id).match_package
    assert package is not None
    first_pending = next(match for match in sorted(package.qualification_matches + package.main_draw_matches, key=lambda m: (m.draw_type != "qualification", m.round_number, m.bracket_position)) if match.status == "pending")
    selected = service.simulate_match(event_id=event_id, match_id=first_pending.match_id, request=MatchSimulateRequest(seed=555)).match_package

    assert selected is not None
    completed = next(match for match in selected.qualification_matches + selected.main_draw_matches if match.match_id == first_pending.match_id)
    assert completed.status == "completed"
    assert completed.winner_player_id is not None
    assert completed.loser_player_id is not None
    assert completed.scoreline
    assert completed.result_fingerprint
    assert completed.simulation_seed
    if completed.winner_to_match_id:
      downstream = next(match for match in selected.qualification_matches + selected.main_draw_matches if match.match_id == completed.winner_to_match_id)
      assert completed.winner_player_id in {downstream.top_player_id, downstream.bottom_player_id}

    active_after = service.active_players_service.get_active_players(season="2000/2001").players
    assert {player.player_id: (player.ranking_points, player.race_points) for player in active_after} == points_before



def test_simulate_rejects_non_pending_and_missing_player_match(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path)
    service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    package = service.get_match_package(event_id=event_id).match_package
    assert package is not None
    blocked = next(match for match in package.qualification_matches + package.main_draw_matches if match.status == "blocked_waiting_for_sources")
    with pytest.raises(ValueError, match="not pending"):
        service.simulate_match(event_id=event_id, match_id=blocked.match_id, request=MatchSimulateRequest(seed=1))
    with pytest.raises(ValueError, match="not found"):
        service.simulate_match(event_id=event_id, match_id="missing", request=MatchSimulateRequest(seed=1))


def test_match_timing_override_is_snapshotted_and_replayed(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path / "timing-override")
    service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    package = service.get_match_package(event_id=event_id).match_package
    assert package is not None
    pending = next(
        match
        for match in package.qualification_matches + package.main_draw_matches
        if match.status == "pending" and match.top_player_id and match.bottom_player_id
    )

    result = service.simulate_match(
        event_id=event_id,
        match_id=pending.match_id,
        request=MatchSimulateRequest(
            seed=555,
            timing_override=MatchTimingOverride(
                nominal_game_break_seconds=90,
                player_restart_profiles=(
                    PlayerRestartTimingProfile(
                        player_id=pending.top_player_id,
                        serve_tendency=RestartIntent.ACCELERATE,
                    ),
                    PlayerRestartTimingProfile(
                        player_id=pending.bottom_player_id,
                        return_tendency=RestartIntent.DELAY,
                    ),
                ),
            ),
        ),
    ).match_package

    assert result is not None
    completed = next(
        match
        for match in result.qualification_matches + result.main_draw_matches
        if match.match_id == pending.match_id
    )
    assert completed.match_input_snapshot is not None
    timing = completed.match_input_snapshot.effective_match_timing
    assert timing is not None
    assert timing.nominal_game_break_seconds == 90
    assert timing.source_scope == "match_simulation_override"
    assert completed.simulated_result is not None
    assert completed.simulated_result.timeline_log is not None
    assert all(
        event.elapsed_seconds == 90
        for event in completed.simulated_result.timeline_log.events
        if event.event_type == "GAME_BREAK"
    )
    replay = service.get_match_replay(event_id=event_id, match_id=pending.match_id)
    assert replay.timeline_log == completed.simulated_result.timeline_log


def test_simulate_next_completes_first_pending_and_is_replay_deterministic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service_a, event_id_a = make_match_service(tmp_path / "a")
    service_b, event_id_b = make_match_service(tmp_path / "b")
    service_a.generate_match_package(event_id=event_id_a, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    service_b.generate_match_package(event_id=event_id_b, request=MatchPackageGenerateRequest(seed=101, dry_run=False))

    a = service_a.simulate_next_match(event_id=event_id_a, request=MatchSimulateRequest(seed=777)).match_package
    b = service_b.simulate_next_match(event_id=event_id_b, request=MatchSimulateRequest(seed=777)).match_package

    assert a is not None and b is not None
    a_completed = next(match for match in a.qualification_matches + a.main_draw_matches if match.status == "completed")
    b_completed = next(match for match in b.qualification_matches + b.main_draw_matches if match.status == "completed")
    assert a_completed.model_dump() == b_completed.model_dump()
    assert a_completed.match_input_snapshot is not None
    assert a_completed.match_input_snapshot.snapshot_hash
    assert a_completed.match_input_snapshot.schema_version == "match_input_snapshot.v11"
    health = a_completed.match_input_snapshot.effective_match_health
    assert health is not None
    assert health.numeric_effect_applied is False
    assert tuple(profile.player_id for profile in health.player_profiles) == (
        a_completed.top_player_id,
        a_completed.bottom_player_id,
    )
    assert a_completed.match_input_snapshot.effective_rally_rules is not None
    assert a_completed.match_input_snapshot.effective_rally_rules.resolver_version == "pre_alpha_rules_v1"
    assert a_completed.match_input_snapshot.rally_calibration_profile is not None
    assert a_completed.match_input_snapshot.rally_calibration_profile.calibration_version == "pre_alpha_control_v1"
    assert a_completed.match_input_snapshot.effective_match_gameplans is not None
    assert a_completed.match_input_snapshot.effective_match_gameplans.calibration_version == "pre_alpha_gameplan_v1"
    assert a_completed.match_input_snapshot.effective_match_timing is not None
    assert a_completed.match_input_snapshot.effective_match_timing.nominal_game_break_seconds == 120
    assert a_completed.match_input_snapshot.simulation_seed == a_completed.simulation_seed
    assert a_completed.match_input_snapshot.context.player_a.player.player_id == a_completed.top_player_id
    assert a_completed.match_input_snapshot.context.player_b.player.player_id == a_completed.bottom_player_id
    assert a_completed.result_fingerprint == b_completed.result_fingerprint
    assert a_completed.simulated_result is not None
    assert a_completed.simulated_result.rally_log is not None
    assert a_completed.simulated_result.rally_log.schema_version == "match_rally_log.v6"
    assert all(rally.control_trace is not None for rally in a_completed.simulated_result.rally_log.events)
    assert all(rally.gameplan_context is not None for rally in a_completed.simulated_result.rally_log.events)
    assert a_completed.simulated_result.timeline_log is not None
    assert a_completed.simulated_result.stamina_log is not None
    assert (
        a_completed.simulated_result.rally_log.input_snapshot_hash
        == a_completed.match_input_snapshot.snapshot_hash
    )
    assert a_completed.simulated_result.timeline_log.input_snapshot_hash == a_completed.match_input_snapshot.snapshot_hash
    assert (
        a_completed.simulated_result.match_log_hash
        == a_completed.simulated_result.stamina_log.match_log_hash
    )
    assert (
        a_completed.simulated_result.stamina_log.timeline_log_hash
        == a_completed.simulated_result.timeline_log.match_log_hash
    )
    assert a_completed.simulated_result.match_elapsed_seconds == a_completed.simulated_result.timeline_log.total_elapsed_seconds
    assert a_completed.simulated_result.match_elapsed_seconds > a_completed.simulated_result.rally_elapsed_seconds

    def fail_if_rng_is_rerun(*args: object, **kwargs: object) -> None:
        raise AssertionError("stored replay must not rerun MatchEngine")

    monkeypatch.setattr("beta_engine.application.season_match_service.MatchEngine.simulate", fail_if_rng_is_rerun)
    replay = service_a.get_match_replay(
        event_id=event_id_a, match_id=a_completed.match_id
    )
    assert replay.verified is True
    assert replay.rng_rerun is False
    assert replay.replay_source == "stored_authoritative_events"
    assert replay.rally_log == a_completed.simulated_result.rally_log
    assert replay.timeline_log == a_completed.simulated_result.timeline_log
    assert replay.stamina_log == a_completed.simulated_result.stamina_log


@pytest.mark.pr_critical
def test_match_replay_cursor_navigates_stored_rallies_without_rng_rerun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, event_id = make_match_service(tmp_path / "replay-cursor")
    service.generate_match_package(
        event_id=event_id,
        request=MatchPackageGenerateRequest(seed=101, dry_run=False),
    )
    package = service.simulate_next_match(
        event_id=event_id,
        request=MatchSimulateRequest(seed=777),
    ).match_package
    assert package is not None
    completed = next(
        match
        for match in package.qualification_matches + package.main_draw_matches
        if match.status == "completed"
    )
    assert completed.simulated_result is not None
    assert completed.simulated_result.rally_log is not None
    total = len(completed.simulated_result.rally_log.events)
    assert total > 1

    def fail_if_rng_is_rerun(*args: object, **kwargs: object) -> None:
        raise AssertionError("replay cursor must never rerun MatchEngine")

    monkeypatch.setattr(
        "beta_engine.application.season_match_service.MatchEngine.simulate",
        fail_if_rng_is_rerun,
    )

    first = service.get_match_replay_cursor(
        event_id=event_id,
        match_id=completed.match_id,
        rally_index=1,
    )
    assert first.read_only is True
    assert first.rng_rerun is False
    assert first.navigation.at_start is True
    assert first.navigation.previous_rally_index is None
    assert first.navigation.next_rally_index == 2
    assert first.rally["rally_index"] == 1

    last = service.get_match_replay_cursor(
        event_id=event_id,
        match_id=completed.match_id,
        rally_index=total,
    )
    assert last.navigation.at_end is True
    assert last.navigation.next_rally_index is None
    assert last.navigation.previous_rally_index == total - 1
    assert last.rally["post_rally_state"]["match_complete"] is True

    with pytest.raises(ValueError, match="rally_index must be between"):
        service.get_match_replay_cursor(
            event_id=event_id,
            match_id=completed.match_id,
            rally_index=total + 1,
        )


def _completed_stored_match(tmp_path: Path, name: str):
    service, event_id = make_match_service(tmp_path / name)
    service.generate_match_package(
        event_id=event_id,
        request=MatchPackageGenerateRequest(seed=101, dry_run=False),
    )
    package = service.simulate_next_match(
        event_id=event_id, request=MatchSimulateRequest(seed=777)
    ).match_package
    assert package is not None
    completed = next(
        match
        for match in package.qualification_matches + package.main_draw_matches
        if match.status == "completed"
    )
    return service, event_id, completed


def _reopened(service: SeasonMatchService) -> SeasonMatchService:
    """A fresh service instance that only shares the persisted files."""

    return SeasonMatchService(
        draw_service=service.draw_service,
        active_players_service=service.active_players_service,
        matches_path=service.matches_path,
    )


def _forbid_match_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_if_rng_is_rerun(*args: object, **kwargs: object) -> None:
        raise AssertionError("stored replay must not rerun MatchEngine")

    monkeypatch.setattr(MatchEngine, "simulate", fail_if_rng_is_rerun)
    monkeypatch.setattr(MatchEngine, "simulate_next_rally", fail_if_rng_is_rerun)


def _stored_match_json(path: Path, event_id: str, match_id: str) -> dict:
    package = json.loads(path.read_bytes())["matches_by_event_id"][event_id]
    return next(
        match
        for match in package["qualification_matches"] + package["main_draw_matches"]
        if match["match_id"] == match_id
    )


@pytest.mark.pr_critical
def test_fresh_v11_match_reopens_in_new_service_and_replays_stored_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, event_id, completed = _completed_stored_match(tmp_path, "fresh-v11")
    stored_bytes = service.matches_path.read_bytes()
    raw = _stored_match_json(service.matches_path, event_id, completed.match_id)
    # The strict Health tuples are persisted as JSON arrays; reading must accept them.
    assert raw["match_input_snapshot"]["schema_version"] == "match_input_snapshot.v11"
    assert isinstance(
        raw["match_input_snapshot"]["effective_match_health"]["player_profiles"], list
    )
    _forbid_match_engine(monkeypatch)

    reopened = _reopened(service)
    package = reopened.get_match_package(event_id=event_id).match_package
    assert package is not None
    reloaded = next(
        match
        for match in package.qualification_matches + package.main_draw_matches
        if match.match_id == completed.match_id
    )
    assert reloaded.model_dump(mode="json") == completed.model_dump(mode="json")

    replay = reopened.get_match_replay(event_id=event_id, match_id=completed.match_id)
    assert replay.verified is True and replay.rng_rerun is False
    assert replay.match_input_snapshot.snapshot_hash == completed.match_input_snapshot.snapshot_hash
    assert replay.match_input_snapshot.effective_match_health == (
        completed.match_input_snapshot.effective_match_health
    )
    assert replay.rally_log == completed.simulated_result.rally_log
    assert replay.timeline_log == completed.simulated_result.timeline_log
    assert replay.stamina_log == completed.simulated_result.stamina_log
    cursor = reopened.get_match_replay_cursor(
        event_id=event_id, match_id=completed.match_id, rally_index=1
    )
    assert cursor.rng_rerun is False and cursor.rally["rally_index"] == 1

    # Reading never rewrites, and a load/save round trip reproduces the exact bytes.
    assert service.matches_path.read_bytes() == stored_bytes
    reopened._save_registry(reopened._load_registry())
    assert service.matches_path.read_bytes() == stored_bytes


@pytest.mark.pr_critical
def test_existing_v10_record_reopens_and_replays_without_rerun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, event_id, completed = _completed_stored_match(tmp_path, "legacy-v10")
    legacy = store_legacy_generation_result(
        service,
        event_id=event_id,
        match_id=completed.match_id,
        schema_version="match_input_snapshot.v10",
    )
    legacy_json = _stored_match_json(service.matches_path, event_id, completed.match_id)
    assert legacy_json["match_input_snapshot"]["schema_version"] == "match_input_snapshot.v10"
    assert legacy_json["match_input_snapshot"]["effective_match_health"] is None

    # A later write that re-saves the whole package must leave the old record untouched.
    later = _reopened(service).process_byes(
        event_id=event_id, request=ProgressionCommandRequest(seed=778)
    )
    assert later.match_package is not None
    assert _stored_match_json(service.matches_path, event_id, completed.match_id) == legacy_json
    stored_bytes = service.matches_path.read_bytes()
    _forbid_match_engine(monkeypatch)

    replay = _reopened(service).get_match_replay(
        event_id=event_id, match_id=completed.match_id
    )
    assert replay.verified is True and replay.rng_rerun is False
    assert replay.match_input_snapshot.schema_version == "match_input_snapshot.v10"
    assert replay.match_input_snapshot.effective_match_health is None
    assert replay.match_input_snapshot.snapshot_hash == legacy.snapshot_hash
    assert replay.rally_log.schema_version == "match_rally_log.v6"
    assert replay.rally_log.input_snapshot_hash == legacy.snapshot_hash
    last = _reopened(service).get_match_replay_cursor(
        event_id=event_id,
        match_id=completed.match_id,
        rally_index=len(replay.rally_log.events),
    )
    assert last.navigation.at_end is True
    assert service.matches_path.read_bytes() == stored_bytes
    reopened = _reopened(service)
    reopened._save_registry(reopened._load_registry())
    assert service.matches_path.read_bytes() == stored_bytes


@pytest.mark.pr_critical
def test_pre_rules_snapshot_paired_with_current_rally_log_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, event_id, completed = _completed_stored_match(tmp_path, "mixed-generation")
    store_legacy_generation_result(
        service,
        event_id=event_id,
        match_id=completed.match_id,
        schema_version="match_input_snapshot.v8",
    )
    stored_bytes = service.matches_path.read_bytes()
    _forbid_match_engine(monkeypatch)

    with pytest.raises(ValueError, match="generations do not agree"):
        _reopened(service).get_match_replay(
            event_id=event_id, match_id=completed.match_id
        )
    with pytest.raises(ValueError, match="generations do not agree"):
        _reopened(service).get_match_replay_cursor(
            event_id=event_id, match_id=completed.match_id, rally_index=1
        )
    assert service.matches_path.read_bytes() == stored_bytes


def _set_snapshot_schema(match: dict, value: str) -> None:
    match["match_input_snapshot"]["schema_version"] = value


def _set_snapshot_seed(match: dict, value: int) -> None:
    match["match_input_snapshot"]["simulation_seed"] += value


def _set_rally_event_hash(match: dict, value: str) -> None:
    match["simulated_result"]["rally_log"]["events"][0]["event_hash"] = value


@pytest.mark.pr_critical
@pytest.mark.parametrize(
    ("mutate", "value", "message"),
    [
        # Unknown future generation: refused, never coerced to a known one.
        (_set_snapshot_schema, "match_input_snapshot.v12", "schema_version"),
        # v11 content relabelled as v10 keeps a Health projection v10 cannot carry.
        (_set_snapshot_schema, "match_input_snapshot.v10", "cannot contain Health projection"),
        (_set_snapshot_seed, 1, "match input snapshot hash mismatch"),
        (_set_rally_event_hash, "0" * 64, "rally event hash mismatch"),
    ],
    ids=["future-v12", "relabelled-v10", "snapshot-hash", "rally-event-hash"],
)
def test_incompatible_or_tampered_stored_bytes_are_rejected_on_reopen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutate, value, message
) -> None:
    service, event_id, completed = _completed_stored_match(tmp_path, "tampered")
    registry = json.loads(service.matches_path.read_bytes())
    package = registry["matches_by_event_id"][event_id]
    stored = next(
        match
        for match in package["qualification_matches"] + package["main_draw_matches"]
        if match["match_id"] == completed.match_id
    )
    mutate(stored, value)
    tampered = (json.dumps(registry, indent=2) + "\n").encode("utf-8")
    service.matches_path.write_bytes(tampered)
    _forbid_match_engine(monkeypatch)

    reopened = _reopened(service)
    with pytest.raises(ValueError, match=message):
        reopened.get_match_package(event_id=event_id)
    with pytest.raises(ValueError, match=message):
        reopened.get_match_replay(event_id=event_id, match_id=completed.match_id)
    assert service.matches_path.read_bytes() == tampered


def test_match_package_stores_effective_format_with_nearest_override_provenance(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path / "format-snapshots")
    result = service.generate_match_package(
        event_id=event_id,
        request=MatchPackageGenerateRequest(
            seed=101,
            dry_run=False,
            tournament_edition_match_format=MatchFormat(best_of=1, games_to=7, win_by=1),
            phase_match_formats={"main": MatchFormat(best_of=3, games_to=9, win_by=2)},
            round_match_formats={"main:2": MatchFormat(best_of=5, games_to=15, win_by=2)},
        ),
    )

    assert result.match_package is not None
    qualification = result.match_package.qualification_matches[0]
    main_round_one = next(match for match in result.match_package.main_draw_matches if match.round_number == 1)
    main_round_two = next(match for match in result.match_package.main_draw_matches if match.round_number == 2)

    assert qualification.effective_match_format.format == MatchFormat(best_of=1, games_to=7, win_by=1)
    assert qualification.effective_match_format.source_scope == "tournament_edition_override"
    assert main_round_one.effective_match_format.format == MatchFormat(best_of=3, games_to=9, win_by=2)
    assert main_round_one.effective_match_format.source_scope == "phase_override"
    assert main_round_two.effective_match_format.format == MatchFormat(best_of=5, games_to=15, win_by=2)
    assert main_round_two.effective_match_format.source_scope == "round_override"

    pending = next(match for match in result.match_package.main_draw_matches if match.round_number == 1 and match.status == "pending" and match.top_player_id and match.bottom_player_id)
    simulated = service.simulate_match(event_id=event_id, match_id=pending.match_id, request=MatchSimulateRequest(seed=987)).match_package
    assert simulated is not None
    completed = next(match for match in simulated.main_draw_matches if match.match_id == pending.match_id)
    assert completed.simulated_result is not None
    assert completed.simulated_result.points_summary["best_of"] == 3
    assert completed.simulated_result.points_summary["games_to"] == 9
    assert completed.simulated_result.points_summary["win_by"] == 2


def test_completed_match_locks_package_format_against_overwrite(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path / "format-lock")
    service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    service.simulate_next_match(event_id=event_id, request=MatchSimulateRequest(seed=777))

    with pytest.raises(ValueError, match="format is locked"):
        service.generate_match_package(
            event_id=event_id,
            request=MatchPackageGenerateRequest(
                seed=102,
                dry_run=False,
                overwrite_existing=True,
                tournament_edition_match_format=MatchFormat(best_of=3, games_to=11, win_by=2),
            ),
        )

def test_process_byes_refresh_and_status_are_idempotent(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path / "progression-byes")
    service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    registry = service._load_registry()
    package = registry.matches_by_event_id[event_id]
    bye = next(match for match in package.qualification_matches if match.status == "bye_auto_advance_pending")
    target = next(match for match in package.qualification_matches if match.match_id == bye.winner_to_match_id)
    bye.top_player_id = "P001"
    bye.top_player_name = "Player One"
    bye.top_country_code = "EGY"
    target.bottom_player_id = "P002"
    target.bottom_player_name = "Player Two"
    target.bottom_country_code = "ENG"
    service._save_registry(registry)

    result = service.process_byes(event_id=event_id, request=ProgressionCommandRequest(seed=202))
    completed = next(match for match in result.match_package.qualification_matches if match.match_id == bye.match_id)
    downstream = next(match for match in result.match_package.qualification_matches if match.match_id == target.match_id)

    assert completed.status == "completed"
    assert completed.winner_player_id == "P001"
    assert completed.scoreline == "BYE"
    assert completed.result_notes == "automatic BYE advance"
    assert downstream.top_player_id == "P001"
    assert downstream.bottom_player_id == "P002"
    assert downstream.status == "pending"

    again = service.process_byes(event_id=event_id, request=ProgressionCommandRequest(seed=202))
    assert completed.model_dump() == next(match for match in again.match_package.qualification_matches if match.match_id == bye.match_id).model_dump()
    assert not again.changed_match_ids


def test_promote_qualifiers_is_idempotent_and_refreshes_main_placeholder(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path / "progression-promote")
    service.generate_match_package(event_id=event_id, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    draw_registry = service.draw_service._load_registry()
    draw_package = draw_registry.draws_by_event_id[event_id]
    draw_package.main_draw.qualifier_placeholders = draw_package.main_draw.qualifier_placeholders[:1]
    service.draw_service._save_registry(draw_registry)
    registry = service._load_registry()
    package = registry.matches_by_event_id[event_id]
    final = max(package.qualification_matches, key=lambda match: match.round_number)
    final.top_player_id = "P003"
    final.top_player_name = "Qualifier One"
    final.top_country_code = "EGY"
    final.bottom_player_id = "P004"
    final.bottom_player_name = "Qualifier Two"
    final.bottom_country_code = "ENG"
    final.winner_player_id = "P003"
    final.loser_player_id = "P004"
    final.status = "completed"
    final.scoreline = "11-5, 11-5, 11-5"
    service._save_registry(registry)

    result = service.promote_qualifiers(event_id=event_id, request=ProgressionCommandRequest(seed=303))
    main_match = next(match for match in result.match_package.main_draw_matches if match.top_player_id == "P003" or match.bottom_player_id == "P003")

    assert result.promoted_player_ids == ["P003"]
    assert result.progression_status.qualification_winners_promoted is True
    assert main_match.status == "pending"
    assert "qualifier promoted" in (main_match.result_notes or "")

    again = service.promote_qualifiers(event_id=event_id, request=ProgressionCommandRequest(seed=303))
    assert again.promoted_player_ids == []
    assert not again.validation_errors

    registry = service._load_registry()
    package = registry.matches_by_event_id[event_id]
    conflict = next(match for match in package.main_draw_matches if match.match_id == main_match.match_id)
    if conflict.top_player_id == "P003":
        conflict.top_player_id = "P999"
    else:
        conflict.bottom_player_id = "P999"
    package.metadata.qualification_winners_promoted = False
    service._save_registry(registry)
    conflicted = service.promote_qualifiers(event_id=event_id, request=ProgressionCommandRequest(seed=303))
    assert any(issue.code == "qualifier_placeholder_conflict" for issue in conflicted.validation_errors)


def test_simulate_round_deterministic_propagates_and_preserves_points(tmp_path: Path) -> None:
    service_a, event_id_a = make_match_service(tmp_path / "round-a")
    service_b, event_id_b = make_match_service(tmp_path / "round-b")
    service_a.generate_match_package(event_id=event_id_a, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    service_b.generate_match_package(event_id=event_id_b, request=MatchPackageGenerateRequest(seed=101, dry_run=False))
    before = {p.player_id: (p.ranking_points, p.race_points) for p in service_a.active_players_service.get_active_players(season="2000/2001").players}

    request = SimulateRoundRequest(seed=404, draw_type="main", round_number=1)
    result_a = service_a.simulate_round(event_id=event_id_a, request=request)
    result_b = service_b.simulate_round(event_id=event_id_b, request=request)

    completed_a = [match for match in result_a.match_package.main_draw_matches if match.round_number == 1 and match.status == "completed"]
    completed_b = [match for match in result_b.match_package.main_draw_matches if match.round_number == 1 and match.status == "completed"]
    assert completed_a
    assert [match.model_dump() for match in completed_a] == [match.model_dump() for match in completed_b]
    assert all(match.winner_player_id for match in completed_a)
    after = {p.player_id: (p.ranking_points, p.race_points) for p in service_a.active_players_service.get_active_players(season="2000/2001").players}
    assert after == before


@pytest.mark.smoke
def test_post_draw_replacement_shortcut_fails_closed_without_mutation(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path)
    draw_before = service.draw_service.get_draw_package(event_id=event_id).draw_package
    assert draw_before is not None
    draw_dump = draw_before.model_dump(mode="json")
    concrete_slot = next(
        slot
        for slot in draw_before.main_draw.slots
        if slot.player_id is not None
        and not slot.is_bye
        and not slot.is_qualifier_placeholder
    )
    assert concrete_slot.player_id is not None

    with pytest.raises(
        ValueError,
        match="Canonical post-draw replacement is not implemented",
    ):
        service.record_late_replacement(
            event_id=event_id,
            withdrawn_player_id=concrete_slot.player_id,
        )

    assert service.get_late_replacements(event_id=event_id) == ()
    draw_after = service.draw_service.get_draw_package(event_id=event_id).draw_package
    assert draw_after is not None
    assert draw_after.model_dump(mode="json") == draw_dump

    package = service.generate_match_package(
        event_id=event_id,
        request=MatchPackageGenerateRequest(seed=1401, dry_run=False),
    ).match_package
    assert package is not None
    assert package.frozen_late_replacements == []
    assert package.metadata.late_replacements_fingerprint is None
    assert concrete_slot.player_id in {
        player_id
        for match in package.main_draw_matches
        for player_id in (match.top_player_id, match.bottom_player_id)
        if player_id is not None
    }


def test_post_draw_replacement_stays_locked_after_match_package(tmp_path: Path) -> None:
    service, event_id = make_match_service(tmp_path)
    draw = service.draw_service.get_draw_package(event_id=event_id).draw_package
    assert draw is not None
    withdrawn = next(
        slot.player_id
        for slot in draw.main_draw.slots
        if slot.player_id is not None
        and not slot.is_bye
        and not slot.is_qualifier_placeholder
    )
    service.generate_match_package(
        event_id=event_id,
        request=MatchPackageGenerateRequest(seed=1402, dry_run=False),
    )
    with pytest.raises(ValueError, match="locked after the MatchPackage"):
        service.record_late_replacement(
            event_id=event_id,
            withdrawn_player_id=withdrawn,
        )

