"""Recover aggregate telemetry of the historical giant runs from their job logs.

Artifacts of November and December 2026 expired after 14 days. The harness also
printed every record as ``GIANT_LOAD {json}``, and job logs live longer:

    gh api --allow-escape-sequences repos/OWNER/REPO/actions/jobs/ID/logs > NAME.log
    python -m tools.paired_engine_bench.history LOGS --out history.json

Only aggregates are kept: no player, entrant or result leaves the log.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median

MARK = "GIANT_LOAD "
ENDINGS = ("failed", "budget_exhausted", "finished", "stopped_after_week")


def records(lines):
    """Records of one log; a line cut by a killed job is skipped."""
    for line in lines:
        _, mark, text = line.partition(MARK)
        if mark:
            try:
                yield json.loads(text)
            except ValueError:
                continue


def summarize_log(lines) -> dict:
    rows = list(records(lines))
    weeks = [r for r in rows if r["kind"] == "week_completed"]
    saves = [r["duration_seconds"] for r in rows if r["kind"] == "save"]
    ending = next((r for r in reversed(rows) if r["kind"] in ENDINGS), None)
    started = next((r for r in rows if r["kind"] == "initialized"), None)
    last = weeks[-1] if weeks else {}
    return {
        "players": started["players"] if started else None,
        "initialized_s": started["elapsed_seconds"] if started else None,
        "outcome": (ending.get("message") or ending["kind"]) if ending else "log ends without a result",
        "last_saved_week": [last["season"], last["week"]] if last else None,
        "last_saved_elapsed_s": last.get("elapsed_seconds"),
        "editions": last.get("editions_completed"),
        "matches": sum(r["match_count"] for r in rows if r["kind"] == "edition_completed"),
        "save": {"count": len(saves), "median_s": median(saves), "last_s": saves[-1]} if saves else None,
        "peak_rss_mib": round(last["max_rss_kib"] / 1024, 1) if last else None,
        "database_mib": round(last["sqlite_total_bytes"] / 1024 ** 2, 1) if last else None,
        "elapsed_by_week_s": {str(r["week"]): r["elapsed_seconds"] for r in weeks if r["season"] == 0},
        "week_duration_s": {str(r["week"]): r["duration_seconds"] for r in weeks if r["season"] == 0},
    }


def event_results(lines) -> dict:
    return {r["edition_id"]: (r["entrant_ids"], [(x["player_id"], x.get("main_points")) for x in r["results"]])
            for r in records(lines) if r["kind"] == "edition_completed"}


def result_agreement(logs: dict) -> dict:
    """Did separate historical runs award the same results in their common events?"""
    results = {name: event_results(lines) for name, lines in logs.items()}
    reference = max(results, key=lambda name: len(results[name]))
    compared = {}
    for name, events in results.items():
        if name != reference:
            common = events.keys() & results[reference].keys()
            compared[name] = {"common_events": len(common),
                              "different": sum(events[e] != results[reference][e] for e in common)}
    return {"reference": reference, "runs": compared}


def host_spread(runs: dict, groups: dict) -> dict:
    """Spread of the same engine and workload over separately allocated machines."""
    spread = {}
    for title, names in groups.items():
        clocks = [runs[name]["elapsed_by_week_s"] for name in names]
        week = max(set.intersection(*map(set, clocks)), key=int)
        seconds = [clock[week] for clock in clocks]
        spread[title] = {"runs": names, "week": int(week), "elapsed_s": seconds,
                         "slowest_to_fastest": round(max(seconds) / min(seconds), 3)}
    return spread


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("logs", type=Path, help="folder with one NAME.log per historical job")
    parser.add_argument("--same-engine", action="append", default=[], metavar="TITLE=NAME,NAME",
                        help="runs of one engine on separate machines; repeat for each group")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logs = {p.stem: p.read_text(encoding="utf-8", errors="replace").splitlines() for p in sorted(args.logs.glob("*.log"))}
    if not logs:
        parser.error("no .log files found")
    groups = {title: names.split(",") for title, _, names in (g.partition("=") for g in args.same_engine)}
    runs = {name: summarize_log(lines) for name, lines in logs.items()}
    report = {"schema": "paired_engine_bench.history.v1", "result_agreement": result_agreement(logs),
              "same_engine_spread": host_spread(runs, groups), "runs": runs}
    args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
