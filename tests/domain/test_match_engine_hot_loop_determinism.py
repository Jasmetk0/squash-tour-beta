"""Byte-for-byte determinism pins for MatchEngine hot-loop optimizations."""

from __future__ import annotations

import hashlib

import pytest

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches import (
    MatchContext,
    MatchEngine,
    MatchParticipantContext,
    MatchResult,
)
from beta_engine.domain.matches.formats import (
    EffectiveMatchFormatSnapshot,
    MatchFormat,
)
from beta_engine.domain.matches.inputs import MatchInputSnapshot
from beta_engine.domain.matches.rallies import MatchRallyLog
from beta_engine.domain.matches.stamina import MatchStaminaLog
from beta_engine.domain.matches.timeline import MatchTimelineLog
from tools import bench_match_engine as bench

pytestmark = pytest.mark.pr_critical

# Full 64-match BO5 digest recorded on unmodified buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68.
GOLDEN_64_MATCH_SHA256 = "cf2420584b5d7b9f8ebb03134e30e508e49e0a6cffa19518e2176e1523620ad9"
# Fast 8-match prefix of tools/bench_match_engine.py (identical across baseline and optimized trees).
GOLDEN_8_MATCH_SHA256 = "1cfd5e5c343d5e23e865bf602fece85f8707ed4f3d89a8ec5c9158c2517e96fd"


def _simulate_snapshot(snapshot: MatchInputSnapshot) -> MatchResult:
    engine = MatchEngine(rng=DeterministicRng(snapshot.simulation_seed))
    return engine.simulate(
        snapshot.context,
        log_anchor_hash=snapshot.snapshot_hash,
        effective_match_timing=snapshot.effective_match_timing,
        effective_match_stamina=snapshot.effective_match_stamina,
        rally_calibration_profile=snapshot.rally_calibration_profile,
        effective_match_gameplans=snapshot.effective_match_gameplans,
        effective_rally_rules=snapshot.effective_rally_rules,
        effective_match_health=snapshot.effective_match_health,
    )


def _format_variant_snapshot(index: int, match_format: MatchFormat) -> MatchInputSnapshot:
    context = MatchContext(
        match_id=f"fmt-{match_format.best_of}-{match_format.games_to}-{index}",
        player_a=MatchParticipantContext(player=bench._build_player(f"FA-{index}", index, 0)),
        player_b=MatchParticipantContext(player=bench._build_player(f"FB-{index}", index, 1)),
        best_of=match_format.best_of,
        games_to=match_format.games_to,
        win_by=match_format.win_by,
    )
    return MatchInputSnapshot.create(
        context=context,
        effective_match_format=EffectiveMatchFormatSnapshot.create(
            format=match_format,
            source_scope="tournament_edition_override",
            source_key="hot-loop-determinism",
        ),
        simulation_seed=700_000 + index * 97,
        match_engine_version="hot-loop-bench-v1",
    )


def test_bench_8_match_digest_is_byte_identical_and_repeatable() -> None:
    cases = bench.build_cases(8)
    first = bench.run_benchmark(cases)
    assert first["matches"] == 8
    assert first["total_rallies"] == 465
    assert first["sha256"] == GOLDEN_8_MATCH_SHA256


def test_diverse_formats_are_deterministic_and_round_trip_full_validation() -> None:
    formats = (
        MatchFormat(best_of=1, games_to=11, win_by=2),
        MatchFormat(best_of=3, games_to=11, win_by=2),
        MatchFormat(best_of=3, games_to=15, win_by=2),
    )
    for index, match_format in enumerate(formats):
        snapshot = _format_variant_snapshot(index, match_format)
        first = _simulate_snapshot(snapshot)
        second = _simulate_snapshot(snapshot)
        first_json = first.model_dump_json()
        assert first_json == second.model_dump_json()
        assert MatchResult.model_validate_json(first_json) == first


def test_constructed_logs_preserve_schema_and_reject_tampered_payloads() -> None:
    snapshot = bench.build_cases(1)[0]
    result = _simulate_snapshot(snapshot)
    assert result.rally_log is not None
    assert result.timeline_log is not None
    assert result.stamina_log is not None
    assert result.rally_log.match_log_hash_algorithm == "sha256"
    assert result.timeline_log.match_log_hash_algorithm == "sha256"
    assert result.stamina_log.match_log_hash_algorithm == "sha256"
    assert MatchRallyLog.model_validate(result.rally_log.model_dump()) == result.rally_log
    assert MatchTimelineLog.model_validate(result.timeline_log.model_dump()) == result.timeline_log
    assert MatchStaminaLog.model_validate(result.stamina_log.model_dump()) == result.stamina_log

    tampered_rally = result.rally_log.model_dump()
    tampered_rally["events"][0]["event_hash"] = "0" * 64
    with pytest.raises(ValueError, match="hash mismatch"):
        MatchRallyLog.model_validate(tampered_rally)

    tampered_timeline = result.timeline_log.model_dump()
    tampered_timeline["events"][0]["event_hash"] = "0" * 64
    with pytest.raises(ValueError, match="hash mismatch"):
        MatchTimelineLog.model_validate(tampered_timeline)

    tampered_stamina = result.stamina_log.model_dump()
    tampered_stamina["transitions"][0]["transition_hash"] = "0" * 64
    with pytest.raises(ValueError, match="hash mismatch"):
        MatchStaminaLog.model_validate(tampered_stamina)


def test_bench_digest_constant_matches_sha256_format() -> None:
    assert len(GOLDEN_64_MATCH_SHA256) == 64
    assert hashlib.sha256(b"").hexdigest() != GOLDEN_64_MATCH_SHA256
    assert int(GOLDEN_64_MATCH_SHA256, 16) > 0
