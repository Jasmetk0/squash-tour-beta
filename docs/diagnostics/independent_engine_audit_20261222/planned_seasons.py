"""Does planning 25 seasons ahead slow a career down?

Creates the FAX v0.3 career of 1,040 players with 2, 10 and 25 planned seasons, plays the
same three weeks without tournaments, reopens and restores. Nothing else is simulated.
"""

import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path


def measure(seasons):
    from tools import bench_fax_v03_full_season as bench

    with tempfile.TemporaryDirectory() as folder:
        started = time.perf_counter()
        result = bench.run_benchmark(players=1040, seed=7, target_ordinal=3, planned_seasons=seasons,
                                     db_path=Path(folder) / "career.sqlite", verbose=False)
        total = time.perf_counter() - started
    weeks = [week["wall_s"] for week in result["weeks"]]
    return (f"{seasons:2} planned seasons ({76 * seasons} tournaments): week {sum(weeks) / len(weeks):.2f} s, "
            f"open {result['l5_runtime_timings']['open']:.1f} s, whole probe {total:.0f} s")


def main():
    with ProcessPoolExecutor(3, mp_context=get_context("spawn")) as pool:
        for line in pool.map(measure, map(int, sys.argv[1:]) if sys.argv[1:] else (2, 10, 25)):
            print(line)


if __name__ == "__main__":
    main()
