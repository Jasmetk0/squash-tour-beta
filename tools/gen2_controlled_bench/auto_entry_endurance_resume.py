"""Resume a proved clean owned synthetic S1 W52 without changing engine timeouts."""

from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import subprocess
import time
from urllib.request import urlopen

from beta_engine.experiment_gen2.l5store import ClosedSeq, Counters, L5Store
from beta_engine.experiment_gen2.runtime_l5 import acc_fold
from tests.api.test_saved_revision_history_api import _free_port
from tests.support.gen2_http import invoke
from tests.support.gen2_native import NativeCareer, NativeTour

from .auto_entry_capacity import AdmissionStopped, CapacityGate, MIB, deadline_arg
from .auto_entry_resources import observe
from .auto_entry_scale import checkpoint, digest
from .auto_entry_two_completed_seasons import (
    GuardedCutoffProof, cases, only_editions, position, retain_clean, run_owned,
)


def _records(store, header, name):
    summary = store.get_json(header["summary"])["closed"][name]
    part = store.get_json(header["components"]["calendar_tour_authority"])["seqs"][name]
    seq = ClosedSeq(name, summary["base"], summary["pages"], summary["tail"])
    if (seq.root != part["closed_root"] or seq.base != part["base"]
            or part["count"] != seq.base + len(part["window"])):
        raise ValueError("Authenticated sequence and projection disagree")
    closed = seq.element_digests(store)
    complete = [*closed, *part["window"]]
    if (acc_fold("0" * 64, closed) != part["closed_acc"]
            or acc_fold(part["closed_acc"], part["window"]) != part["acc"]):
        raise ValueError("Authenticated projection window accumulator differs")
    return [store.get_json(link) for link in complete]


def _read_prefix(original, run, branch, expected):
    """No WAL or SHM is opened or created on the owned original."""
    wal = original.with_name(original.name + "-wal")
    if wal.exists() and wal.stat().st_size:
        raise ValueError("Resume needs a checkpointed, closed original")
    if digest(original) != expected["sqlite_sha256"]:
        raise ValueError("Original SQLite differs from exact witnessed SHA-256")
    store = object.__new__(L5Store)
    store.run_id, store.counters = run, Counters()
    store.db = sqlite3.connect(original.as_uri() + "?immutable=1", uri=True)
    with closing(store):
        store._require_format()
        if store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise ValueError("Cannot resume from a Working Draft")
        chain = store.authenticated_lineage(run, branch, expected_head=(expected["head"], expected["root"]))
        if len(chain) != expected["revisions"] or len(chain) != store.revision_count():
            raise ValueError("Unexpected ancestry or non-source revisions")
        if len(chain) < 2 or chain[-1][2]["change_summary"]["native_creation"]["edition_package"]["package_id"] != (
            "generated-automatic-portfolio-scale"
        ):
            raise ValueError("Only the dedicated generated portfolio is eligible")
        request_by_id = {}
        for _, _, header in reversed(chain):
            for link in header["steps"]:
                request = store.get_json(link)
                command_id = request["command"]["command_id"]
                if command_id in request_by_id:
                    raise ValueError("Duplicate signed command in prefix")
                request_by_id[command_id] = request
        receipts = _records(store, chain[0][2], "tour.receipts")
        if list(request_by_id) != [r["command_id"] for r in receipts] or any(
            request_by_id[r["command_id"]] != r["request"] for r in receipts
        ):
            raise ValueError("Signed ancestry and retained receipts disagree")
        transitions = _records(store, chain[0][2], "tour.transitions")
        final_week = transitions[-1]["target_week"]
        if (final_week["season_index"], final_week["week"], len(transitions)) != (0, 52, 51):
            raise ValueError("Resume expects S1 W52 arrival with no final-week mutations")
        if receipts[-1]["request"]["command"]["action"] != "transition":
            raise ValueError("Last command must be the transition into S1 W52")
        return chain[-1][0], receipts, transitions


@dataclass(frozen=True, slots=True)
class ObservedCareer(NativeCareer):
    startup_seconds: int
    emit: object

    @contextmanager
    def serve(self, *, branch=None, crash_at=None):
        if crash_at is not None:
            raise ValueError("Continuation uses only the ordinary native server")
        env = os.environ.copy()
        for key in ("G2_FAULT", "G2_CRASH", "G2_CRASH_SKIP"):
            env.pop(key, None)
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        now = time.monotonic()
        child = subprocess.Popen(invoke("serve", self.database, "--port", port, *self.owner(branch)), env=env)
        try:
            until = now + self.startup_seconds
            while time.monotonic() < until and child.poll() is None:
                try:
                    with urlopen(base + "/health", timeout=min(2, max(0.05, until - time.monotonic()))) as response:
                        status, body = response.status, json.load(response)
                except OSError:
                    time.sleep(0.2)
                else:
                    if status == 200 and body.get("status") == "ok" and body.get("engine") == "gen2":
                        self.emit("process_ready", startup_s=round(time.monotonic() - now, 3),
                                  startup_observer_s=self.startup_seconds)
                        break
            else:
                self.emit("startup_unavailable", observed_s=round(time.monotonic() - now, 3),
                          startup_observer_s=self.startup_seconds, process_exited=child.poll() is not None)
                raise RuntimeError("Local startup observer did not see native health; do not blindly retry")
            yield NativeTour(base + self.route(branch), child)
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


