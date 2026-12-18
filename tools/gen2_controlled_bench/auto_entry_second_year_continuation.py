"""Continue only the authenticated synthetic S2 W10 bookmark to S3 W1."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import resource
import shutil
import time

from .auto_entry_capacity import AdmissionStopped, CapacityGate, MIB, deadline_arg
from .auto_entry_endurance_resume import ObservedCareer, _read_prefix, _rehydrate
from .auto_entry_partial_w9_audit import no_pending_wal
from .auto_entry_resources import observe, tree_sample
from .auto_entry_scale import checkpoint, digest
from .auto_entry_two_completed_seasons import GuardedCutoffProof, cases, only_editions, retain_clean, run_owned

RUN = "run-dd18cf34e1e004c245c66d8974c5223f"
BRANCH = "branch-dd18cf34e1e004c245c66d8974c5223f"
PIN = {
    "head": "gen2-saved-a127433496054e2f9fb7718ed9c870c7",
    "root": "c342df91f40fa2fa3850cdd0b1d24c0e4efdd01047b90dbbc74d8e026c0c628d",
    "revisions": 203,
    "sqlite_sha256": "64f37ad437804f0417ba671ec7066ae6a1c1ad3ec33af09ff63a1c42805ca24e",
    "sqlite_bytes": 135700480,
}


def second_year_records(receipts, transitions):
    selected = []
    for row in receipts:
        command = row["request"]["command"]
        if command["action"] == "resolve-live-entry":
            if row["result"]["entry"]["week"] >= 52:
                selected.append(row)
        elif row["command_id"].startswith(("portfolio-transition-after-s2-", "portfolio-play-s2-",
                                             "portfolio-publish-synthetic-two-seasons-2-")):
            selected.append(row)
    return selected, [t for t in transitions if t["target_week"]["season_index"] == 1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "work", "progress"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--deadline", type=deadline_arg, required=True)
    p.add_argument("--startup-observer-s", type=int, choices=(90, 120), default=120)
    p.add_argument("--cumulative-pause-s", type=int, choices=range(121), default=120, metavar="0..120")
    p.add_argument("--pressure-process-rss", action="store_true",
                   help="Sample parent/child RSS only at existing pressure and preflight events")
    a = p.parse_args()
    if not __debug__:
        p.error("Evidence verification needs assertions")
    source = a.source.resolve(strict=True)
    if source.stat().st_size != PIN["sqlite_bytes"]:
        p.error("Expected the exact closed synthetic W10 file")
    a.work.mkdir(mode=0o700, exist_ok=False)
    copy = a.work / "career.sqlite"
    retained = a.work / "rolling"
    retained.mkdir(mode=0o700)
    with a.progress.open("x", encoding="utf-8") as output:
        start = time.monotonic()

        def emit(stage, **fields):
            if a.pressure_process_rss and stage in {
                "capacity_admitted", "capacity_paused", "capacity_resumed", "capacity_stopped",
                "pinned_w10_expiry_reopened", "prefix_verified_released",
            }:
                fields["process_rss_at_emit_kib"] = tree_sample(os.getpid(), detail=True)
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - start, 3),
                              **fields}, sort_keys=True), file=output, flush=True)

        gate = CapacityGate(a.work, memory=2250*MIB, disk=512*MIB, deadline=a.deadline, emit=emit,
                            wait_seconds=180, total_wait_seconds=a.cumulative_pause_s)
        complete, career = False, None
        with observe(copy) as peaks:
            try:
                gate.require("before_clean_copy", lambda: PIN, starting_memory=4608*MIB,
                             starting_disk=1280*MIB)
                genesis, receipts, transitions = _read_prefix(source, RUN, BRANCH, PIN, arrival=(1, 10, 61))
                shutil.copyfile(source, copy)
                if digest(copy) != PIN["sqlite_sha256"]:
                    raise ValueError("Disposable copy differs from the pinned W10 source")
                career = ObservedCareer(copy, {"revision_id": genesis, "branch_id": BRANCH, "run_id": RUN},
                                        a.startup_observer_s, emit)
                plans = cases(24)
                owned = tuple(c for c in plans if c.season_index == 1)
                proof = GuardedCutoffProof(owned, gate=gate, career=career, reuse_saved_view=True,
                                          season_index=1, week_offset=52, first_retry_stage="decide")
                _rehydrate(proof, *second_year_records(receipts, transitions))
                assert set(proof.adopted) == only_editions(owned, 9)
                assert proof.actions["simulated_slots"] == 8 and proof.actions["confirmed_results"] == 2
                assert proof.actions["week_transitions"] == 9
                proof.verify_complete(only_editions(owned, 9))
                # Proof keeps selected ranking/application members, not the full
                # receipt or transition wrapper lists.
                del receipts, transitions
                if a.pressure_process_rss:
                    emit("prefix_verified_released")
                run_owned(career, 1000, plans, emit, gate=gate, retained=retained,
                          replay_timeout=None, resumed_w10=(PIN, proof))
                complete = True
            except AdmissionStopped:
                if career is not None:
                    clean = checkpoint(career)
                    retain_clean(career, clean, retained, gate.disk, emit)
                    emit("stopped_with_clean_saved", **clean)
            finally:
                if digest(source) != PIN["sqlite_sha256"] or not no_pending_wal(source):
                    raise ValueError("Immutable W10 source changed")
                use = resource.getrusage(resource.RUSAGE_CHILDREN)
                emit("finished" if complete else "stopped", cumulative_pause_s=round(gate.pause_spent, 3),
                     child_cpu_s=round(use.ru_utime + use.ru_stime, 3), **asdict(peaks))
    return 0 if complete else 75


if __name__ == "__main__":
    raise SystemExit(main())
