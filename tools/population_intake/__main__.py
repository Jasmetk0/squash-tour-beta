"""Write a deterministic population experiment to stdout. Exit 2 for incomplete horizons."""

import argparse
import json
import sys
from pathlib import Path

from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar

from .demand import read_demands
from .projection import project


def main(args=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--world", required=True, help="Local World package ID")
    cli.add_argument("--weeks", required=True, type=int)
    cli.add_argument("--offset", required=True, type=int, help="Year week at Season Week 1")
    cli.add_argument("--start", required=True, type=int)
    cli.add_argument("--seasons", required=True, type=int)
    cli.add_argument("--pool", required=True, type=int)
    cli.add_argument("--seed", required=True, type=int)
    cli.add_argument("--target", type=int, help="Explicit v3 annual input. Omit for default v2 without intake.")
    cli.add_argument("--skip-opening", action="store_true", help="Reproduce the historical W1 omission")
    cli.add_argument("--demand", type=Path, help="JSON tournament scenarios")
    options = cli.parse_args(args)
    try:
        clock = RunCalendar(options.weeks, options.offset, options.start, options.seasons)
        generation = RunCalendarInitialPoolPreviewRequest(
            world_package_id=options.world, seed=options.seed, target_pool_size=options.pool,
        )
        demands = () if options.demand is None else read_demands(options.demand, clock)
        report = project(clock, generation, target=options.target, skip_opening=options.skip_opening,
                         demands=demands)
    except (ValueError, TypeError, OSError, KeyError) as exc:
        cli.error(str(exc))
    json.dump(report, sys.stdout, sort_keys=True, ensure_ascii=False, allow_nan=False)
    print()
    if report["status"] != "complete":
        print("Native annual intake limit exceeded. Only completed seasons are reported.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
