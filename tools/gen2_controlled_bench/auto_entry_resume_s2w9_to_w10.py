"""Finish only the exact partial generated S2 W9 and witness expiry at W10."""

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
import json
import resource
import shutil
import time

from beta_engine.experiment_gen2.l5store import L5Store
from .auto_entry_capacity import AdmissionStopped, CapacityGate, MIB, deadline_arg, live_clean_record
from .auto_entry_endurance_resume import ObservedCareer, _records, _rehydrate
from .auto_entry_full_season import live_rows
from .auto_entry_partial_w9_audit import inspect_partial, no_pending_wal
from .auto_entry_portfolio_fixture import signed_outcomes
from .auto_entry_resources import observe
from .auto_entry_scale import checkpoint, digest
from .auto_entry_two_completed_seasons import GuardedCutoffProof, cases, only_editions, position


def drive(career, gate, original_pin, emit):
    plans = cases(24)
    s1 = tuple(c for c in plans if not c.season_index)
    s2 = tuple(c for c in plans if c.season_index == 1)
    owned = tuple(c for c in s2 if c.play_week == 9)
    proved = GuardedCutoffProof(s2, gate=gate, career=career, reuse_saved_view=True, season_index=1,
                                week_offset=52, first_retry_stage="decide")
    stat = career.database.stat()
    with closing(L5Store.inspection_reader(str(career.database), career.run, (stat.st_dev, stat.st_ino))) as store:
        top = store.read_header(career.run, original_pin["head"], original_pin["root"])
        # Same authenticated source across both read passes. Requests from other
        # seasons are never used to reconstruct this season's witness state.
        prior = []
        for row in _records(store, top, "tour.receipts"):
            cid, action = row["command_id"], row["request"]["command"]["action"]
            if (action == "resolve-live-entry" and row["result"]["entry"]["week"] >= 52
                    or cid.startswith(("portfolio-transition-after-s2-", "portfolio-play-s2-"))):
                prior.append(row)
        transitions = [t for t in _records(store, top, "tour.transitions")
                       if t["target_week"]["season_index"] == 1]
    _rehydrate(proved, prior, transitions)
    assert set(proved.adopted) == only_editions(owned)
    assert proved.actions["simulated_slots"] == 5 and proved.actions["confirmed_results"] == 0
    proved.verify_complete(only_editions(owned))
    initial_actions = Counter(proved.actions)
    gate.require("before_clean_open", lambda: original_pin)
    with career.serve() as tour:
        started = time.monotonic()
        before = tour.view()
        first = round(time.monotonic() - started, 3)
        clean = live_clean_record(career, before)
        assert (clean["head"], clean["root"], clean["revisions"]) == (
            original_pin["head"], original_pin["root"], original_pin["revisions"])
        assert position(before) == (1, 9) and before["next_slot"]["number"] == 6
        assert before["saved_completed_seasons"] == [0]
        prior_history = {eid: before["edition_evidence"][eid] for eid in only_editions(s1)}
        before_counted = {eid for _, eid in live_rows(before)}
        assert only_editions(s1, 9) <= before_counted and only_editions(s1, 52) <= before_counted
        emit("exact_s2w9_before_write", next_slot=6, first_full_get_s=first, **clean)
        after = proved.drive(tour, 10)
        assert after["saved"] and position(after) == (1, 10) and after["saved_completed_seasons"] == [0]
        delta = proved.actions - initial_actions
        assert dict(delta) == {"simulated_slots": 3, "confirmed_results": 2, "week_transitions": 1}
        ids = only_editions(owned)
        expected = {eid: after["edition_evidence"][eid] for eid in ids}
        retired = {p["player_id"] for p in after["players"] if p["status"] == "retired"}
        counts = {(row["player_id"], a["edition_id"]): (a["qualification_points"], a["main_points"])
                  for row in after["state"]["rankings"][-1]["rows"] for a in row["counted_results"]
                  if a["edition_id"] in ids}
        sport = signed_outcomes(owned, expected, counts, retired=retired)
        counted = {eid for _, eid in live_rows(after)}
        assert not only_editions(s1, 9) & counted and only_editions(s1, 52) <= counted and ids <= counted
        assert {eid: after["edition_evidence"][eid] for eid in prior_history} == prior_history
    end = checkpoint(career)
    assert end["head"] == after["saved_head_revision_id"]
    emit("s2w10_expiry_saved", **end, actual_new_slots=3, new_matches=4, confirmed_editions=2,
         full_w9_matches=15, expired_s1_w9=2, retained_s1_history=len(prior_history),
         later_s1_w52_still_counted=2, sporting=sport)
    return end


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "work", "progress"):
        p.add_argument("--" + key, type=Path, required=True)
    for key in ("run", "branch", "head", "root", "sha256"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--revisions", type=int, choices=(197,), default=197)
    p.add_argument("--deadline", type=deadline_arg, required=True)
    p.add_argument("--cumulative-pause-s", type=int, choices=range(0, 181), metavar="0..180", default=120)
    a = p.parse_args()
    if not __debug__:
        p.error("Evidence verification needs assertions")
    a.work.mkdir(mode=0o700, exist_ok=False)
    source, copy = a.source.resolve(strict=True), a.work / "career.sqlite"
    with a.progress.open("x", encoding="utf-8") as out:
        start = time.monotonic()

        def emit(stage, **record):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - start, 3), **record},
                             sort_keys=True), file=out, flush=True)

        gate = CapacityGate(a.work, memory=2250*MIB, disk=512*MIB, deadline=a.deadline, emit=emit,
                            wait_seconds=180, total_wait_seconds=a.cumulative_pause_s)
        pin = {"head": a.head, "root": a.root, "revisions": a.revisions,
               "sqlite_sha256": a.sha256, "sqlite_bytes": source.stat().st_size}
        complete, career = False, None
        try:
            with observe(copy) as peaks:
                gate.require("before_copy", lambda: pin, starting_memory=4608*MIB, starting_disk=1280*MIB)
                genesis = inspect_partial(source, a.run, a.branch, head=a.head, root=a.root,
                                          revisions=a.revisions, sha256=a.sha256)
                shutil.copyfile(source, copy)
                if digest(copy) != a.sha256:
                    raise ValueError("Disposable clone does not match pinned source")
                career = ObservedCareer(copy, {"revision_id": genesis, "branch_id": a.branch, "run_id": a.run},
                                        120, emit)
                if checkpoint(career) != pin:
                    raise ValueError("Disposable clean position differs from pinned source")
                drive(career, gate, pin, emit)
                complete = True
        except AdmissionStopped:
            if career is not None:
                # The finished disposable original is the checkpoint. No second physical copy.
                emit("stopped_with_clean_saved", **checkpoint(career))
        finally:
            if digest(source) != a.sha256 or not no_pending_wal(source):
                raise ValueError("Immutable input changed")
            use = resource.getrusage(resource.RUSAGE_CHILDREN)
            emit("finished" if complete else "stopped", cumulative_pause_s=round(gate.pause_spent, 3),
                 child_cpu_s=round(use.ru_utime + use.ru_stime, 3), **asdict(peaks))
    return 0 if complete else 75


if __name__ == "__main__":
    raise SystemExit(main())
