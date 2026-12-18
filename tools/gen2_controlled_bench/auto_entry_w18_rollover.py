"""Continue only the authenticated synthetic S2 W18 bookmark to S3 W1."""
import argparse
from dataclasses import asdict
from datetime import datetime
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
from .auto_entry_second_year_continuation import second_year_records
from .auto_entry_scale import checkpoint, digest
from .auto_entry_two_completed_seasons import GuardedCutoffProof, cases, only_editions, retain_clean, run_owned

RUN = "run-dd18cf34e1e004c245c66d8974c5223f"
BRANCH = "branch-dd18cf34e1e004c245c66d8974c5223f"
PIN = {
    "head": "gen2-saved-f2cc95caa5a04f48b59956f33d57be0d",
    "root": "ce025991db034ec98b59b8c2e6865bb0cde0a66cd09cf1d8517d166da4e5bea2",
    "revisions": 235,
    "sqlite_sha256": "59b25b9a1ad0c119b66e05d92e8624ec72363261afbe94f1de36f63618fe1c61",
    "sqlite_bytes": 160575488,
}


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
    if a.deadline > datetime.fromisoformat("2026-12-18T08:30:00+01:00"):
        p.error("Deadline exceeds the fixed overnight cutoff")
    source = a.source.resolve(strict=True)
    if source.stat().st_size != PIN["sqlite_bytes"]:
        p.error("Expected the exact closed synthetic W18 file")
    a.work.mkdir(mode=0o700, exist_ok=False)
    copy = a.work / "career.sqlite"
    retained = a.work / "rolling"
    retained.mkdir(mode=0o700)
    with a.progress.open("x", encoding="utf-8") as output:
        start = time.monotonic()

        def emit(stage, **fields):
            if a.pressure_process_rss and stage in {
                "capacity_admitted", "capacity_paused", "capacity_resumed", "capacity_stopped",
                "pinned_w18_expiry_reopened", "prefix_verified_released",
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
                genesis, receipts, transitions = _read_prefix(source, RUN, BRANCH, PIN, arrival=(1, 18, 69),
                    last_actions=("transition", "resolve-live-entry"))
                shutil.copyfile(source, copy)
                if digest(copy) != PIN["sqlite_sha256"]:
                    raise ValueError("Disposable copy differs from the pinned W18 source")
                career = ObservedCareer(copy, {"revision_id": genesis, "branch_id": BRANCH, "run_id": RUN},
                                        a.startup_observer_s, emit)
                plans = cases(24)
                owned = tuple(c for c in plans if c.season_index == 1)
                proof = GuardedCutoffProof(owned, gate=gate, career=career, reuse_saved_view=True,
                                          season_index=1, week_offset=52, first_retry_stage="decide")
                _rehydrate(proof, *second_year_records(receipts, transitions))
                completed = only_editions(owned, 9) | only_editions(owned, 16)
                assert set(proof.adopted) == completed
                assert proof.actions["simulated_slots"] == 16 and proof.actions["confirmed_results"] == 4
                assert proof.actions["week_transitions"] == 17
                # Played/confirmed Editions differ from those whose signed
                # Entry cutoff has already arrived (for example W23).
                # Prove each from the exact fixed W18 position, not from
                # completion membership or a later mutable inspection.
                expected_main = {case.edition_id: (52 + case.main_open, 2)
                                 for case in owned if 52 + case.main_open <= 69}
                expected_final = {case.edition_id: (53 + case.main_open, 2)
                                  for case in owned if 53 + case.main_open <= 69}
                assert proof.cutoffs == expected_main
                assert proof.final_fields == expected_final
                assert proof.reviewed_deadline_slots == set(expected_main.values()) | set(expected_final.values())
                # Proof keeps selected ranking/application members, not the full
                # receipt or transition wrapper lists.
                del receipts, transitions
                if a.pressure_process_rss:
                    emit("prefix_verified_released")
                run_owned(career, 1000, plans, emit, gate=gate, retained=retained,
                          replay_timeout=None, resumed_w18=(PIN, proof))
                complete = True
            except AdmissionStopped:
                if career is not None:
                    clean = checkpoint(career)
                    retain_clean(career, clean, retained, gate.disk, emit)
                    emit("stopped_with_clean_saved", **clean)
            finally:
                if digest(source) != PIN["sqlite_sha256"] or not no_pending_wal(source):
                    raise ValueError("Immutable W18 source changed")
                use = resource.getrusage(resource.RUSAGE_CHILDREN)
                emit("finished" if complete else "stopped", cumulative_pause_s=round(gate.pause_spent, 3),
                     child_cpu_s=round(use.ru_utime + use.ru_stime, 3), **asdict(peaks))
    return 0 if complete else 75


if __name__ == "__main__":
    raise SystemExit(main())
