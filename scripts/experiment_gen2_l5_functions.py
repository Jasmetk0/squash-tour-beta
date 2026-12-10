#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Gen II-L5 functional checks on a copy of an L5 store.

1. History queries answered from CLOSED segments (lazy, authenticated, bounded):
   a closed receipt, Edition, published ranking and one historical match detail
   (rallies, timeline, stamina log); each must equal the canonical text of its
   authenticated element. Reports the segments loaded per query.
2. Fork isolation: a fork pointer and the main branch each play one week; neither
   HEAD moves the other's; both pointers pass the replay audit.
3. Restore to an ancestor HALF-WAY back (a different closed/window boundary),
   then one more week on the restored state; the replay audit (with the Restore
   rule) accepts the whole lineage.

Usage: experiment_gen2_l5_functions.py BASE --work DIR
Run WITHOUT G2_* flags in the environment (they are set here).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
os.environ.update({"G2_L5": "1", "G2_SHARE": "1", "G2_INCR": "1"})

from beta_engine.experiment_gen2.l5audit import replay_audit  # noqa: E402
from beta_engine.experiment_gen2.l5store import L5Store  # noqa: E402
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime  # noqa: E402

RUN, BRANCH = "run", "branch"


def _canon(model):
    return json.dumps(model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _play_week(rt, log_path):
    import experiment_gen2_season as season

    args = argparse.Namespace(store=rt.store.path, log=log_path, weeks=1, editions=2, reopen_every=0,
                              trim=False, size=4)
    driver = season._Driver.__new__(season._Driver)
    with open(log_path, "a") as log:
        driver.args, driver.out, driver.rt, driver.store = args, log, rt, rt.store
        driver.runtime, driver.l5, driver.pool, driver.sport = L5Runtime, True, None, False
        driver.counter = rt.store.revision_numbering()
        driver.play_week()
    return hashlib.sha256(json.dumps([p.model_dump(mode="json") for p in rt.cp.players],
                                     sort_keys=True).encode()).hexdigest()


def history_queries(rt):
    from beta_engine.experiment_gen2.runtime_l4 import _event_model

    out = {}
    sink, counters = rt.sink, rt.store.counters
    receipts = rt.closed["tour.receipts"].element_digests(sink)
    text = sink.get_blob(receipts[len(receipts) // 2])
    command_id = json.loads(text)["command_id"]
    before, t = counters.segments_loaded, time.perf_counter()
    receipt = rt.history_receipt(command_id)
    out["receipt"] = {"equal": receipt is not None and _canon(receipt) == text,
                      "s": round(time.perf_counter() - t, 4), "segments": counters.segments_loaded - before}
    editions = rt.closed["tour.editions"].element_digests(sink)
    text = sink.get_blob(editions[0])
    edition_id = json.loads(text)["edition"]["edition_id"]
    before, t = counters.segments_loaded, time.perf_counter()
    authority = rt.history_edition(edition_id)
    out["edition"] = {"equal": authority is not None and _canon(authority) == text,
                      "s": round(time.perf_counter() - t, 4), "segments": counters.segments_loaded - before}
    rankings = rt.closed["tour.rankings"].element_digests(sink)
    text = sink.get_blob(rankings[1])
    week = json.loads(text)["week"]
    t = time.perf_counter()
    snapshot = rt.ranking_at(rt.clock.ordinal(week["season_index"], week["week"]))
    out["ranking"] = {"equal": snapshot is not None and _canon(snapshot) == text,
                      "s": round(time.perf_counter() - t, 4), "closed_rankings": len(rankings)}
    events = rt.closed["cp.events"].element_digests(sink)
    for digest in events:
        text = sink.get_blob(digest)
        event = _event_model(json.loads(text)).model_validate_json(text)
        accepted = getattr(event, "accepted", ()) or ()
        if accepted:
            wanted = accepted[0]
            break
    before, t = counters.segments_loaded, time.perf_counter()
    found = rt.match_detail(wanted.match_id)
    detail = json.loads(_canon(found))
    out["match_detail"] = {"equal": _canon(found) == _canon(wanted), "s": round(time.perf_counter() - t, 4),
                           "segments": counters.segments_loaded - before, "bytes": len(_canon(found)),
                           "keys": sorted(detail)[:12]}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--work", required=True)
    args = parser.parse_args()
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    path = str(work / "functions.l5")
    for suffix in ("", "-wal", "-shm"):
        Path(path + suffix).unlink(missing_ok=True)
        if Path(args.base + suffix).exists():
            shutil.copy(args.base + suffix, path + suffix)
    report, ok = {}, True

    rt = L5Runtime.open(L5Store(path), RUN, BRANCH)
    report["history"] = history_queries(rt)
    ok &= all(v["equal"] for v in report["history"].values())

    # ---- fork isolation
    main_before = rt.store.branch_head(RUN, BRANCH)
    rt.fork("fork-a", "fork-a-0001")
    rt.close()
    fork = L5Runtime.open(L5Store(path), RUN, BRANCH, pointer="fork-a")
    fork_players = _play_week(fork, str(work / "fork.jsonl"))
    fork_head = fork.store.branch_head(RUN, "fork-a")
    fork.close()
    main_after_fork = L5Store(path).branch_head(RUN, BRANCH)
    rt = L5Runtime.open(L5Store(path), RUN, BRANCH)
    main_players = _play_week(rt, str(work / "main.jsonl"))
    rt.close()
    report["fork"] = {
        "main_untouched_by_fork": main_after_fork == main_before,
        "fork_untouched_by_main": L5Store(path).branch_head(RUN, "fork-a") == fork_head,
        "same_week_same_sporting_outcome": fork_players == main_players,
    }
    ok &= report["fork"]["main_untouched_by_fork"] and report["fork"]["fork_untouched_by_main"]

    # ---- restore half-way back, continue one week
    rt = L5Runtime.open(L5Store(path), RUN, BRANCH)
    ancestors = rt.ancestors()
    target_id, _ = ancestors[len(ancestors) // 2]
    week_before = rt.cp.week.model_dump(mode="json")
    t = time.perf_counter()
    rt.restore(target_id, "restore-0001")
    restore_s = time.perf_counter() - t
    week_restored = rt.cp.week.model_dump(mode="json")
    _play_week(rt, str(work / "restored.jsonl"))
    week_after = rt.cp.week.model_dump(mode="json")
    rt.close()
    report["restore"] = {"target": target_id, "ancestors": len(ancestors), "week_before": week_before,
                         "week_restored": week_restored, "week_after_one_more": week_after,
                         "restore_s": round(restore_s, 2)}
    ok &= week_restored != week_before and week_after != week_restored

    # ---- replay audit of both pointers (Restore and fork revisions included)
    for pointer in (BRANCH, "fork-a"):
        t = time.perf_counter()
        try:
            result = replay_audit(L5Store(path), RUN, pointer)
            report[f"replay_{pointer}"] = {**result, "s": round(time.perf_counter() - t, 1)}
        except Exception as exc:  # noqa: BLE001 - recorded as a failure
            report[f"replay_{pointer}"] = {"error": f"{type(exc).__name__}: {exc}"[:300]}
            ok = False
    report["pass"] = bool(ok)
    print(json.dumps(report, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
