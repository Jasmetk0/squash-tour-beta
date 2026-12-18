"""Optional local anchor-free audit of an owned generated partial S2 W9."""

from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import asdict
import json
from pathlib import Path
import resource
import shutil
import sqlite3
import time

from beta_engine.experiment_gen2.l5store import Counters, L5Store
from tests.support.gen2_native import NativeCareer

from .auto_entry_capacity import AdmissionStopped, CapacityGate, MIB, deadline_arg
from .auto_entry_endurance_resume import _records
from .auto_entry_resources import observe
from .auto_entry_scale import checkpoint, digest, replay


def no_pending_wal(path):
    wal = path.with_name(path.name + "-wal")
    return not wal.exists() or wal.stat().st_size == 0


def inspect_partial(path, run, branch, *, head, root, revisions, sha256):
    if not no_pending_wal(path) or digest(path) != sha256:
        raise ValueError("Require the exact checkpointed original, without pending WAL")
    store = object.__new__(L5Store)
    store.run_id, store.counters = run, Counters()
    store.db = sqlite3.connect(path.as_uri() + "?immutable=1", uri=True)
    with closing(store):
        store._require_format()
        if store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise ValueError("Partial audit only accepts a clean Saved store")
        chain = store.authenticated_lineage(run, branch, expected_head=(head, root))
        if len(chain) != revisions or store.revision_count() != revisions:
            raise ValueError("Unexpected history length or history outside source branch")
        origin = chain[-1][2]["change_summary"]["native_creation"]
        if origin["edition_package"]["package_id"] != "generated-automatic-portfolio-scale":
            raise ValueError("Only exact owned generated witness fixtures are eligible")
        receipt_rows = _records(store, chain[0][2], "tour.receipts")
        transitions = _records(store, chain[0][2], "tour.transitions")
        week = transitions[-1]["target_week"]
        if (week["season_index"], week["week"]) != (1, 9):
            raise ValueError("Expected partial S2 W9, not an expiry or two-season result")
        current = [r["result"] for r in receipt_rows if r["command_id"].startswith("portfolio-play-s2-w9-slot-")]
        if [r["slot"] for r in current] != [1, 2, 3, 4, 5] or sum(len(r["match_ids"]) for r in current) != 11:
            raise ValueError("Unexpected prefix of actual S2 W9 simulated matches")
        if any(r["command_id"].startswith("portfolio-publish-synthetic-two-seasons-2-") for r in receipt_rows):
            raise ValueError("Expected no signed S2 tournament publication")
        if not receipt_rows or receipt_rows[-1]["result"] != current[-1]:
            raise ValueError("Last signed command must be the fifth S2 W9 slot")
        return chain[-1][0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "work", "progress"):
        p.add_argument("--" + key, type=Path, required=True)
    for key in ("run", "branch", "head", "root", "sha256"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--revisions", type=int, required=True)
    p.add_argument("--deadline", type=deadline_arg, required=True)
    p.add_argument("--observer-timeout-s", type=int, choices=(600, 1200, 1500), default=1500)
    a = p.parse_args()
    if not __debug__:
        p.error("Evidence verification needs assertions")
    a.work.mkdir(mode=0o700, exist_ok=False)
    original = a.source.resolve(strict=True)
    target = a.work / "audit-copy.sqlite"
    with a.progress.open("x", encoding="utf-8") as out:
        started = time.monotonic()

        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3),
                              **fields}, sort_keys=True), file=out, flush=True)

        gate = CapacityGate(a.work, memory=2250 * MIB, disk=512 * MIB, deadline=a.deadline, emit=emit,
                            wait_seconds=0)
        pin = {"head": a.head, "root": a.root, "revisions": a.revisions,
               "sqlite_sha256": a.sha256, "sqlite_bytes": original.stat().st_size}
        complete = False
        try:
            with observe(target) as peaks:
                gate.require("before_partial_audit_copy", lambda: pin, starting_memory=4608*MIB,
                             starting_disk=1280*MIB)
                genesis = inspect_partial(original, a.run, a.branch, head=a.head, root=a.root,
                                          revisions=a.revisions, sha256=a.sha256)
                shutil.copyfile(original, target)
                if digest(target) != a.sha256:
                    raise ValueError("Audit copy differs from the exact original")
                career = NativeCareer(target, {"revision_id": genesis, "branch_id": a.branch, "run_id": a.run})
                if checkpoint(career) != pin:
                    raise ValueError("Verified copy does not match pinned Saved ledger")
                gate.require("before_partial_anchor_free_replay", lambda: pin)
                emit("partial_s2w9_verified_before_replay", **pin, saved_slots=5, saved_matches=11,
                     expiry_reached=False, second_season_closed=False)
                result = replay(career, pin, timeout=a.observer_timeout_s)
                if result["audit"]["steps"] != a.revisions - 1 or not no_pending_wal(target):
                    raise ValueError("Partial audit did not preserve exact owned checkpoint")
                emit("partial_anchor_free_replay", **result)
                complete = True
        except AdmissionStopped:
            pass
        finally:
            if digest(original) != a.sha256 or not no_pending_wal(original):
                raise ValueError("Read-only original changed or now needs WAL")
            child = resource.getrusage(resource.RUSAGE_CHILDREN)
            emit("finished" if complete else "stopped", child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
                 child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))
    return 0 if complete else 75


if __name__ == "__main__":
    raise SystemExit(main())
