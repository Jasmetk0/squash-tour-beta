"""Deterministic whole-pipeline Gen II L5 scalability harness.

Measures wall time, peak ``tracemalloc`` bytes, SQLite+WAL sizes (before and
after ``PRAGMA wal_checkpoint(TRUNCATE)``), cold-reopen cost, and a combined
SHA-256 digest across:

1. ``sporting``: ``weekly_player_development_update`` + ``between_week_state_update``
2. ``ranking``: chained ``calculate_official_ranking`` across weeks
3. ``matches``: real ``MatchEngine`` BO5 simulation using ``DeterministicRng``
4. ``canonical_records``: ``model_bytes`` + ``model_bytes_and_core`` in ``replay_value_scope``
5. ``l5store_write``: real SQLite WAL ``L5Store`` blob + revision writes
6. ``l5store_cold_reopen``: close, reopen, ``model_validate_json``, ``StreamShare``

Usage:
    PYTHONHASHSEED=0 PYTHONPATH=src python3 tools/bench_gen2_scale_pipeline.py
    PYTHONHASHSEED=0 PYTHONPATH=src python3 tools/bench_gen2_scale_pipeline.py --players 1040 --weeks 5 --matches-per-week 8 --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
import tracemalloc
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    # Append (never insert at 0) so caller-supplied PYTHONPATH overlays take precedence.
    sys.path.append(str(ROOT / "src"))

from beta_engine.core import DeterministicRng
from beta_engine.core.types import SeedScope
from beta_engine.domain.canonical_records import model_bytes, model_bytes_and_core
from beta_engine.domain.matches import (
    MatchContext,
    MatchEngine,
    MatchParticipantContext,
)
from beta_engine.domain.matches.control import RallyCalibrationProfile
from beta_engine.domain.matches.gameplans import (
    EffectiveMatchGameplanSnapshot,
    GameplanStrategy,
    GameplanTimeHorizon,
)
from beta_engine.domain.matches.stamina import (
    EffectiveMatchStaminaSnapshot,
    StaminaBarProfile,
)
from beta_engine.domain.players import HiddenCareerTraits, Player
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import (
    CompetitiveMatchCount,
    CompletedWeekSportingContext,
    DevelopmentTiming,
    PlayerDevelopmentPolicy,
    PlayerSportingRecord,
    PlayerSportingWeekState,
    between_week_state_update,
    weekly_player_development_update,
)
from beta_engine.domain.rankings.official import (
    DisciplinaryZero,
    OfficialRankingPlayer,
    OfficialRankingPolicy,
    OfficialRankingResult,
    OfficialRankingSnapshot,
    RankingWeek,
    calculate_official_ranking,
)
from beta_engine.domain.replay_scope import replay_value_scope
from beta_engine.experiment_gen2.intern import StreamShare
from beta_engine.experiment_gen2.l5store import HEADER_L5, L5Store

RUN_ID = "scale-harness-run"
BRANCH_ID = "scale-harness-branch"
ROOT_SEED = 20261219
RESULTS_PER_PLAYER = 15
TIMINGS: tuple[DevelopmentTiming, ...] = ("Early Bloomer", "Standard", "Late Bloomer")
STYLES = ("tempo-controller", "attacking", "retrieving", "counter-punching", "front-court")
ARCHETYPES = (
    "all-court tactician",
    "explosive shotmaker",
    "durable grinder",
    "quick interceptor",
    "late-blooming worker",
)
GROWTH_CURVES = ("early", "balanced", "late")


@dataclass(frozen=True)
class ScaleConfig:
    players: int = 1040
    weeks: int = 5
    matches_per_week: int = 16


@dataclass(frozen=True)
class PhaseMetric:
    wall_ms: float
    peak_bytes: int


@dataclass(frozen=True)
class SportingFixture:
    initial_state: PlayerSportingWeekState
    player_ages: dict[str, int]
    contexts: tuple[CompletedWeekSportingContext, ...]
    policy: PlayerDevelopmentPolicy


@dataclass(frozen=True)
class RankingFixture:
    policy: OfficialRankingPolicy
    players: tuple[OfficialRankingPlayer, ...]
    results: tuple[OfficialRankingResult, ...]
    zeros: tuple[DisciplinaryZero, ...]


@dataclass(frozen=True)
class MatchCase:
    week: int
    match_id: str
    context: MatchContext
    stamina: EffectiveMatchStaminaSnapshot
    gameplans: EffectiveMatchGameplanSnapshot
    calibration: RallyCalibrationProfile
    rng: DeterministicRng


@dataclass(frozen=True)
class StoreResult:
    sporting_digests: tuple[str, ...]
    ranking_digests: tuple[str, ...]
    match_digests: tuple[str, ...]
    revision_roots: tuple[str, ...]
    sizes: dict[str, int]
    writer_counters: dict[str, int]


@dataclass(frozen=True)
class PipelineOutputs:
    sporting_states: tuple[PlayerSportingWeekState, ...]
    ranking_snapshots: tuple[OfficialRankingSnapshot, ...]
    match_jsons: tuple[str, ...]
    canonical_digests: tuple[str, ...]


@dataclass(frozen=True)
class PhaseTimer:
    started_at: float

    @classmethod
    def start(cls) -> PhaseTimer:
        tracemalloc.start()
        return cls(started_at=time.perf_counter())

    def stop(self) -> PhaseMetric:
        wall_ms = (time.perf_counter() - self.started_at) * 1000.0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        return PhaseMetric(wall_ms=round(wall_ms, 3), peak_bytes=peak)


def _week(ordinal_1based: int) -> RankingWeek:
    idx = ordinal_1based - 1
    return RankingWeek(season_index=idx // 61, week=(idx % 61) + 1)


def _seed_int(label: str, modulo: int) -> int:
    digest = hashlib.blake2b(label.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % modulo


def _clamp(value: int, low: int = 1, high: int = 99) -> int:
    return max(low, min(high, value))


def _file_size(path: Path) -> int:
    return path.stat().st_size if path.exists() else 0


def _build_sporting_player(index: int) -> PlayerSportingRecord:
    pid = f"P-{index:04d}"
    base = 70 + _seed_int(f"base:{pid}", 80)
    attrs = tuple(
        (name, _clamp(base + _seed_int(f"{pid}:{name}", 21) - 10, 0, 200))
        for name in CANONICAL_PLAYER_ATTRIBUTES
    )
    form_norm = 80 + _seed_int(f"norm:{pid}", 60)
    form_offset = _seed_int(f"foff:{pid}", 61) - 30
    return PlayerSportingRecord(
        player_id=pid,
        attributes=attrs,
        potential_ovr=min(200, base + 20),
        potential_identity=f"pot:{pid}",
        potential_provenance="scale-harness",
        development_timing=TIMINGS[index % 3],
        current_form=_clamp(form_norm + form_offset, 0, 200),
        long_term_form_norm=form_norm,
        match_sharpness=40 + _seed_int(f"sharp:{pid}", 61),
        long_term_fatigue=_seed_int(f"fat:{pid}", 55),
    )


def _build_sporting_context(
    week_num: int, players: tuple[PlayerSportingRecord, ...]
) -> CompletedWeekSportingContext:
    counts = tuple(
        CompetitiveMatchCount(
            player_id=p.player_id,
            count=_seed_int(f"mc:{week_num}:{p.player_id}", 4),
        )
        for p in players
    )
    return CompletedWeekSportingContext(
        run_id=RUN_ID,
        branch_id=BRANCH_ID,
        completed_week=_week(week_num),
        competitive_match_counts=counts,
        source_fingerprints=(f"scale-src-{week_num:02d}",),
        provenance="scale-harness-context",
    )


def _build_sporting_fixture(config: ScaleConfig) -> SportingFixture:
    players = tuple(_build_sporting_player(i) for i in range(config.players))
    player_ages = {p.player_id: 17 + (i % 18) for i, p in enumerate(players)}
    policy = PlayerDevelopmentPolicy(
        policy_id="scale-weekly-dev.v1",
        weekly_change_basis_points=120,
        form_influence_basis_points=15,
        form_regression_divisor=6,
        inactive_sharpness_decay=2,
        fatigue_recovery=5,
    )
    initial = PlayerSportingWeekState(
        run_id=RUN_ID,
        branch_id=BRANCH_ID,
        week=_week(1),
        players=players,
        effective_development_policy=policy,
        completed_context_fingerprint="scale-bootstrap",
        source_initial_world_fingerprint="scale-world",
        stage_provenance="scale-init",
    )
    contexts = tuple(
        _build_sporting_context(w, players) for w in range(1, config.weeks + 1)
    )
    return SportingFixture(
        initial_state=initial,
        player_ages=player_ages,
        contexts=contexts,
        policy=policy,
    )


def _build_player_results(index: int, pid: str) -> list[OfficialRankingResult]:
    out: list[OfficialRankingResult] = []
    for slot in range(RESULTS_PER_PLAYER):
        completed = 1 + ((index + slot * 4) % 58)
        published = completed + 1
        out.append(
            OfficialRankingResult(
                edition_id=f"ED-{(slot * 17 + index) % 120:03d}-W{completed:02d}",
                player_id=pid,
                source_fingerprint=f"sf-{pid}-{slot:02d}",
                completed_week=_week(completed),
                first_publication_week=_week(published),
                qualification_points=_seed_int(f"q:{pid}:{slot}", 20),
                main_points=10 + _seed_int(f"m:{pid}:{slot}", 500),
                validity_weeks=61,
                ranked=(slot != 14 or index % 20 != 0),
                terminal_status="abandoned" if (slot == 13 and index % 25 == 0) else "completed",
            )
        )
    return out


def _build_ranking_fixture(config: ScaleConfig) -> RankingFixture:
    n = config.players
    players = tuple(
        OfficialRankingPlayer(
            player_id=f"P-{i:04d}",
            tie_break_token=f"TOK-{n - i:04d}",
            tour_entry_week=_week(1),
            retired=(i % 260 == 259),
        )
        for i in range(n)
    )
    results = tuple(
        r for i, p in enumerate(players) for r in _build_player_results(i, p.player_id)
    )
    zero_count = min(60, max(1, n // 16))
    zeros = tuple(
        DisciplinaryZero(
            zero_id=f"ZERO-{z:03d}",
            run_id=RUN_ID,
            branch_id=BRANCH_ID,
            player_id=f"P-{(z * 17) % n:04d}",
            source_fingerprint=f"dz-src-{z:03d}",
            effective_week=_week(60 + (z % 4)),
            duration_weeks=2 + (z % 4),
        )
        for z in range(zero_count)
    )
    policy = OfficialRankingPolicy(policy_id="scale-best-15", best_n=15)
    return RankingFixture(policy=policy, players=players, results=results, zeros=zeros)


def _build_match_player(player_id: str, index: int, side: int) -> Player:
    tag = f"m-player:{player_id}:{index}:{side}"
    base = 70 + _seed_int(f"{tag}:base", 24)
    spread = _seed_int(f"{tag}:spread", 13) - 6
    phys_delta = _seed_int(f"{tag}:phys", 15) - 7
    mental_delta = _seed_int(f"{tag}:mental", 11) - 5
    traits = HiddenCareerTraits(
        potential_ceiling=_clamp(base + 6),
        growth_curve=GROWTH_CURVES[(index + side) % len(GROWTH_CURVES)],
        professionalism=round(0.45 + _seed_int(f"{tag}:pro", 50) / 100.0, 2),
        ambition=round(0.45 + _seed_int(f"{tag}:amb", 50) / 100.0, 2),
        travel_tolerance=round(0.40 + _seed_int(f"{tag}:trv", 55) / 100.0, 2),
        schedule_aggression=round(0.35 + _seed_int(f"{tag}:agg", 60) / 100.0, 2),
        injury_proneness=round(0.10 + _seed_int(f"{tag}:inj", 40) / 100.0, 2),
        resilience=round(0.50 + _seed_int(f"{tag}:res", 45) / 100.0, 2),
    )
    return Player(
        player_id=player_id,
        name=player_id,
        age=20 + _seed_int(f"{tag}:age", 15),
        nationality="FAX",
        technique=_clamp(base + spread),
        movement=_clamp(base - spread),
        physical=_clamp(base + phys_delta),
        mental=_clamp(base + mental_delta),
        consistency=_clamp(base + (spread // 2)),
        clutch=_clamp(base - (mental_delta // 2)),
        recovery=_clamp(base + _seed_int(f"{tag}:rec", 15) - 7),
        play_style=STYLES[(index + side * 2) % len(STYLES)],
        archetype=ARCHETYPES[(index * 3 + side) % len(ARCHETYPES)],
        hidden_career_traits=traits,
    )


def _build_participant(index: int, side: int) -> MatchParticipantContext:
    tag = f"m-part:{index}:{side}"
    player = _build_match_player(f"MP-{index:03d}-S{side}", index, side)
    return MatchParticipantContext(
        player=player,
        fatigue_modifier=-round(_seed_int(f"{tag}:fat", 18) / 100.0, 2),
        health_modifier=-round(_seed_int(f"{tag}:hlt", 12) / 100.0, 2),
        form_modifier=round((_seed_int(f"{tag}:frm", 21) - 10) / 100.0, 2),
        sharpness_modifier=round((_seed_int(f"{tag}:shp", 21) - 10) / 100.0, 2),
    )


def _build_stamina(context: MatchContext, index: int) -> EffectiveMatchStaminaSnapshot:
    base = EffectiveMatchStaminaSnapshot.create(context=context)
    profiles = []
    for side, profile in enumerate(base.player_profiles):
        scale = 0.85 + ((index + side * 3) % 7) * 0.05
        readiness = round(min(1.0, 0.82 + ((index * 2 + side) % 5) * 0.04), 2)
        bars = tuple(
            StaminaBarProfile(
                dimension=bar.dimension,
                capacity=round(min(100.0, bar.capacity * scale), 4),
                workload_cost_factor=round(bar.workload_cost_factor * (1.06 - side * 0.04), 4),
                recovery_per_second=round(bar.recovery_per_second * scale, 4),
            )
            for bar in profile.bars
        )
        profiles.append(
            profile.model_copy(
                update={"initial_readiness_factor": readiness, "bars": bars}
            )
        )
    return base.model_copy(update={"player_profiles": tuple(profiles)})


def _build_gameplans(
    context: MatchContext, seed: int, index: int
) -> EffectiveMatchGameplanSnapshot:
    strategies = tuple(GameplanStrategy)
    horizons = tuple(GameplanTimeHorizon)
    base = EffectiveMatchGameplanSnapshot.create(context=context, simulation_seed=seed)
    plans = []
    for side, plan in enumerate(base.initial_gameplans):
        horizon = horizons[(index * 2 + side) % len(horizons)]
        payoff = (
            max(plan.anticipated_payoff_after_rallies, 18)
            if horizon == GameplanTimeHorizon.MATCH_LONG
            else plan.anticipated_payoff_after_rallies
        )
        updated = plan.model_copy(
            update={
                "strategy": strategies[(index + side) % len(strategies)],
                "time_horizon": horizon,
                "anticipated_payoff_after_rallies": payoff,
            }
        )
        plans.append(type(plan).model_validate(updated.model_dump()))
    return base.model_copy(update={"initial_gameplans": tuple(plans)})


def _build_match_cases(config: ScaleConfig) -> tuple[MatchCase, ...]:
    root_rng = DeterministicRng(ROOT_SEED)
    calibration = RallyCalibrationProfile()
    cases: list[MatchCase] = []
    for week in range(1, config.weeks + 1):
        week_rng = root_rng.branch(SeedScope.WEEK, week)
        for slot in range(config.matches_per_week):
            index = (week - 1) * config.matches_per_week + slot
            match_id = f"W{week:02d}-M{slot:02d}"
            match_rng = week_rng.branch(SeedScope.MATCH, match_id)
            context = MatchContext(
                match_id=match_id,
                player_a=_build_participant(index, 0),
                player_b=_build_participant(index, 1),
                best_of=5,
            )
            cases.append(
                MatchCase(
                    week=week,
                    match_id=match_id,
                    context=context,
                    stamina=_build_stamina(context, index),
                    gameplans=_build_gameplans(context, match_rng.seed.value, index),
                    calibration=calibration,
                    rng=match_rng,
                )
            )
    return tuple(cases)


def _run_sporting_phase(
    fixture: SportingFixture,
) -> tuple[tuple[PlayerSportingWeekState, ...], PhaseMetric]:
    timer = PhaseTimer.start()
    state = fixture.initial_state
    states: list[PlayerSportingWeekState] = []
    for step, ctx in enumerate(fixture.contexts, start=1):
        developed = weekly_player_development_update(
            state,
            target=_week(step + 1),
            player_ages=fixture.player_ages,
            context=ctx,
        )
        state = between_week_state_update(
            developed,
            context=ctx,
            target_effective_development_policy=fixture.policy,
        )
        states.append(state)
    return tuple(states), timer.stop()


def _run_ranking_phase(
    fixture: RankingFixture, weeks: int
) -> tuple[tuple[OfficialRankingSnapshot, ...], PhaseMetric]:
    timer = PhaseTimer.start()
    previous: OfficialRankingSnapshot | None = None
    snapshots: list[OfficialRankingSnapshot] = []
    for step in range(weeks):
        snapshot = calculate_official_ranking(
            run_id=RUN_ID,
            branch_id=BRANCH_ID,
            week=_week(60 + step),
            policy=fixture.policy,
            players=fixture.players,
            results=fixture.results,
            previous=previous,
            disciplinary_zeros=fixture.zeros,
        )
        snapshots.append(snapshot)
        previous = snapshot
    return tuple(snapshots), timer.stop()


def _run_matches_phase(
    cases: tuple[MatchCase, ...],
) -> tuple[tuple[str, ...], PhaseMetric]:
    timer = PhaseTimer.start()
    payloads: list[str] = []
    for case in cases:
        engine = MatchEngine(case.rng)
        result = engine.simulate(
            case.context,
            effective_match_stamina=case.stamina,
            rally_calibration_profile=case.calibration,
            effective_match_gameplans=case.gameplans,
        )
        payloads.append(result.model_dump_json())
    return tuple(payloads), timer.stop()


def _run_canonical_phase(
    states: tuple[PlayerSportingWeekState, ...],
) -> tuple[tuple[str, ...], PhaseMetric]:
    timer = PhaseTimer.start()
    digests: list[str] = []
    with replay_value_scope():
        for state in states:
            raw = model_bytes(state)
            paired, core = model_bytes_and_core(state)
            if raw != paired:
                raise AssertionError("model_bytes and model_bytes_and_core diverged")
            h = hashlib.sha256()
            h.update(raw)
            h.update(b"\0")
            h.update(core)
            digests.append(h.hexdigest())
    return tuple(digests), timer.stop()


def _store_week_matches(
    store: L5Store, week_payloads: tuple[str, ...]
) -> tuple[str, ...]:
    return tuple(store.put_blob(payload) for payload in week_payloads)


def _commit_week_revision(
    store: L5Store,
    sequence: int,
    parent: tuple[str | None, str | None],
    components: dict[str, object],
) -> tuple[str, str]:
    revision_id = f"rev-{sequence:04d}"
    header = {
        "format": HEADER_L5,
        "run_id": RUN_ID,
        "revision_id": revision_id,
        "branch_id": BRANCH_ID,
        "sequence": sequence,
        "parent_revision_id": parent[0],
        "parent_root": parent[1],
        "components": components,
    }
    root = store.put_revision(header)
    expected = None if parent[0] is None else parent
    store.move_branch(RUN_ID, BRANCH_ID, revision_id, root, expected=expected)
    store.read_header(RUN_ID, revision_id, root)
    return revision_id, root


def _run_l5_write_phase(
    db_path: Path, config: ScaleConfig, outputs: PipelineOutputs
) -> tuple[StoreResult, PhaseMetric]:
    timer = PhaseTimer.start()
    store = L5Store(db_path, create=True, run_id=RUN_ID)
    sporting_digests: list[str] = []
    ranking_digests: list[str] = []
    match_digests: list[str] = []
    revision_roots: list[str] = []
    parent: tuple[str | None, str | None] = (None, None)
    try:
        for idx in range(config.weeks):
            store.db.execute("BEGIN IMMEDIATE")
            sp_d = store.put_blob(outputs.sporting_states[idx].model_dump_json())
            rk_d = store.put_blob(outputs.ranking_snapshots[idx].model_dump_json())
            start = idx * config.matches_per_week
            end = start + config.matches_per_week
            mt_ds = _store_week_matches(store, outputs.match_jsons[start:end])
            sporting_digests.append(sp_d)
            ranking_digests.append(rk_d)
            match_digests.extend(mt_ds)
            components = {"sporting": sp_d, "ranking": rk_d, "matches": list(mt_ds)}
            parent = _commit_week_revision(store, idx + 1, parent, components)
            revision_roots.append(parent[1])
            store.db.execute("COMMIT")
        wal_path = Path(f"{db_path}-wal")
        pre_db, pre_wal = _file_size(db_path), _file_size(wal_path)
        store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        post_db, post_wal = _file_size(db_path), _file_size(wal_path)
        counters = store.counters.as_dict()
    finally:
        store.close()
    sizes = {
        "db_bytes_pre_ckpt": pre_db,
        "wal_bytes_pre_ckpt": pre_wal,
        "db_bytes_post_ckpt": post_db,
        "wal_bytes_post_ckpt": post_wal,
    }
    result = StoreResult(
        sporting_digests=tuple(sporting_digests),
        ranking_digests=tuple(ranking_digests),
        match_digests=tuple(match_digests),
        revision_roots=tuple(revision_roots),
        sizes=sizes,
        writer_counters=counters,
    )
    return result, timer.stop()


def _run_l5_cold_reopen_phase(
    db_path: Path, stored: StoreResult
) -> tuple[tuple[PlayerSportingWeekState, ...], dict[str, int], PhaseMetric]:
    timer = PhaseTimer.start()
    store = L5Store(db_path, create=False, run_id=RUN_ID)
    decoded_states: list[PlayerSportingWeekState] = []
    sharer = StreamShare()
    try:
        head_rid, head_root = store.branch_head(RUN_ID, BRANCH_ID)
        store.read_header(RUN_ID, head_rid, head_root)
        for digest in stored.sporting_digests:
            decoded = PlayerSportingWeekState.model_validate_json(store.get_blob(digest))
            sharer.root(decoded)
            decoded_states.append(decoded)
    finally:
        store.close()
    return tuple(decoded_states), dict(sharer.stats), timer.stop()


def _combined_sha256(outputs: PipelineOutputs, stored: StoreResult) -> str:
    hasher = hashlib.sha256()
    for state in outputs.sporting_states:
        hasher.update(state.fingerprint.encode("utf-8"))
    for snapshot in outputs.ranking_snapshots:
        hasher.update(snapshot.fingerprint.encode("utf-8"))
    for payload in outputs.match_jsons:
        hasher.update(payload.encode("utf-8"))
    for root in stored.revision_roots:
        hasher.update(root.encode("utf-8"))
    for digest in outputs.canonical_digests:
        hasher.update(digest.encode("utf-8"))
    return hasher.hexdigest()


def _verify_cold_reopen(
    expected: tuple[PlayerSportingWeekState, ...],
    decoded: tuple[PlayerSportingWeekState, ...],
) -> bool:
    if len(expected) != len(decoded):
        return False
    return all(a == b for a, b in zip(expected, decoded))


def _assemble_report(
    config: ScaleConfig,
    phases: dict[str, PhaseMetric],
    stored: StoreResult,
    extras: dict[str, object],
) -> dict[str, object]:
    total_ms = round(sum(m.wall_ms for m in phases.values()), 3)
    peak_bytes = max(m.peak_bytes for m in phases.values())
    return {
        "config": {
            "players": config.players,
            "weeks": config.weeks,
            "matches_per_week": config.matches_per_week,
            "total_matches": config.weeks * config.matches_per_week,
        },
        "total_wall_ms": total_ms,
        "peak_tracemalloc_bytes": peak_bytes,
        "phases": {
            name: {"wall_ms": metric.wall_ms, "peak_bytes": metric.peak_bytes}
            for name, metric in phases.items()
        },
        "store_sizes": stored.sizes,
        "writer_counters": stored.writer_counters,
        **extras,
    }


def run_pipeline(config: ScaleConfig) -> dict[str, object]:
    sporting_fixture = _build_sporting_fixture(config)
    ranking_fixture = _build_ranking_fixture(config)
    match_cases = _build_match_cases(config)

    sporting_states, m_sporting = _run_sporting_phase(sporting_fixture)
    ranking_snapshots, m_ranking = _run_ranking_phase(ranking_fixture, config.weeks)
    match_jsons, m_matches = _run_matches_phase(match_cases)
    canonical_digests, m_canonical = _run_canonical_phase(sporting_states)

    outputs = PipelineOutputs(
        sporting_states=sporting_states,
        ranking_snapshots=ranking_snapshots,
        match_jsons=match_jsons,
        canonical_digests=canonical_digests,
    )
    with tempfile.TemporaryDirectory(prefix="gen2_scale_") as tmpdir:
        db_path = Path(tmpdir) / "gen2_scale.sqlite"
        stored, m_write = _run_l5_write_phase(db_path, config, outputs)
        decoded, share_stats, m_reopen = _run_l5_cold_reopen_phase(db_path, stored)

    roundtrip_ok = _verify_cold_reopen(sporting_states, decoded)
    digest = _combined_sha256(outputs, stored)
    phases = {
        "sporting": m_sporting,
        "ranking": m_ranking,
        "matches": m_matches,
        "canonical_records": m_canonical,
        "l5store_write": m_write,
        "l5store_cold_reopen": m_reopen,
    }
    extras: dict[str, object] = {
        "sha256": digest,
        "stream_share": share_stats,
        "roundtrip_exact_match": roundtrip_ok,
        "revision_count": len(stored.revision_roots),
        "blob_count": len(stored.sporting_digests) + len(stored.ranking_digests) + len(stored.match_digests),
    }
    return _assemble_report(config, phases, stored, extras)


def _format_table(report: dict[str, object]) -> str:
    cfg = report["config"]
    sizes = report["store_sizes"]
    lines = [
        f"Gen II L5 Scale Pipeline — {cfg['players']} players, {cfg['weeks']} weeks, {cfg['total_matches']} BO5 matches",
        f"sha256: {report['sha256']}",
        f"roundtrip_exact_match: {report['roundtrip_exact_match']}",
        "",
        "| Phase | Wall (ms) | Peak tracemalloc (MiB) |",
        "| --- | ---: | ---: |",
    ]
    for name, metric in report["phases"].items():
        mib = metric["peak_bytes"] / (1024 * 1024)
        lines.append(f"| `{name}` | {metric['wall_ms']:.3f} | {mib:.2f} |")
    total_mib = report["peak_tracemalloc_bytes"] / (1024 * 1024)
    lines.append(f"| **total** | **{report['total_wall_ms']:.3f}** | **{total_mib:.2f}** |")
    lines.extend(
        [
            "",
            f"SQLite pre-checkpoint:  db={sizes['db_bytes_pre_ckpt']} B, wal={sizes['wal_bytes_pre_ckpt']} B",
            f"SQLite post-checkpoint: db={sizes['db_bytes_post_ckpt']} B, wal={sizes['wal_bytes_post_ckpt']} B",
            f"StreamShare: {report['stream_share']}",
        ]
    )
    return "\n".join(lines)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gen II L5 whole-pipeline scalability harness")
    parser.add_argument("--players", type=int, default=1040, help="Player count (default: 1040)")
    parser.add_argument("--weeks", type=int, default=5, help="Simulated weeks (default: 5)")
    parser.add_argument(
        "--matches-per-week",
        type=int,
        default=16,
        help="BO5 matches simulated per week (default: 16)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary to stdout")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    config = ScaleConfig(
        players=args.players,
        weeks=args.weeks,
        matches_per_week=args.matches_per_week,
    )
    report = run_pipeline(config)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_format_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
