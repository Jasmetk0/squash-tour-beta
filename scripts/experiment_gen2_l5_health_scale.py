#!/usr/bin/env python
"""Paired K-27 pilot on authenticated experimental L5 stores, Linux/one process per invocation."""

from __future__ import annotations

import argparse
import hashlib
import json
import resource
import sqlite3
import time
from pathlib import Path

import experiment_gen2_season as season
from beta_engine.experiment_gen2.l2 import HEALTH_KEY
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True) + "\n")


def read_json(path):
    return json.loads(path.read_text())


def backup(source, target):
    assert not target.exists(), target
    with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as src, sqlite3.connect(target) as dst:
        src.backup(dst)


def dump(model):
    return model.model_dump(mode="json")


def drive(options):
    work, name = options.work, options.name
    path = work / f"{name}-{options.mode}.l5"
    backup(work / f"{name}-base.l5", path)
    proof = options.mode == "proof"
    match_weeks = {}
    args = argparse.Namespace(store=str(path), weeks=7, editions=1, size=4, reopen_every=0, trim=False)
    with (work / f"{name}-{options.mode}.jsonl").open("x") as log:
        driver = season._Driver(args, log)
        driver.sport = proof
        try:
            assert (driver.rt.cp.week.season_index, driver.rt.cp.week.week) == (0, 4)
            assert len(driver.rt.cp.players) == 128
            if proof:
                with (work / f"{name}-sports.jsonl").open("x") as ledger:
                    def capture(runtime, result, new_events, action):
                        events = runtime.cp.events[-new_events:] if new_events else ()
                        body = {
                            "action": action, "result": result, "events": [dump(event) for event in events],
                            "receipt": dump(runtime.state.receipts[-1]), "checkpoint": runtime.cp_fp,
                            "tour": runtime.tour_fingerprint,
                        }
                        if action in ("transition", "season-transition"):
                            body.update(ranking=dump(runtime.state.rankings[-1]), health=dump(runtime.health),
                                        lifecycle=dump(runtime.lifecycle[runtime.cp.week.ordinal]))
                        if action == "next-slot":
                            week = runtime.cp.week.week
                            for event in events:
                                for match in getattr(event, "accepted", ()) or ():
                                    match_weeks.setdefault(week, []).append(match.match_id)
                        ledger.write(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n")
                        return runtime.cp_fp

                    season.sporting_digest = capture
                    driver.run()
            else:
                driver.run()
            assert (driver.rt.cp.week.season_index, driver.rt.cp.week.week) == (1, 1)
            final = {"head": driver.rt.head_id, "root": driver.rt.head_root, "cp": driver.rt.cp_fp,
                     "tour": driver.rt.tour_fingerprint, "health": driver.rt.health.fingerprint}
        finally:
            driver.rt.close()
            driver.store.close()
    records = [json.loads(line) for line in (work / f"{name}-{options.mode}.jsonl").read_text().splitlines()]
    assert records[-1]["op"] == "done" and not any(r.get("op") == "stop" for r in records)
    metrics = {"wall_s": records[-1]["wall"], "peak_rss_kib": records[-1]["VmHWM"]}
    write_json(work / f"{name}-{options.mode}-summary.json", {**final, **metrics, "match_weeks": match_weeks})
    print(json.dumps({"engine": name, "phase": options.mode, **metrics, "match_weeks": match_weeks}))


def cold(options):
    work, name = options.work, options.name
    started = time.perf_counter()
    store = L5Store(str(work / f"{name}-hot.l5"))
    rt = L5Runtime.open(store, "run", "branch", semantic=True)
    wall = time.perf_counter() - started
    try:
        # Sample before any full-history query allocates old weeks.
        metrics = {"wall_s": round(wall, 6), "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "retained_models": len(rt._saved_health),
                   "retained_payload_rows": len(rt.payload["content"][HEALTH_KEY]["states"]),
                   "retained_window": len(rt.windows["health.states"].objs),
                   "closed": rt.closed["health.states"].base, "lifecycle": len(rt.lifecycle),
                   "checkpoint": rt.cp_fp, "tour": rt.tour_fingerprint}
    finally:
        rt.close()
        store.close()
    write_json(work / f"{name}-cold-{options.rep}.json", metrics)
    print(json.dumps({"engine": name, "phase": "cold", **metrics}))


def full_health(options):
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2 import l5health
    from beta_engine.experiment_gen2.l5audit import lineage, replay_audit

    work, name = options.work, options.name
    store = L5Store(str(work / f"{name}-hot.l5"))
    rt = L5Runtime.open(store, "run", "branch")
    try:
        chain = lineage(store, "run", "branch")
        saved = []
        for rid, root in chain:
            header = store.read_header("run", rid, root)
            saved.append([rid, header["steps"], header["checkpoint_fingerprint"], header["tour_fingerprint"]])
        digests = l5health.saved_digests(rt)
        assert len(digests) == rt.cp.week.ordinal + 1
        with (work / f"{name}-health.jsonl").open("x") as record:
            for ordinal, digest in enumerate(digests):
                # Decode and identity-check each exact historical Saved model.
                model = dump(rt.saved_health_at(ordinal))
                assert canonical_hash(model) == digest
                record.write(json.dumps(model, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n")
        receipt = {"source": rt.summary["facts"]["migrated_from"], "saved": saved,
                   "health_list_sha256": l5health.audit_saved(rt), "health_weeks": len(digests)}
    finally:
        rt.close()
    try:
        receipt["replay"] = replay_audit(store, "run", "branch")
    finally:
        store.close()
    write_json(work / f"{name}-audit.json", receipt)


def same_records(path, other):
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as left, other.open("rb") as right:
        for index, line in enumerate(left, 1):
            compared = right.readline()
            assert line == compared, f"{path.name} differs at record {index}"
            digest.update(line)
            count += 1
        assert not right.read(1), f"extra rows in {other.name}"
    assert count
    return {"records": count, "sha256": digest.hexdigest()}


def continue_legacy(options):
    work, name = options.work, options.name
    path = work / f"{name}-continued.l5"
    backup(work / "old-hot.l5", path)
    args = argparse.Namespace(store=str(path), weeks=1, editions=1, size=4, reopen_every=0, trim=False)
    with (work / f"{name}-continued.jsonl").open("x") as log:
        driver = season._Driver(args, log)
        try:
            rt = driver.rt
            before = rt.head_root
            assert (rt.cp.week.season_index, rt.cp.week.week) == (1, 1)
            driver.run()
            assert (rt.cp.week.season_index, rt.cp.week.week) == (1, 2)
        finally:
            driver.rt.close()
            driver.store.close()
    store = L5Store(str(path))
    rt = L5Runtime.open(store, "run", "branch")
    try:
        witness = {"source_root": before, "root": rt.head_root, "head": rt.head_id,
                   "checkpoint": rt.cp_fp, "tour": rt.tour_fingerprint,
                   "closing_policy": store.get_json(rt.header["summary"])["closing_policy"],
                   "weeks": [week.fingerprint for week in rt._saved_health],
                   "closed": rt.closed["health.states"].base}
        assert witness["root"] != before and witness["closed"] == 0
        assert len(witness["weeks"]) == rt.cp.week.ordinal + 1
        write_json(work / f"{name}-continued.json", witness)
    finally:
        rt.close()
        store.close()


def compare(options):
    work = options.work
    sports = same_records(work / "old-sports.jsonl", work / "new-sports.jsonl")
    health = same_records(work / "old-health.jsonl", work / "new-health.jsonl")
    old, new = (read_json(work / f"{name}-audit.json") for name in ("old", "new"))
    assert old == new
    assert old["replay"]["steps"] == sports["records"]
    assert old["health_weeks"] == health["records"]
    report = {"sporting_commands": sports, "saved_health": health, "health_list_sha256": old["health_list_sha256"],
              "source": old["source"], "saved_revisions": len(old["saved"]), "replay": old["replay"]}
    cold_groups = []
    matches = []
    for name in ("old", "new"):
        hot, proof = (read_json(work / f"{name}-{mode}-summary.json") for mode in ("hot", "proof"))
        # Proof instrumentation is separate from the benchmark. Bind both runs to the same physical head.
        keys = ("head", "root", "cp", "tour", "health")
        assert all(hot[key] == proof[key] for key in keys)
        match_weeks = proof["match_weeks"]
        matches.append(match_weeks)
        ids = [ident for group in match_weeks.values() for ident in group]
        assert len(match_weeks) >= 4 and len(set(ids)) == len(ids), match_weeks
        cold = [read_json(work / f"{name}-cold-{rep}.json") for rep in (1, 2, 3)]
        assert all(r["checkpoint"] == hot["cp"] and r["tour"] == hot["tour"] for r in cold)
        counts = {key: cold[0][key] for key in ("retained_models", "retained_payload_rows", "retained_window",
                                               "closed", "lifecycle")}
        keep = old["health_weeks"] if name == "old" else 1
        assert all(all(row[k] == counts[k] for k in counts) for row in cold)
        assert [counts[key] for key in ("retained_models", "retained_payload_rows", "retained_window")] == [keep] * 3
        assert counts["closed"] + keep == old["health_weeks"] == counts["lifecycle"]
        cold_groups.append((cold[0]["checkpoint"], cold[0]["tour"]))
        report[name] = {"hot_s": hot["wall_s"], "hot_peak_kib": hot["peak_rss_kib"], **counts,
                        "cold_s": [row["wall_s"] for row in cold],
                        "cold_peak_kib": [row["peak_rss_kib"] for row in cold]}
    assert matches[0] == matches[1] and cold_groups[0] == cold_groups[1]
    report["matches_by_week"] = {week: len(group) for week, group in matches[0].items()}
    legacy = read_json(work / "old-continued.json")
    assert legacy == read_json(work / "new-continued.json")
    assert legacy["source_root"] == read_json(work / "old-hot-summary.json")["root"]
    report["ordinary_l5_continuation"] = {"past_weeks": len(legacy["weeks"]), "root": legacy["root"],
                                          "checkpoint": legacy["checkpoint"], "closing_policy": legacy["closing_policy"]}
    report["population_at_start"] = 128
    write_json(work / "k27-scale.json", report)
    print(json.dumps(report, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode, run in (("hot", drive), ("proof", drive), ("cold", cold), ("health", full_health),
                      ("continue-legacy", continue_legacy)):
        command = sub.add_parser(mode)
        command.add_argument("name", choices=("old", "new"))
        if mode == "cold":
            command.add_argument("rep", type=int)
        command.set_defaults(run=run)
    sub.add_parser("compare").set_defaults(run=compare)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
