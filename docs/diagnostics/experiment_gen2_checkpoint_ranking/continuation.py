"""Supplementary opens and continuations. Observe parent GC without changing its policy."""
from __future__ import annotations

import argparse
import gc
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from experiment_gen2_restart_profile import PLANS, close, driver, elapsed, head, mark
from experiment_gen2_slot_matrix import ROOT, digest, emit, file_sha, state
from experiment_gen2_validation_profile import FLAGS


class Observer:
    """Aggregate collection pauses. Inspect parent stack only on generation 2."""
    def __init__(self):
        self.by_generation = [0.0, 0.0, 0.0]
        self.full = []

    def observe(self, phase, info):
        generation = info["generation"]
        if phase == "start":
            self.start = time.perf_counter()
            if generation == 2:
                self.site = "other"
                frame = sys._getframe(1)
                while frame:
                    code = frame.f_code
                    if code.co_name == "compute" and code.co_filename.endswith("parallel_slots.py"):
                        self.site = "pool"
                        break
                    if code.co_name in {"_freeze_heap", "_decode_cp", "_validate_tour"}:
                        self.site = code.co_name
                        break
                    frame = frame.f_back
        else:
            duration = time.perf_counter() - self.start
            self.by_generation[generation] += duration
            if generation == 2:
                self.full.append([self.site, duration])

    def measure(self, operation, *args):
        gc.callbacks.append(self.observe)
        try:
            begin = mark()
            out = operation(*args)
            end = mark()
        finally:
            gc.callbacks.remove(self.observe)
        return out, dict(elapsed(begin, end), gc=self.by_generation, full=self.full,
                         frozen=gc.get_freeze_count(), counters=gc.get_count())


def trial(plan, path, arm, old):
    from beta_engine.experiment_gen2.ledger import u_text

    name, number, _, count = PLANS[plan][:4]
    d, opening = Observer().measure(driver, plan, path)
    try:
        assert d.rt.tagged_events and d.rt.checkpoint_ranking == (arm == "H")
        assert not d.store.counters.blobs_written
        before = state(d.rt)
        assert before == old["open"]["state"] and file_sha(path) == old["open"]["sqlite"]
        record, slot = Observer().measure(d.step, "next-slot", f"{name}-slot-{number + 1}")
        accepted = state(d.rt)
        _, saved = Observer().measure(d.save, record)
        after = state(d.rt)
        assert accepted == old["accepted"] and after == old["saved"]
        stats = d.pool.stats
        assert stats["matches"] == count and stats["parent_fallback"] == stats["restarts"] == 0
        assert d.pool.observer is None and stats["transfer_bytes"] == old["pool"]["transfer_bytes"]
        # Match every previous result after all timers stop.
        for event, expected in zip(d.rt.cp.events[-2:], old["evidence"], strict=True):
            raw = u_text(event.model_dump(mode="json"))
            assert [len(raw.encode()), digest(raw)] == expected["event"]
            for match, reference in zip(event.accepted, expected["matches"], strict=True):
                text = match.model_dump_json()
                assert [match.match_id, len(text.encode()), digest(text)] == reference
        emit("verified", arm=arm, before=before, accepted=accepted, after=after, opening=opening,
             slot=slot, save=saved, operation=record, pool=stats)
    finally:
        close(d)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=("late", "semi"))
    parser.add_argument("db", type=Path)
    parser.add_argument("label", choices=[f"{i}-{j}{a}" for i in (1, 2) for j, a in enumerate("GHHG", 1)])
    args = parser.parse_args()
    if not __debug__ or Path(str(args.db) + "-wal").exists() or os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Use assertions, PYTHONHASHSEED=0 and checkpointed SQLite")
    arm = args.label[-1]
    for key in list(os.environ):
        if key.startswith(("G2_", "BETA_ENGINE_")):
            del os.environ[key]
    flags = dict(FLAGS, G2_CP_RANKING=str(int(arm == "H")))
    os.environ.update(flags)
    archive = ROOT / "docs" / "diagnostics" / "experiment_gen2_restart_decode" / f"{args.plan}.jsonl"
    original = json.loads(archive.read_text().splitlines()[4])["next"]
    sha = file_sha(args.db)
    assert sha == original["open"]["sqlite"]
    emit("input", pin=head(), plan=args.plan, label=args.label, sha=sha,
         observer=file_sha(Path(__file__)), flags=flags)
    with tempfile.TemporaryDirectory() as folder:
        db = shutil.copyfile(args.db, Path(folder) / "copy.sqlite")
        assert file_sha(db) == sha
        trial(args.plan, db, arm, original)
    assert file_sha(args.db) == sha
