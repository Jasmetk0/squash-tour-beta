"""Add up the per-command lines of ``play`` by season and by command.

    python -m tools.gen2_growth.summary commands.jsonl --output summary.json
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

WEEKS = 61
SUMS = ("wall_s", "cpu_s", "preview_s", "execute_s", "save_wall_s", "save_cpu_s", "parts_wall_s", "flush_wall_s",
        "after_wall_s", "deflate_n", "deflate_wall_s", "deflate_cpu_s", "deflate_raw", "deflate_body", "blobs_read",
        "bytes_read", "blobs_written", "bytes_written", "segments_loaded", "bloom_positive")
MAXIMA = ("wall_s", "save_wall_s", "deflate_longest_s", "deflate_largest_raw")


def read(path):
    """One row per Saved revision. A repeated or missing revision means a mixed log."""
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]
    numbers = [int(row["revision"].split("-")[-1]) for row in rows]
    if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
        raise ValueError("The log does not hold one uninterrupted career")
    if any(row["deflate_outside_save"] for row in rows):
        raise ValueError("A text was compressed outside its Save")
    return rows


def _add(group, row):
    group["n"] += 1
    for key in SUMS:
        group[key] += row[key]
    for key in MAXIMA:
        group["max_" + key] = max(group["max_" + key], row[key])


def _plain(group):
    return {key: round(value, 4) if isinstance(value, float) else value for key, value in sorted(group.items())}


def summarize(rows):
    seasons = defaultdict(lambda: {"all": defaultdict(int), "actions": defaultdict(lambda: defaultdict(int))})
    for row in rows:
        season = seasons[row["ordinal"] // WEEKS]
        _add(season["all"], row)
        _add(season["actions"][row["action"]], row)
        for key in ("rss_mib", "db_bytes"):
            if key in row:
                season[key] = row[key]
        season["last"] = [row["revision"], row["root"]]
    return {str(key): {**value, "all": _plain(value["all"]),
                       "actions": {name: _plain(group) for name, group in sorted(value["actions"].items())}}
            for key, value in sorted(seasons.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    result = {"schema": "gen2.growth.commands.v1", "seasons": summarize(read(options.log))}
    options.output.write_text(json.dumps(result, indent=1, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
