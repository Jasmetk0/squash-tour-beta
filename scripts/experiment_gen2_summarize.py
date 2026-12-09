#!/usr/bin/env python3
"""Summarize an l2-drive JSONL log: per-week work, reopens, RAM (EXPERIMENT Gen II).

    experiment_gen2_summarize.py LOG.jsonl [LOG2.jsonl ...]

Per week: sum of execute+save of every step logged in that week (the step's
``week`` field is the week AFTER the step, so a transition counts towards
the week it closes), max RSS. Prints a compact JSON per log.
"""
from __future__ import annotations

import json
import sys


def summarize(path):
    weeks, reopens, opens, done = {}, [], [], None
    current = None
    for line in open(path):
        row = json.loads(line)
        op = row.get("op")
        if op == "open":
            opens.append({"wall": row["wall"], "rss_mb": row["VmRSS"] // 1024})
            continue
        if op == "reopen":
            reopens.append({"week": row["week"]["week"], "wall": row["wall"], "rss_mb": row["VmRSS"] // 1024,
                            "hwm_mb": row["VmHWM"] // 1024, "bytes_read": row["counters"]["bytes_read"]})
            continue
        if op == "done":
            done = row
            continue
        if op is not None or "execute" not in row:
            continue
        key = tuple(row["week"]) if row["action"] not in ("transition", "season-transition") else current
        if key is None:
            key = tuple(row["week"])
        current = tuple(row["week"])
        w = weeks.setdefault(key, {"work": 0.0, "save": 0.0, "steps": 0, "rss": 0})
        w["work"] += row["execute"] + sum(row.get(k, 0) for k in ("approve", "draw"))
        w["save"] += row.get("save", 0)
        w["steps"] += 1
        w["rss"] = max(w["rss"], row["VmRSS"])
    ordered = sorted(weeks.items())
    per_week = [{"week": list(k), "s": round(v["work"] + v["save"], 2), "save": round(v["save"], 2),
                 "steps": v["steps"], "rss_mb": v["rss"] // 1024} for k, v in ordered]
    if not per_week:
        return {"log": path, "weeks": 0, "opens": opens, "reopens": reopens}
    seasons = {}
    for w in per_week:
        seasons[w["week"][0]] = round(seasons.get(w["week"][0], 0.0) + w["s"], 1)
    total = sum(w["s"] for w in per_week)
    quart = max(1, len(per_week) // 4)
    return {"log": path, "weeks": len(per_week), "steps_s": round(total, 1),
            "first_quarter_mean_s": round(sum(w["s"] for w in per_week[:quart]) / quart, 2),
            "last_quarter_mean_s": round(sum(w["s"] for w in per_week[-quart:]) / quart, 2),
            "season_s": seasons, "max_rss_mb": max(w["rss_mb"] for w in per_week), "opens": opens, "reopens": reopens,
            "reopen_s": round(sum(r["wall"] for r in reopens), 1),
            "end_to_end_s": done and done["wall"], "store_mb": done and round(done["store_bytes"] / 2**20, 1),
            "final_rss_mb": done and done["VmRSS"] // 1024, "per_week": per_week}


def main():
    for path in sys.argv[1:]:
        out = summarize(path)
        brief = {k: v for k, v in out.items() if k != "per_week"}
        print(json.dumps(brief))


if __name__ == "__main__":
    main()
