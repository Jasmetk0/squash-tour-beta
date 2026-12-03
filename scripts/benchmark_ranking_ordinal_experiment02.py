"""A/B real calendar Official Ranking domain calculation, synthetic history.

Use the candidate checkout. Baseline: --ref BASE (or --source exact clock copy).
Candidate: no source option. No production API/SQLite or saved Run is exercised.
"""
import argparse
import cProfile
import hashlib
import json
from pathlib import Path
import pstats
import random
import resource
import subprocess
import sys
import time
import types

ROOT = Path(__file__).resolve().parents[1]
CLOCK = "src/beta_engine/domain/calendar/run_calendar.py"
sys.path.insert(0, str(ROOT / "src"))

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarDisciplinaryZero, CalendarRankingPlayer, CalendarRankingResult,
    CalendarRankingWeek, calculate_calendar_official_ranking,
    load_calendar_official_ranking_candidate,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy


def install_clock(args):
    if args.ref:
        source = subprocess.check_output(["git", "show", f"{args.ref}:{CLOCK}"], cwd=ROOT)
    else:
        source = Path(args.source or ROOT / CLOCK).read_bytes()
    name = "_ranking_experiment_clock"
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(compile(source, CLOCK, "exec"), module.__dict__)
    RunCalendar.ordinal = module.RunCalendar.ordinal
    return hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()


def fixture():
    rng = random.Random(1982)
    calendar = RunCalendar.fax_default()
    def week(i):
        s, w = divmod(i, calendar.weeks_per_year)
        return CalendarRankingWeek(season_index=s, week=w + 1)
    players = tuple(CalendarRankingPlayer(
        player_id=f"p{i:04}", tie_break_token=f"token-{i:04}",
        tour_entry_week=week(0), retired=i % 101 == 0,
    ) for i in range(1040))
    results = tuple(CalendarRankingResult(
        edition_id=f"e{i:03}", player_id=p.player_id,
        source_fingerprint=f"source-{i}-{p.player_id}",
        completed_week=week(i), first_publication_week=week(i + 1),
        qualification_points=rng.randrange(5), main_points=rng.randrange(0, 100, 5),
        validity_weeks=40 if i % 11 == 0 else None, ranked=i % 13 != 0,
        terminal_status="abandoned" if i % 17 == 0 else "completed",
    ) for i in range(121) for p in rng.sample(players, 64))
    zeros = tuple(CalendarDisciplinaryZero(
        zero_id=f"zero-{i}", run_id="run", branch_id="branch", player_id=players[i].player_id,
        source_fingerprint=f"disciplinary-{i}", effective_week=week(110 + i % 5),
        duration_weeks=5 if i % 4 == 0 else 20,
    ) for i in range(16))
    kw = dict(run_id="run", branch_id="branch", run_calendar=calendar,
              policy=OfficialRankingPolicy(policy_id="best15"), players=players,
              disciplinary_zeros=zeros)
    previous = calculate_calendar_official_ranking(**kw, week=week(120), results=results[:-64])
    return dict(**kw, week=week(121), results=results, previous=previous)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group()
    source.add_argument("--ref")
    source.add_argument("--source")
    p.add_argument("--profile", action="store_true")
    args = p.parse_args()
    kw = fixture()  # fixed previous snapshot, outside measured region
    blob = install_clock(args)
    if args.profile:
        profiler = cProfile.Profile(timer=time.process_time)
        snapshot = profiler.runcall(calculate_calendar_official_ranking, **kw)
        stats = pstats.Stats(profiler)
        for (file, line, name), (cc, nc, tt, ct, _) in stats.stats.items():
            if name in ("ordinal", "season_to_calendar", "calculate_calendar_official_ranking"):
                print(file, line, name, nc, tt, ct)
        print("profile_total_s", stats.total_tt)
        stats.sort_stats("cumulative").print_stats(18)
    else:
        cpu = time.process_time()
        wall = time.perf_counter()
        snapshot = calculate_calendar_official_ranking(**kw)
        wall = time.perf_counter() - wall
        cpu = time.process_time() - cpu
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print(json.dumps(dict(clock_blob=blob, wall_s=wall, cpu_s=cpu, peak_rss_kib=rss,
                              players=len(kw["players"]), results=len(kw["results"]),
                              zeros=len(kw["disciplinary_zeros"]), rows=len(snapshot.rows),
                              counted=sum(len(r.counted_results) for r in snapshot.rows),
                              input_fingerprint=snapshot.input_fingerprint,
                              previous_fingerprint=snapshot.previous_fingerprint,
                              fingerprint=snapshot.fingerprint,
                              payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest())))
    recovered = load_calendar_official_ranking_candidate(
        snapshot.model_dump_json(), expected_fingerprint=snapshot.fingerprint,
        run_id=kw["run_id"], branch_id=kw["branch_id"], week=kw["week"],
        run_calendar=kw["run_calendar"],
    )
    assert recovered == snapshot


if __name__ == "__main__":
    main()
