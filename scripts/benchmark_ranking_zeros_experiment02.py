"""A/B domain ranking with fixed optimized clock and varying disciplinary zeros."""
import argparse
import ast
import cProfile
import hashlib
import json
from pathlib import Path
import pstats
import resource
import subprocess
import time

from benchmark_ranking_ordinal_experiment02 import fixture
from beta_engine.domain.rankings import calendar_official as ranking

ROOT = Path(__file__).resolve().parents[1]
PATH = "src/beta_engine/domain/rankings/calendar_official.py"


def load_calculation(args):
    if args.ref:
        source = subprocess.check_output(["git", "show", f"{args.ref}:{PATH}"], cwd=ROOT)
    else:
        source = Path(args.source or ROOT / PATH).read_bytes()
    # Execute only the exact function from the chosen blob, using the same
    # production DTO classes and other helpers for both variants.
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                and n.name == "calculate_calendar_official_ranking")
    namespace = vars(ranking).copy()
    exec(compile(ast.Module(body=[node], type_ignores=[]), PATH, "exec"), namespace)
    blob = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
    return namespace[node.name], blob


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--ref")
    source.add_argument("--source")
    parser.add_argument("--zeros", type=int, required=True)
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    if args.zeros < 0:
        parser.error("--zeros must be nonnegative")
    calculate, blob = load_calculation(args)
    kw = fixture()
    kw["disciplinary_zeros"] = tuple(ranking.CalendarDisciplinaryZero(
        zero_id=f"z{i:06}", run_id="run", branch_id="branch",
        player_id=kw["players"][i % len(kw["players"])].player_id,
        source_fingerprint=f"source-z{i}",
        effective_week=ranking.CalendarRankingWeek(season_index=1, week=50+i % 11),
        duration_weeks=1 if i % 4 == 0 else 20,
    ) for i in reversed(range(args.zeros)))
    if args.profile:
        profile = cProfile.Profile(timer=time.process_time)
        snapshot = profile.runcall(calculate, **kw)
        stats = pstats.Stats(profile)
        print(json.dumps({"blob": blob, "zeros": args.zeros,
                          "ordinal_calls": sum(v[1] for k, v in stats.stats.items() if k[2] == "ordinal"),
                          "total_profile_cpu_s": stats.total_tt}))
        stats.sort_stats("cumulative").print_stats(12)
    else:
        cpu = time.process_time()
        wall = time.perf_counter()
        snapshot = calculate(**kw)
        wall = time.perf_counter() - wall
        cpu = time.process_time() - cpu
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print(json.dumps(dict(blob=blob, zeros=args.zeros, players=len(kw["players"]),
                              results=len(kw["results"]), rows=len(snapshot.rows),
                              counted=sum(len(r.counted_results) for r in snapshot.rows),
                              active_zeros=sum(len(r.disciplinary_zeros) for r in snapshot.rows),
                              wall_s=wall, cpu_s=cpu, peak_rss_kib=rss,
                              fingerprint=snapshot.fingerprint, input_fingerprint=snapshot.input_fingerprint,
                              previous_fingerprint=snapshot.previous_fingerprint,
                              payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest())))
    recovered = ranking.load_calendar_official_ranking_candidate(
        snapshot.model_dump_json(), expected_fingerprint=snapshot.fingerprint,
        run_id=kw["run_id"], branch_id=kw["branch_id"], week=kw["week"],
        run_calendar=kw["run_calendar"],
    )
    assert recovered == snapshot


if __name__ == "__main__":
    main()
