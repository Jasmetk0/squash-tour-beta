"""Call the unmodified #2161 prepare path with the schedule's UUID fixture hook."""
from pathlib import Path
import runpy
import sys

from experiment_gen2_season import _deterministic_ids


if __name__ == "__main__":
    assert sys.argv[1] == "prepare"
    _deterministic_ids("phase5-frozen-play-256-8-v1")
    segment = Path.cwd().parent / "benchmark/tools/gen2_controlled_bench/segment.py"
    runpy.run_path(str(segment), run_name="__main__")