class PrefixProof(GuardedCutoffProof):
    def execute(self, tour, saved, reviewed):
        reply = super().execute(tour, saved, reviewed)
        if not self.retry_checked:
            assert reviewed["command"]["action"] == "next-slot"
            assert tour.execute(reviewed) == reply
            self.retry_checked = True
        return reply


def _rehydrate(proof, receipts, transitions):
    for t in transitions:
        proof.public.update(t["public_event"]["announced_edition_ids"])
    for r in receipts:
        result = r["result"]
        action = r["request"]["command"]["action"]
        if action != "resolve-live-entry":
            proof.actions[{"transition": "week_transitions", "next-slot": "simulated_slots",
                           "confirm-result": "confirmed_results"}[action]] += 1
            continue
        entry = result["entry"]
        if entry["stage"] == "decide":
            for eid, ranking in entry["rankings"].items():
                assert proof.rankings.setdefault(eid, ranking) == ranking
            proof.latest_applications = {(a["player_id"], a["edition_id"]): a
                                         for a in entry["portfolio_result"]["applications"]}
            for row in entry["resolution"]["validations"]:
                assert row["outcome"] == "valid"
                proof.validated_origins.add((row["player_id"], row["event_id"], entry["week"], entry["ordinal"]))
        elif entry["stage"] == "draw":
            eid = entry["edition_id"]
            assert entry["ranking"] == proof.rankings[eid] and entry["outcome"] == "drawn"
            assert eid not in proof.adopted
            fields = result["approved_field"]
            ids = fields["direct_main_player_ids"] + fields["qualification_player_ids"]
            for pid in ids:
                app = proof.latest_applications[pid, eid]
                assert app["status"] == "confirmed"
                assert (pid, eid, *app["origin_position"]) in proof.validated_origins
            proof.adopted[eid] = set(ids)
        else:
            assert entry["stage"] == "schedule"
        proof.observe_signed_entry(entry)
        proof.actions[entry["stage"]] += 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("original", "work", "progress", "rolling-dir"):
        p.add_argument("--" + key, type=Path, required=True)
    for key in ("run", "branch", "head", "root", "sha256"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--revisions", type=int, required=True)
    p.add_argument("--deadline", type=deadline_arg, required=True)
    p.add_argument("--startup-observer-s", type=int, choices=(90, 120), default=120)
    p.add_argument("--pause-total-max-s", type=float, help="Positive cumulative clean wait budget for this process")
    a = p.parse_args()
    if a.pause_total_max_s is not None and (not math.isfinite(a.pause_total_max_s) or a.pause_total_max_s <= 0):
        p.error("--pause-total-max-s must be positive and finite")
    if not __debug__:
        p.error("Run with assertions enabled")
    a.work.mkdir(mode=0o700, exist_ok=False)
    original = a.original.resolve(strict=True)
    destination = a.work / "career.sqlite"
    with a.progress.open("x", encoding="utf-8") as output:
        started = time.monotonic()

        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3),
                              **fields}, sort_keys=True), file=output, flush=True)

        gate = CapacityGate(a.work, memory=2250 * MIB, disk=512 * MIB, deadline=a.deadline, emit=emit,
                            wait_seconds=180, total_wait_seconds=a.pause_total_max_s)
        expected = {"head": a.head, "root": a.root, "revisions": a.revisions, "sqlite_sha256": a.sha256,
                    "sqlite_bytes": original.stat().st_size}
        stats_finished = False
        career = None
        with observe(destination) as peaks:
            try:
                gate.require("before_clean_copy", lambda: expected, starting_memory=4608*MIB, starting_disk=1280*MIB)
                genesis, receipts, transitions = _read_prefix(original, a.run, a.branch, expected)
                shutil.copyfile(original, destination)
                if digest(destination) != a.sha256:
                    raise ValueError("Clean disposable copy digest mismatch")
                a.rolling_dir.mkdir(mode=0o700, exist_ok=True)
                if a.rolling_dir.stat().st_dev != destination.stat().st_dev:
                    raise ValueError("Rolling copy must remain on the same local temporary filesystem")
                career = ObservedCareer(destination, {"revision_id": genesis, "branch_id": a.branch, "run_id": a.run},
                                        a.startup_observer_s, emit)
                plans = cases(24)
                s1 = tuple(x for x in plans if x.season_index == 0)
                proof = PrefixProof(s1, gate=gate, career=career, reuse_saved_view=True)
                _rehydrate(proof, receipts, transitions)
                assert proof.public == only_editions(s1) == proof.adopted.keys()
                proof.verify_complete()
                assert dict(proof.actions) == {"schedule": 1, "week_transitions": 51, "decide": 48, "draw": 12,
                                               "simulated_slots": 40, "confirmed_results": 10}
                emit("authenticated_prefix", **expected, actions=dict(proof.actions),
                     source=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
                run_owned(career, 1000, plans, emit, gate=gate, retained=a.rolling_dir,
                          replay_timeout=1500, resumed_w52=(expected, proof))
                stats_finished = True
            except AdmissionStopped:
                if career is not None:
                    clean = checkpoint(career)
                    retain_clean(career, clean, a.rolling_dir, gate.disk, emit)
                    emit("stopped_with_clean_saved", **clean)
            finally:
                if digest(original) != a.sha256:
                    raise ValueError("Original under verification must remain byte-identical")
                child = resource.getrusage(resource.RUSAGE_CHILDREN)
                emit("segment_finished" if stats_finished else "segment_stopped",
                     child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
                     child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))
    return 0 if stats_finished else 75


if __name__ == "__main__":
    raise SystemExit(main())
