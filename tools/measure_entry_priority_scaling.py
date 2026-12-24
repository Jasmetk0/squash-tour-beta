"""Synthetic load of the v2 Entry result over many seasons.

It plays only the Entry decisions (domain resolver and list closing) of a
reduced synthetic population on the shape of a FAX season: 61 weeks, 76
Editions, two decision slots a week. No match, ranking, Saved head or SQLite is
involved, so the output says how one decision grows with career length and
nothing about the length of a real season. Usage::

    PYTHONPATH=src:. python tools/measure_entry_priority_scaling.py --seasons 50 --players 40
"""

import argparse
import json
import random
import resource
import time

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.canonical_records import dumped_bytes
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryOpening, EntryPreference, FrozenEntryPortfolioV2, close_entry_lists, resolve_entry_portfolio,
)

WEEKS, EDITIONS = 61, 76


def measure(seasons, players, seed=1):
    rng = random.Random(seed)
    clock = RunCalendar.fax_default(start_year=2030, season_count=seasons)
    names = [f"player-{index:04d}" for index in range(players)]
    editions = {}  # edition -> (first Entry week, Main close, Final Commitment); the Draw is one week later
    for index in range(seasons * EDITIONS):
        final = 8 + index * WEEKS // EDITIONS
        editions[f"edition-{index:05d}"] = (final - 7, final - 2, final)
    live, occupied, rows = (), (), []
    for season in range(seasons):
        cpu, applications, slowest = time.process_time(), 0, 0.0
        for week in range(season * WEEKS + 1, (season + 1) * WEEKS + 1):
            due = [(e, main, final) for e, (start, main, final) in editions.items() if start <= week <= final]
            for slot in (1, 2) if due else ():
                began = time.process_time()
                gone = {e for e in {a.edition_id for a in live} if editions[e][2] + 1 < week}
                live, occupied, closed = close_entry_lists(live, occupied, gone)
                openings = tuple(EntryOpening(
                    edition_id=e, window="main" if week <= main else "qualification", source_fingerprint="0" * 64,
                    final_commitment=(week, slot) == (final, 2)) for e, main, final in due)
                choices = [EntryPreference(player_id=p, edition_id=e, interested=rng.random() < 0.85,
                                           score=rng.random(), evidence="1" * 64) for p in names for e, *_ in due]
                result = resolve_entry_portfolio(FrozenEntryPortfolioV2(
                    run_id="run", branch_id="branch", slot=slot, applications=live, openings=openings,
                    week=RunWeekPosition(calendar=clock, season_index=season, week=(week - 1) % WEEKS + 1),
                    eligible=tuple(c.key for c in choices), occupied_priorities=occupied, closed=closed), choices)
                live, occupied = result.applications, result.occupied_priorities
                applications += sum(row.applications for row in closed)
                slowest = max(slowest, time.process_time() - began)
        rows.append({
            "season": season + 1, "cpu_s": round(time.process_time() - cpu, 2),
            "slowest_decision_ms": round(slowest * 1000, 1), "closed_applications": applications,
            "result_bytes": len(dumped_bytes(result)), "live_applications": len(live),
            "occupied_bytes": sum(len(dumped_bytes(row)) for row in occupied),
            "ranges": sum(len(row.ranges) for row in occupied),
            "numbers": sum(last - first + 1 for row in occupied for first, last in row.ranges),
            "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10,
        })
        print(json.dumps(rows[-1]), flush=True)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seasons", type=int, default=50)
    parser.add_argument("--players", type=int, default=40)
    arguments = parser.parse_args()
    measure(arguments.seasons, arguments.players)
