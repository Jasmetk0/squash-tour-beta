"""Check Phase 3 summaries against artifacts of the pinned Gen II matrix.

Python 3.11+, standard library only. Run after extracting each job's evidence zip:
    python verify_matrix.py career.json /path/to/career
Pass --negative to exercise tamper detection. This rechecks archived evidence.
It cannot replace running the real engine or establish the provenance of an
arbitrary archive. Authenticate the source workflow and artifact before use.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


PINS = {
    "original": "02d8173b95afd7415e0ea51ad31add79e69d1a00",
    "integrated": "580e8ffb6d095c5f932e9aa7b209dce547338a6f",
    "sequential": "e8fb488147ea606d6083334c53c3f381c972e970",
    "candidate": "cf978b137d563ec4e8ae978e142594f44aaddd09",
    "schedule": "77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value):
    canonical = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def trace_rows(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.startswith('{"op":')]


def read_trial(directory, settings, label):
    result = read(directory / f"{label}.json")
    args = settings["args"]
    trace = []
    for offset in [*range(0, args["weeks"], args["block"]), args["weeks"]]:
        rows = trace_rows(directory / f"{label}-{offset}.jsonl")
        length = min(args["block"], args["weeks"] - offset)
        expected = ["week"] * length if length else ["restart_inspect", "replay"]
        require([row["op"] for row in rows] == ["open", *expected, "closed"], "segment order")
        if trace:
            for field in ("logical", "root"):
                require(trace[-2][field] == rows[0][field], f"restart {field}")
        trace.extend(rows)
    return result, trace


def logical_proof(week):
    row = {name: week[name] for name in ("logical", "inspected", "developed", "commands", "matches")}
    row["saved"] = [revision for revision, _ in week["saved"]]
    return row


def verify_game(rows, game, settings):
    weeks = [row for row in rows if row["op"] == "week"]
    args = settings["args"]
    require(len(weeks) == args["weeks"], "week count")
    require(rows[0]["logical"]["career"] == game["initial_career"], "initial career")
    changed = 0
    boundaries = []
    for index, row in enumerate(weeks):
        require(row["n"] == index, "week order")
        season, week = divmod(index + 4, args["width"])
        require(row["logical"]["week"] == [season, week + 1], "calendar")
        if week == 0:
            boundaries.append(index + 1)
        require(row["saved"][-1] == [row["logical"]["head"], row["root"]], "end of week save")
        require(0 <= row["developed"] <= args["population"], "player count")
        changed += row["developed"]
    require(boundaries == game["boundaries"], "season transitions")
    require(changed == game["changed_player_weeks"], "attribute changes")
    require(weeks[-1]["logical"]["career"] == game["final_career"], "final career")
    require(weeks[-1]["logical"]["history"] == game["history"], "history")
    require(sha([row["logical"]["career"] for row in weeks]) == game["career_proof"], "weekly career")
    require(sha([row["saved"] for row in weeks]) == game["saved_proof"], "revision roots")
    require(sha([logical_proof(row) for row in weeks]) == game["logical_proof"], "ordered evidence")
    inspections = [row["inspection_sha256"] for row in rows if row["op"] in {"week", "restart_inspect"}]
    require(sha(inspections) == game["inspect_proof"], "inspections")
    for field, summary in (("saved", "saves"), ("matches", "matches"), ("commands", "commands")):
        require(sum(len(row[field]) for row in weeks) == game[summary], field)
    return weeks


def verify_replay(rows, game):
    replay, = [row for row in rows if row["op"] == "replay"]
    report = replay["report"]
    require(report["steps"] == game["commands"], "replayed commands")
    require(report["revisions"] == game["saves"], "replayed revisions")
    require(report["head"] == rows[-4]["logical"]["head"], "replay head")
    require(report["anchor"] == "not-used" and report["started_at"] == rows[0]["logical"]["head"], "audit anchor")
    require(replay["pool"] == game["replay_pool"], "replay counters")
    require(replay["wall"] == game["replay"], "replay time")
    for stats in (game["pool"], game["replay_pool"]):
        expected = 2 * game["matches"] if game["arm"] in "CD" else 0
        require(stats.get("reused_results", 0) == expected, "reuse")
        require((stats.get("calls", 0) > 0) == (game["arm"] == "D"), "native mode")
        require(not stats.get("fallback", 0) and not stats.get("parent_fallback", 0), "fallback")


def verify_resources(rows, game, weeks):
    closing = [row for row in rows if row["op"] == "closed"]
    require(sum(p["wall"] for p in game["processes"]) == game["total_wall"], "wall")
    require(sum(week["wall"] for week in weeks) == game["play_wall"], "play wall")
    require(rows[0]["wall"] == game["initial_open"], "opening")
    require([row["wall"] for row in rows[1:] if row["op"] == "open"] == game["cold_reopen"], "reopen")
    require(rows[-3]["wall"] == game["restart_inspect"], "restart inspect")
    require(len(closing) == len(game["processes"]), "process count")
    require(max(p["tree_peak_kib"] for p in game["processes"]) == game["tree_peak_kib"], "RSS")
    require(max(p["parent_hwm_kib"] for p in closing) == game["parent_hwm_kib"], "parent HWM")
    require(max(row["db_wal_bytes"] for row in weeks) == game["peak_db_wal_bytes"], "WAL")
    require(closing[-1]["db_bytes"] == game["db_bytes"], "database size")
    for field in ("child_cpu", "parent_cpu"):
        require(sum(row[field] for row in closing) == game[field], field)
    summary = Counter()
    for week in weeks:
        summary.update(week["times"])
    require(dict(summary) == game["times"], "timings")
    for band in game.get("matched_windows", []):
        selection = [w for w in weeks if w["logical"]["week"][0] == band["season"]
                     and band["first_week"] <= w["logical"]["week"][1] - 1 <= band["last_week"]]
        for field in ("wall", "cpu"):
            require(sum(w[field] for w in selection) == band[field], f"matched {field}")
        for key in ("commands", "saved", "matches"):
            require(sum(len(w[key]) for w in selection) == band["counts"][key], f"matched {key}")
        for op in ("slot", "save", "transition", "inspect"):
            key = "next-slot" if op == "slot" else op
            require(sum(w["times"][key] for w in selection) == band[op], f"matched {op}")
        require(selection[-1]["db_wal_bytes"] == band["db_wal_bytes_at_end"], "matched db")
        require(max(w["parent_hwm_kib"] for w in selection) == band["max_parent_hwm_kib"], "matched HWM")


def verify_one(rows, game, settings):
    weeks = verify_game(rows, game, settings)
    verify_replay(rows, game)
    verify_resources(rows, game, weeks)


def verify_tamper_checks(rows, game, settings):
    checks = [
        (rows[1]["logical"]["career"], "attributes"),
        (rows[1]["logical"]["career"], "health"),
        (rows[1]["logical"]["career"], "ranking"),
        (rows[1]["logical"]["history"]["lifecycle.states"], 1),
        (rows[1]["commands"][0], 2),
        (rows[1]["matches"][0], 1),
        (rows[1]["saved"][0], 1),
        (rows[1], "inspection_sha256"),
        (rows[-2]["report"], "steps"),
        (rows[-2]["report"], "head"),
        (rows[-2], "pool"),
        (rows[-1], "db_bytes"),
    ]
    for container, key in checks:
        previous = container[key]
        container[key] = "altered"
        try:
            verify_one(rows, game, settings)
        except ValueError:
            pass
        else:
            raise RuntimeError(f"Undetected change in {key}")
        finally:
            container[key] = previous
    return len(checks)


def verify(summary, directory, negative_checks):
    settings = read(directory / "settings.json")
    require(summary["settings"] == settings, "source settings")
    pins = dict(PINS)
    if "D" not in settings["args"]["order"]:
        del pins["candidate"]
    require(settings["pins"] == pins, "runtime commits")
    order = settings["args"]["order"]
    require(order.startswith("B") and len(order) == len(summary["trials"]), "trial count")
    for index, (arm, trial) in enumerate(zip(order, summary["trials"], strict=True), start=1):
        label = f"{index}{arm}"
        game, rows = read_trial(directory, settings, label)
        game.pop("rankings")
        require(game == trial, f"summary {label}")
        require(game["trial"] == label and game["arm"] == arm, "arm order")
        require(game["sha256"] == settings["sha256"], "input hash")
        verify_one(rows, game, settings)
        shared = ["career_proof", "initial_career", "logical_proof"]
        if arm != "A":
            shared.extend(("saved_proof", "inspect_proof"))
        for key in shared:
            require(game[key] == summary["trials"][0][key], f"reference {key}")
        negatives = verify_tamper_checks(rows, game, settings) if negative_checks else 0
        print("PASS", label, game["matches"], "matches,", game["saves"], "saves,", negatives, "rejected changes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--negative", action="store_true")
    args = parser.parse_args()
    verify(read(args.summary), args.directory, args.negative)
