"""Isolated RunCalendar ordinal experiment; not a season/Save benchmark.

Run from the candidate checkout with --ref BASE for baseline and without
--ref for candidate. --source accepts a byte-verified local source copy.
Linux peak RSS is whole-process high-water RSS (KiB), not allocated bytes.
"""
import argparse
import cProfile
import hashlib
import json
from pathlib import Path
import pstats
import resource
import subprocess
import sys
import time
import types

ROOT = Path(__file__).resolve().parents[1]
PATH = "src/beta_engine/domain/calendar/run_calendar.py"
sys.path.insert(0, str(ROOT / "src"))


def load(args):
    if args.ref:
        source = subprocess.check_output(["git", "show", f"{args.ref}:{PATH}"], cwd=ROOT)
    else:
        source = Path(args.source or ROOT / PATH).read_bytes()
    name = "_calendar_ordinal_benchmark"
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(compile(source, PATH, "exec"), module.__dict__)
    blob = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
    return module.RunCalendar, blob


def work(calendar, rounds, operation):
    if operation == "position":
        return sum(calendar.season_to_calendar(s, w).season_week for _ in range(rounds)
                   for s in range(calendar.season_count)
                   for w in range(1, calendar.weeks_per_year + 1))
    return sum(calendar.ordinal(s, w) for _ in range(rounds)
               for s in range(calendar.season_count)
               for w in range(1, calendar.weeks_per_year + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--ref")
    source.add_argument("--source")
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--operation", choices=("ordinal", "position"), default="ordinal")
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive")
    cls, blob = load(args)
    calendar = cls.fax_default()
    if args.profile:
        profiler = cProfile.Profile()
        profiler.runcall(work, calendar, args.rounds, args.operation)
        pstats.Stats(profiler).sort_stats("cumulative").print_stats(10)
        return
    start_cpu = time.process_time()
    start_wall = time.perf_counter()
    checksum = work(calendar, args.rounds, args.operation)
    wall = time.perf_counter() - start_wall
    cpu = time.process_time() - start_cpu
    count = calendar.season_count * calendar.weeks_per_year
    expected = (args.rounds * count * (count - 1) // 2 if args.operation == "ordinal"
                else args.rounds * count * (calendar.weeks_per_year + 1) // 2)
    assert checksum == expected
    print(json.dumps({"blob": blob, "operation": args.operation, "calls": count * args.rounds,
                      "checksum": checksum, "wall_s": wall, "cpu_s": cpu,
                      "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))


if __name__ == "__main__":
    main()
