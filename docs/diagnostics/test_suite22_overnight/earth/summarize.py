"""Aggregate completed diagnostic runs, preserving each individual HTTP record."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from compare import signatures
from measure import ADOPT, CLOSURE, FIFA, PREVIEW

from scripts.profile_native_week_ab import digest, require, write

CASES = {
    "fifa-sample": (FIFA, True, True),
    "w52": (CLOSURE + "[52]", False, True),
    "w80": (CLOSURE + "[80]", False, True),
    "atp_preview": (PREVIEW + "[atp_earth]", True, False),
    "atp_adopt": (ADOPT, True, False),
}
METRICS = {"io", "wall_s", "cpu_s", "VmRSS", "VmHWM"}


def aggregate(rows):
    checks = defaultdict(Counter)
    routes = defaultdict(Counter)
    sql = Counter()
    statuses = Counter()
    for row in rows:
        code = row["status"]
        if code is None:
            require(row["path"] == "/health", "Incomplete request")
            statuses["startup_retry"] += 1
            continue
        statuses[str(code)] += 1
        route = f"{row['method']} {row['path']}"
        totals = routes[route]
        totals["responses"] += 1
        for metric in ("cpu_s", "wall_s"):
            totals[metric] = round(totals[metric] + row[metric], 6)
        for key, counts in row.get("checks", {}).items():
            checks[key].update(counts)
        sql.update(row.get("sql", {}))
    return {
        "http_outcomes": statuses,
        "requests_sha256": digest(rows),
        "routes_by_elapsed": dict(
            sorted(routes.items(), key=lambda p: -p[1]["wall_s"])
        ),
        "sql": sql,
        "checks": dict(checks),
    }


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def execution(name, root, pair):
    node, fixed, sampled = CASES[name]
    raw = load(root / name / "report.json")
    require(raw["passed"] and raw["pytest_exit"] == 0, f"{name}: unsuccessful")
    require(raw["node"] == node, f"{name}: wrong node")
    require(
        raw["fixed_ids"] == fixed and raw["sampling"] == sampled, f"{name}: wrong mode"
    )
    require(
        raw["metadata"] == dict(pair["environment"], commit=pair["baseline"]),
        f"{name}: different environment",
    )
    if name == "fifa-sample":
        require(raw["calendar_input"] == pair["calendar_input"], "Different input")
        require(signatures(raw) == pair["requests"], "Changed FIFA exchange")
        require(raw["tables"] == pair["tables"], "Changed FIFA state")
    return raw


def reports_for(root, output, pair):
    reports = {}
    with (output / "requests.jsonl").open("x", encoding="utf-8") as requests:
        for name in CASES:
            raw = execution(name, root, pair)
            rows = raw.pop("requests")
            for index, row in enumerate(rows):
                record = {"case": name, "index": index, **row}
                requests.write(
                    json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n"
                )
            raw.update(aggregate(rows))
            reports[name] = raw
    return reports


def atp_start(report):
    (stage,) = [s for s in report["stages"] if s["name"] == "_world"]
    return stage["world"], stage["state_fingerprint"], stage["saved_tables_sha256"]


def cold_run(root, arm, pin):
    record = load(root / f"cold-{arm}" / "cold.json")
    origin = load(root / f"fifa-{arm}" / "report.json")
    require(record["passed"] and record["seed_unchanged"], f"{arm}: failed control")
    require(
        record["fixed_ids"] and origin["fixed_ids"], f"{arm}: different identifier mode"
    )
    require(
        record["commit"] == pin == origin["metadata"]["commit"],
        f"{arm}: wrong seed owner",
    )
    require(record["seed_sha256"] == origin["seed_sha256"], f"{arm}: wrong seed")
    return record


def outcomes(record):
    return {
        "driver_sha256": record["driver_sha256"],
        "stages": {
            k: {n: v for n, v in stage.items() if n not in METRICS}
            for k, stage in record["stages"].items()
        },
        "tables_after_restore": record["tables_after_restore"],
    }


def matching_cold(root, pair):
    first = cold_run(root, "a2", pair["baseline"])
    second = cold_run(root, "b2", pair["candidate"])
    facts = outcomes(first)
    require(facts == outcomes(second), "Cold process results differ")
    return {"outcomes_sha256": digest(facts), "runs": {"a2": first, "b2": second}}


def summarize(root, output):
    pair = load(root / "fifa-pair.json")
    output.mkdir()
    reports = reports_for(root, output, pair)
    same_start = atp_start(reports["atp_preview"]) == atp_start(reports["atp_adopt"])
    write(output / "profiles.json", {"same_atp_input": same_start, "reports": reports})
    write(output / "cold.json", matching_cold(root, pair))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.root, args.output)
