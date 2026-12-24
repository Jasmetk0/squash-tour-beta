"""Deterministic 1,040-player benchmark for sporting development and official ranking.

Usage:
    PYTHONHASHSEED=0 PYTHONPATH=src python3 tools/bench_sporting_ranking_scale.py
    PYTHONHASHSEED=0 PYTHONPATH=src python3 tools/bench_sporting_ranking_scale.py --repeats 3 --profile
"""

from __future__ import annotations

import argparse
import cProfile
import hashlib
import json
import pstats
import statistics
import time
import tracemalloc
from dataclasses import dataclass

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

PLAYER_COUNT = 1040
RESULTS_PER_PLAYER = 15
SPORTING_WEEKS = 10
RANKING_WEEKS = 5
TIMINGS: tuple[DevelopmentTiming, ...] = ("Early Bloomer", "Standard", "Late Bloomer")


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


def _week(ordinal_1based: int) -> RankingWeek:
    idx = ordinal_1based - 1
    return RankingWeek(season_index=idx // 61, week=(idx % 61) + 1)


def _seed_int(label: str, modulo: int) -> int:
    digest = hashlib.blake2b(label.encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big") % modulo


def _build_sporting_player(index: int) -> PlayerSportingRecord:
    pid = f"P-{index:04d}"
    base = 70 + _seed_int(f"base:{pid}", 80)
    attrs = tuple(
        (name, min(200, max(0, base + _seed_int(f"{pid}:{name}", 21) - 10)))
        for name in CANONICAL_PLAYER_ATTRIBUTES
    )
    form_norm = 80 + _seed_int(f"norm:{pid}", 60)
    form_offset = _seed_int(f"foff:{pid}", 61) - 30
    return PlayerSportingRecord(
        player_id=pid,
        attributes=attrs,
        potential_ovr=min(200, base + 20),
        potential_identity=f"pot:{pid}",
        potential_provenance="bench-fixture",
        development_timing=TIMINGS[index % 3],
        current_form=min(200, max(0, form_norm + form_offset)),
        long_term_form_norm=form_norm,
        match_sharpness=40 + _seed_int(f"sharp:{pid}", 61),
        long_term_fatigue=_seed_int(f"fat:{pid}", 55),
    )


def build_sporting_fixture() -> SportingFixture:
    players = tuple(_build_sporting_player(i) for i in range(PLAYER_COUNT))
    player_ages = {p.player_id: 17 + (i % 18) for i, p in enumerate(players)}
    policy = PlayerDevelopmentPolicy(
        policy_id="bench-weekly-dev.v1",
        weekly_change_basis_points=120,
        form_influence_basis_points=15,
        form_regression_divisor=6,
        inactive_sharpness_decay=2,
        fatigue_recovery=5,
    )
    initial = PlayerSportingWeekState(
        run_id="bench-run",
        branch_id="bench-branch",
        week=_week(1),
        players=players,
        effective_development_policy=policy,
        completed_context_fingerprint="bench-bootstrap",
        source_initial_world_fingerprint="bench-world",
        stage_provenance="bench-init",
    )
    contexts = tuple(_build_sporting_context(w, players) for w in range(1, SPORTING_WEEKS + 1))
    return SportingFixture(initial_state=initial, player_ages=player_ages, contexts=contexts, policy=policy)


def _build_sporting_context(week_num: int, players: tuple[PlayerSportingRecord, ...]) -> CompletedWeekSportingContext:
    counts = tuple(
        CompetitiveMatchCount(
            player_id=p.player_id,
            count=_seed_int(f"mc:{week_num}:{p.player_id}", 4),
        )
        for p in players
    )
    return CompletedWeekSportingContext(
        run_id="bench-run",
        branch_id="bench-branch",
        completed_week=_week(week_num),
        competitive_match_counts=counts,
        source_fingerprints=(f"bench-src-{week_num:02d}",),
        provenance="bench-context",
    )


def _build_player_results(index: int, pid: str) -> list[OfficialRankingResult]:
    out: list[OfficialRankingResult] = []
    for slot in range(RESULTS_PER_PLAYER):
        completed = 1 + ((index + slot * 4) % 58)
        published = completed + 1
        qual = _seed_int(f"q:{pid}:{slot}", 20)
        main = 10 + _seed_int(f"m:{pid}:{slot}", 500)
        out.append(
            OfficialRankingResult(
                edition_id=f"ED-{(slot * 17 + index) % 120:03d}-W{completed:02d}",
                player_id=pid,
                source_fingerprint=f"sf-{pid}-{slot:02d}",
                completed_week=_week(completed),
                first_publication_week=_week(published),
                qualification_points=qual,
                main_points=main,
                validity_weeks=61,
                ranked=(slot != 14 or index % 20 != 0),
                terminal_status="abandoned" if (slot == 13 and index % 25 == 0) else "completed",
            )
        )
    return out


def build_ranking_fixture() -> RankingFixture:
    players = tuple(
        OfficialRankingPlayer(
            player_id=f"P-{i:04d}",
            tie_break_token=f"TOK-{PLAYER_COUNT - i:04d}",
            tour_entry_week=_week(1),
            retired=(i % 260 == 259),
        )
        for i in range(PLAYER_COUNT)
    )
    results = tuple(r for i, p in enumerate(players) for r in _build_player_results(i, p.player_id))
    zeros = tuple(
        DisciplinaryZero(
            zero_id=f"ZERO-{z:03d}",
            run_id="bench-run",
            branch_id="bench-branch",
            player_id=f"P-{(z * 17) % PLAYER_COUNT:04d}",
            source_fingerprint=f"dz-src-{z:03d}",
            effective_week=_week(60 + (z % 4)),
            duration_weeks=2 + (z % 4),
        )
        for z in range(60)
    )
    policy = OfficialRankingPolicy(policy_id="bench-best-15", best_n=15)
    return RankingFixture(policy=policy, players=players, results=results, zeros=zeros)


def _json_sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def run_sporting_once(fixture: SportingFixture) -> tuple[float, float, int, dict[str, object]]:
    tracemalloc.start()
    state = fixture.initial_state
    dev_total = 0.0
    between_total = 0.0
    snapshots: list[PlayerSportingWeekState] = []
    for step, ctx in enumerate(fixture.contexts, start=1):
        target = _week(step + 1)
        t0 = time.perf_counter()
        developed = weekly_player_development_update(
            state,
            target=target,
            player_ages=fixture.player_ages,
            context=ctx,
        )
        t1 = time.perf_counter()
        state = between_week_state_update(
            developed,
            context=ctx,
            target_effective_development_policy=fixture.policy,
        )
        t2 = time.perf_counter()
        dev_total += t1 - t0
        between_total += t2 - t1
        snapshots.append(state)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    fingerprints = [snap.fingerprint for snap in snapshots]
    json_hashes = [_json_sha256(snap.model_dump_json()) for snap in snapshots]
    changed_attrs = _count_changed_attributes(fixture.initial_state, snapshots[-1])
    meta: dict[str, object] = {
        "fingerprints": fingerprints,
        "json_sha256": json_hashes,
        "changed_attrs": changed_attrs,
    }
    return dev_total, between_total, peak, meta


def _count_changed_attributes(
    before: PlayerSportingWeekState, after: PlayerSportingWeekState
) -> int:
    changed = 0
    for old_p, new_p in zip(before.players, after.players):
        for (_, ov), (_, nv) in zip(old_p.attributes, new_p.attributes):
            if ov != nv:
                changed += 1
    return changed


def run_ranking_once(
    fixture: RankingFixture, with_zeros: bool
) -> tuple[float, int, dict[str, object]]:
    tracemalloc.start()
    prev: OfficialRankingSnapshot | None = None
    zeros = fixture.zeros if with_zeros else ()
    snapshots: list[OfficialRankingSnapshot] = []
    t0 = time.perf_counter()
    for offset in range(RANKING_WEEKS):
        prev = calculate_official_ranking(
            run_id="bench-run",
            branch_id="bench-branch",
            week=_week(60 + offset),
            policy=fixture.policy,
            players=fixture.players,
            results=fixture.results,
            previous=prev,
            disciplinary_zeros=zeros,
        )
        snapshots.append(prev)
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    meta: dict[str, object] = {
        "fingerprints": [snap.fingerprint for snap in snapshots],
        "json_sha256": [_json_sha256(snap.model_dump_json()) for snap in snapshots],
        "row_count": len(snapshots[-1].rows),
    }
    return elapsed, peak, meta


def _summarize_sporting(fixture: SportingFixture, repeats: int) -> dict[str, object]:
    devs, betweens, totals, peaks = [], [], [], []
    meta: dict[str, object] = {}
    for _ in range(repeats):
        dev_s, bet_s, peak, meta = run_sporting_once(fixture)
        devs.append(dev_s)
        betweens.append(bet_s)
        totals.append(dev_s + bet_s)
        peaks.append(peak)
    return {
        "weeks": SPORTING_WEEKS,
        "players": PLAYER_COUNT,
        "dev_median_s": round(statistics.median(devs), 4),
        "between_median_s": round(statistics.median(betweens), 4),
        "total_median_s": round(statistics.median(totals), 4),
        "peak_mib": round(max(peaks) / (1024 * 1024), 2),
        "changed_attrs": meta["changed_attrs"],
        "week_fingerprints": meta["fingerprints"],
        "week_json_sha256": meta["json_sha256"],
    }


def _summarize_ranking(
    fixture: RankingFixture, with_zeros: bool, repeats: int
) -> dict[str, object]:
    times, peaks = [], []
    meta: dict[str, object] = {}
    for _ in range(repeats):
        elapsed, peak, meta = run_ranking_once(fixture, with_zeros)
        times.append(elapsed)
        peaks.append(peak)
    return {
        "weeks": RANKING_WEEKS,
        "players": PLAYER_COUNT,
        "results": len(fixture.results),
        "disciplinary_zeros": len(fixture.zeros) if with_zeros else 0,
        "median_s": round(statistics.median(times), 4),
        "peak_mib": round(max(peaks) / (1024 * 1024), 2),
        "row_count": meta["row_count"],
        "week_fingerprints": meta["fingerprints"],
        "week_json_sha256": meta["json_sha256"],
    }


def _print_profile(sporting: SportingFixture, ranking: RankingFixture) -> None:
    prof = cProfile.Profile()
    prof.enable()
    run_sporting_once(sporting)
    prof.disable()
    print("=== SPORTING cProfile (top 20 tottime) ===")
    pstats.Stats(prof).sort_stats("tottime").print_stats(20)

    prof2 = cProfile.Profile()
    prof2.enable()
    run_ranking_once(ranking, with_zeros=True)
    prof2.disable()
    print("=== RANKING (with zeros) cProfile (top 20 tottime) ===")
    pstats.Stats(prof2).sort_stats("tottime").print_stats(20)


def main() -> None:
    parser = argparse.ArgumentParser(description="1k+ sporting & ranking benchmark")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    sporting = build_sporting_fixture()
    ranking = build_ranking_fixture()
    report = {
        "sporting": _summarize_sporting(sporting, args.repeats),
        "ranking_no_zeros": _summarize_ranking(ranking, False, args.repeats),
        "ranking_with_zeros": _summarize_ranking(ranking, True, args.repeats),
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.profile:
        _print_profile(sporting, ranking)


if __name__ == "__main__":
    main()
