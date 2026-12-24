"""Deterministic 64-match BO5 micro-benchmark for MatchEngine hot loops.

Generates 64 varied BO5 matches using formula/hashlib profiles (no ``random``),
reports wall time, throughput, and the exact SHA-256 digest of every serialized
``MatchResult.model_dump_json()`` payload.

Usage:
    PYTHONPATH=src:. python3 tools/bench_match_engine.py
    PYTHONPATH=src:. python3 tools/bench_match_engine.py --repeats 3
    PYTHONPATH=src:. python3 tools/bench_match_engine.py --profile
"""

from __future__ import annotations

import argparse
import cProfile
import hashlib
import json
import pstats
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

STYLES = (
    "tempo-controller",
    "attacking",
    "retrieving",
    "counter-punching",
    "front-court",
)
ARCHETYPES = (
    "all-court tactician",
    "explosive shotmaker",
    "durable grinder",
    "quick interceptor",
    "late-blooming worker",
)
GROWTH_CURVES = ("early", "balanced", "late")
MATCH_COUNT = 64


def _clamp_attr(value: int) -> int:
    return max(1, min(99, value))


def _derive_int(tag: str, modulus: int) -> int:
    digest = hashlib.sha256(tag.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % modulus


def _build_player(player_id: str, index: int, side: int):
    from beta_engine.domain.players import HiddenCareerTraits, Player

    tag = f"bench-player:{player_id}:{index}:{side}"
    base = 70 + _derive_int(f"{tag}:base", 24)
    spread = _derive_int(f"{tag}:spread", 13) - 6
    phys_delta = _derive_int(f"{tag}:phys", 15) - 7
    mental_delta = _derive_int(f"{tag}:mental", 11) - 5
    rec_delta = _derive_int(f"{tag}:rec", 15) - 7
    style = STYLES[(index + side * 2) % len(STYLES)]
    archetype = ARCHETYPES[(index * 3 + side) % len(ARCHETYPES)]
    curve = GROWTH_CURVES[(index + side) % len(GROWTH_CURVES)]
    traits = HiddenCareerTraits(
        potential_ceiling=_clamp_attr(base + 6),
        growth_curve=curve,
        professionalism=round(0.45 + _derive_int(f"{tag}:pro", 50) / 100.0, 2),
        ambition=round(0.45 + _derive_int(f"{tag}:amb", 50) / 100.0, 2),
        travel_tolerance=round(0.40 + _derive_int(f"{tag}:trv", 55) / 100.0, 2),
        schedule_aggression=round(0.35 + _derive_int(f"{tag}:agg", 60) / 100.0, 2),
        injury_proneness=round(0.10 + _derive_int(f"{tag}:inj", 40) / 100.0, 2),
        resilience=round(0.50 + _derive_int(f"{tag}:res", 45) / 100.0, 2),
    )
    return Player(
        player_id=player_id,
        name=player_id,
        age=20 + _derive_int(f"{tag}:age", 15),
        nationality="FAX",
        technique=_clamp_attr(base + spread),
        movement=_clamp_attr(base - spread),
        physical=_clamp_attr(base + phys_delta),
        mental=_clamp_attr(base + mental_delta),
        consistency=_clamp_attr(base + (spread // 2)),
        clutch=_clamp_attr(base - (mental_delta // 2)),
        recovery=_clamp_attr(base + rec_delta),
        play_style=style,
        archetype=archetype,
        hidden_career_traits=traits,
    )


def _participant(player_id: str, index: int, side: int):
    from beta_engine.domain.matches import MatchParticipantContext

    tag = f"bench-part:{index}:{side}"
    player = _build_player(player_id, index, side)
    fatigue = -round(_derive_int(f"{tag}:fat", 18) / 100.0, 2)
    health = -round(_derive_int(f"{tag}:hlt", 12) / 100.0, 2)
    form = round((_derive_int(f"{tag}:frm", 21) - 10) / 100.0, 2)
    sharpness = round((_derive_int(f"{tag}:shp", 21) - 10) / 100.0, 2)
    return MatchParticipantContext(
        player=player,
        fatigue_modifier=fatigue,
        health_modifier=health,
        form_modifier=form,
        sharpness_modifier=sharpness,
    )


def _build_stamina_snapshot(context, index: int):
    from beta_engine.domain.matches.stamina import (
        EffectiveMatchStaminaSnapshot,
        StaminaBarProfile,
    )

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


def _build_gameplan_snapshot(context, seed: int, index: int):
    from beta_engine.domain.matches.gameplans import (
        EffectiveMatchGameplanSnapshot,
        GameplanStrategy,
        GameplanTimeHorizon,
    )

    strategies = tuple(GameplanStrategy)
    horizons = tuple(GameplanTimeHorizon)
    base = EffectiveMatchGameplanSnapshot.create(context=context, simulation_seed=seed)
    plans = []
    for side, plan in enumerate(base.initial_gameplans):
        strategy = strategies[(index + side) % len(strategies)]
        horizon = horizons[(index * 2 + side) % len(horizons)]
        payoff = (
            max(plan.anticipated_payoff_after_rallies, 18)
            if horizon == GameplanTimeHorizon.MATCH_LONG
            else plan.anticipated_payoff_after_rallies
        )
        updated = plan.model_copy(
            update={
                "strategy": strategy,
                "time_horizon": horizon,
                "anticipated_payoff_after_rallies": payoff,
            }
        )
        plans.append(type(plan).model_validate(updated.model_dump()))
    return base.model_copy(update={"initial_gameplans": tuple(plans)})


def build_cases(match_count: int = MATCH_COUNT):
    from beta_engine.domain.matches import MatchContext
    from beta_engine.domain.matches.control import RallyCalibrationProfile
    from beta_engine.domain.matches.formats import official_match_format_snapshot
    from beta_engine.domain.matches.inputs import MatchInputSnapshot

    official_format = official_match_format_snapshot()
    calibration = RallyCalibrationProfile()
    cases = []
    for index in range(match_count):
        match_id = f"hot-loop-{index:03d}"
        seed = 100_000 + _derive_int(f"bench-seed:{index}", 900_000)
        part_a = _participant(f"PA-{index:03d}", index, 0)
        part_b = _participant(f"PB-{index:03d}", index, 1)
        context = MatchContext(
            match_id=match_id,
            player_a=part_a,
            player_b=part_b,
            best_of=5,
        )
        stamina = _build_stamina_snapshot(context, index)
        gameplans = _build_gameplan_snapshot(context, seed, index)
        snapshot = MatchInputSnapshot.create(
            context=context,
            effective_match_format=official_format,
            simulation_seed=seed,
            match_engine_version="hot-loop-bench-v1",
            effective_match_stamina=stamina,
            rally_calibration_profile=calibration,
            effective_match_gameplans=gameplans,
        )
        cases.append(snapshot)
    return tuple(cases)


def run_benchmark(cases) -> dict[str, object]:
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine

    hasher = hashlib.sha256()
    total_rallies = 0
    started = time.perf_counter()
    for snapshot in cases:
        engine = MatchEngine(rng=DeterministicRng(snapshot.simulation_seed))
        result = engine.simulate(
            snapshot.context,
            log_anchor_hash=snapshot.snapshot_hash,
            effective_match_timing=snapshot.effective_match_timing,
            effective_match_stamina=snapshot.effective_match_stamina,
            rally_calibration_profile=snapshot.rally_calibration_profile,
            effective_match_gameplans=snapshot.effective_match_gameplans,
            effective_rally_rules=snapshot.effective_rally_rules,
            effective_match_health=snapshot.effective_match_health,
        )
        total_rallies += len(result.rally_log.events)
        payload = result.model_dump_json().encode("utf-8")
        hasher.update(len(payload).to_bytes(8, "big"))
        hasher.update(payload)
    elapsed = time.perf_counter() - started
    match_count = len(cases)
    return {
        "matches": match_count,
        "total_rallies": total_rallies,
        "wall_seconds": round(elapsed, 6),
        "matches_per_sec": round(match_count / elapsed, 3) if elapsed > 0 else 0.0,
        "rallies_per_sec": round(total_rallies / elapsed, 1) if elapsed > 0 else 0.0,
        "sha256": hasher.hexdigest(),
    }


def _profile_run(cases) -> tuple[dict[str, object], str]:
    import io

    profiler = cProfile.Profile()
    profiler.enable()
    report = run_benchmark(cases)
    profiler.disable()
    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream).sort_stats("tottime")
    stats.print_stats(15)
    return report, stream.getvalue()


def _parse_positive_int(raw: str) -> int:
    value = int(raw)
    if value < 1:
        raise argparse.ArgumentTypeError("value must be >= 1")
    return value


def _parse_args(argv: list[str] | None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matches", type=_parse_positive_int, default=MATCH_COUNT)
    parser.add_argument("--repeats", type=_parse_positive_int, default=1)
    parser.add_argument("--profile", action="store_true")
    return parser.parse_args(argv)


def _execute_repeats(cases: list, repeats: int, profile: bool) -> tuple[list[dict], str]:
    reports = []
    profile_text = ""
    for run_index in range(repeats):
        if profile and run_index == 0:
            report, profile_text = _profile_run(cases)
        else:
            report = run_benchmark(cases)
        reports.append(report)
    return reports, profile_text


def _single_digest(reports: list[dict]) -> str:
    digests = {item["sha256"] for item in reports}
    if len(digests) != 1:
        raise SystemExit(f"non-deterministic benchmark digests: {sorted(digests)}")
    return next(iter(digests))


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    cases = build_cases(args.matches)
    reports, profile_text = _execute_repeats(cases, args.repeats, args.profile)
    output = {
        "matches": args.matches,
        "repeats": args.repeats,
        "sha256": _single_digest(reports),
        "runs": reports,
    }
    print(json.dumps(output, indent=2))
    if profile_text:
        print("\n--- cProfile top 15 (tottime) ---")
        print(profile_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
