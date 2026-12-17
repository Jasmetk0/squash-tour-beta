"""Generated cut-only forecast parity/timing; no service, matches or disk data."""

import argparse
import hashlib
import json
import resource
import time

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
    CalendarRankingRow,
    CalendarRankingWeek,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldCapacity,
)
from beta_engine.domain.tournaments.public_entry_forecast import (
    estimate_entries,
    estimate_entry,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)

CAP = TournamentEntryFieldCapacity.for_main_entrant_count(
    main_entrant_count=8, qualification_draw_size=4, qualifier_spots=2,
)
FLOORS = {"main_points_floor": 15, "qualification_points_floor": 2}


def setup(size):
    clock = RunCalendar(start_year=2030, weeks_per_year=52, season_start_year_week=1, season_count=2)
    week = RunWeekPosition(calendar=clock, season_index=0, week=4)
    ids = [f"player-{i:04d}" for i in range(size)]
    rank_rows = tuple(CalendarRankingRow(rank=i, player_id=p, points=0, counted_results=())
                      for i, p in enumerate(ids[::3], 1))
    snapshot = CalendarOfficialRankingSnapshot(
        run_id="run", branch_id="branch", run_calendar=clock.to_metadata(), week=CalendarRankingWeek(season_index=0, week=4),
        policy=OfficialRankingPolicy(policy_id="synthetic", best_n=15), input_fingerprint="a"*64, rows=rank_rows,
    )
    authority = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id="run", branch_id="branch", event_id="generated", ranking_week=week, ranking_snapshot=snapshot,
        adopted_by_command_id="measure-only",
    )
    def row(player, index, placement):
        return TournamentEntryApplication(
            application_id=f"app-{placement}-{player}", run_id="run", branch_id="branch",
            event_id="generated", player_id=player, entry_window="main" if index % 3 != 1 else "qualification",
            decision_slot_ordinal=placement, nr_tie_break_token=hashlib.sha256(player.encode()).hexdigest(),
        )
    candidates = tuple(row(p, i, 3) for i, p in enumerate(ids))
    scenarios = tuple(tuple(row(p, i, batch) for i, p in enumerate(ids) if (i * 13 + batch) % 5 < 3)
                      for batch in (1, 2))
    return authority, candidates, scenarios


def reference(authority, candidates, scenarios):
    return [estimate_entry(ranking=authority, scenarios=scenarios, applicant=candidate, capacity=CAP, **FLOORS)
            for candidate in candidates]


def optimized(authority, candidates, scenarios):
    return estimate_entries(ranking=authority, scenarios=scenarios, applicants=candidates, capacity=CAP, **FLOORS)


def measured(fn, args):
    wall, cpu = time.perf_counter(), time.process_time()
    out = fn(*args)
    return out, {"wall_s": time.perf_counter() - wall, "cpu_s": time.process_time() - cpu}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", nargs="*", type=int, default=[256, 1000])
    parser.add_argument("--repeat", type=int, default=1, help="Paired repetitions, reversing arm order on alternating repeats")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    for size in args.sizes:
        inputs = setup(size)
        # One warm-up on a single candidate; no warm retained forecast results.
        reference(inputs[0], inputs[1][:1], inputs[2])
        records = []
        for iteration in range(args.repeat):
            methods = (reference, optimized) if iteration % 2 == 0 else (optimized, reference)
            arms = {method.__name__: measured(method, inputs) for method in methods}
            assert ([x.model_dump_json() for x in arms["reference"][0]]
                    == [x.model_dump_json() for x in arms["optimized"][0]])
            records.append({method.__name__: arms[method.__name__][1] for method in methods})
        print(json.dumps({"population": size, "ranked": len(inputs[0].ranking_snapshot.rows),
                          "scenario_applicants": [len(s) for s in inputs[2]],
                          "same_values": True, "pairs": records,
                          "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}),
              flush=True)


if __name__ == "__main__":
    main()
