"""EXPERIMENT — DO NOT MERGE. Verify shared-process L5 opens on private #2139 copies.

The profile hook runs in the opening threads only. Times include this observer
and serve as test diagnostics. Use the separate unprofiled performance series
for comparisons. CPU and peak RSS are process-wide, thread_cpu is local.
Run as a standalone script inside a fresh Python process.
"""

import argparse
import gc
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from experiment_gen2_fax_open_bench import CUTS, elapsed, identity, mark, sha

from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

MUTATORS = {
    id(fn)
    for fn in (
        gc.disable,
        gc.enable,
        gc.set_threshold,
        gc.set_debug,
        gc.freeze,
        gc.unfreeze,
    )
}


def policy():
    return gc.isenabled(), gc.get_threshold(), gc.get_debug(), gc.get_freeze_count()


def missing_event(store):
    head = store.branch_head("run", "branch")
    header = store.read_header("run", *head)
    digest = store.get_json(header["components"][CP_KEY])["seqs"]["cp.events"]["window"][0]
    store.db.execute("BEGIN IMMEDIATE")
    deleted = store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,))
    assert deleted.rowcount == 1
    return f"Blob {digest[:12]} is missing"


def independently_check_slots(rt):
    """Compare every native success with the legacy serializer and snapshot."""
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2.ledger import u_text

    seq = rt.store.get_json(rt.header["components"][CP_KEY])["seqs"]["cp.events"]
    result = []
    for event, digest in zip(rt.cp.events, seq["window"], strict=True):
        if type(event) is GlobalSlot:
            assert event.snapshot_fingerprint == event._snapshot_fingerprint(compact=True)
            assert u_text(event.model_dump(mode="json")) == rt.store.get_blob(digest)
            result.append(digest)
    return result


def check_open(store, expected, count, rendezvous, failure):
    # Reject even *temporary* changes to the interpreter-wide GC policy.
    # No replacement of functions on the gc module or runtime classes.
    decode = L5Runtime._decode_cp.__code__
    mutators = []
    points = []

    def observe(frame, event, fn):
        if event == "c_call" and id(fn) in MUTATORS:
            mutators.append(fn.__name__)
        elif event == "call" and frame.f_code is decode:
            points.append(policy())
            rendezvous()

    original = policy()
    callbacks = tuple(gc.callbacks)
    changes = store.db.total_changes
    assert sys.getprofile() is None
    info = {"thread_id": threading.get_ident(), "gc_before": original}
    started = time.thread_time()
    start = mark()
    sys.setprofile(observe)
    try:
        try:
            rt = L5Runtime.open(store, "run", "branch")
        except G2IntegrityError as exc:
            assert failure and str(exc) == failure, str(exc)
            info["rejected"] = str(exc)
        else:
            try:
                assert not failure and not rt.pending and len(rt.health.players) == 1040
                assert identity(rt) == expected
                assert sum(len(getattr(e, "accepted", ())) for e in rt.cp.events) == count
                info["head"] = identity(rt)
                assert rt._fax_texts is None and not rt._fax_open
                info["native_slots"] = rt.fax_compared
                if os.getenv("G2_FAX_NATIVE") == "1":
                    assert rt.fax_compared == (8 if count else 0)
                if threading.current_thread() is threading.main_thread() and original[0]:
                    info["verified_slots"] = independently_check_slots(rt)
            finally:
                rt.close()
    finally:
        sys.setprofile(None)
    info["open_close"] = elapsed(start, mark())
    info["thread_cpu"] = round(time.thread_time() - started, 6)
    assert not mutators, mutators
    assert points == ([] if failure else [original]), points
    assert policy() == original and tuple(gc.callbacks) == callbacks
    assert changes == store.db.total_changes
    assert store.branch_head("run", "branch") == (
        expected["revision"],
        expected["root"],
    )
    info.update(gc_at_decode_cp=points, gc_after=policy(), gc_mutators=mutators)
    return info


def one(source, fixture, count, rendezvous, *, corrupt=False):
    expected = {
        "root": fixture["root"],
        "revision": fixture["revision"],
        "cp": fixture["checkpoint"],
        "tour": fixture["tour"],
        "week": 20,
    }
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / "copy.sqlite"
        shutil.copyfile(source, copy)
        assert sha(copy) == fixture["sha256"]
        store = L5Store(copy)
        try:
            failure = missing_event(store) if corrupt else None
            info = check_open(store, expected, count, rendezvous, failure)
            info["sqlite_identity"] = store.file_identity
        finally:
            if corrupt and store.db.in_transaction:
                store.db.execute("ROLLBACK")
            store.close()
        info["unchanged_sha256"] = sha(copy)
        assert info["unchanged_sha256"] == fixture["sha256"]
        return info


def pair(*args):
    # Reach _decode_cp in BOTH open calls before either can finish.
    gate = threading.Barrier(2, timeout=120)
    start = mark()
    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(one, *args, gate.wait) for _ in range(2)]
        rows = [job.result() for job in futures]
    assert rows[0]["sqlite_identity"] != rows[1]["sqlite_identity"]
    assert rows[0]["thread_id"] != rows[1]["thread_id"]
    assert rows[0]["head"] == rows[1]["head"]
    return {"readers": rows, "pair_including_copies": elapsed(start, mark())}


def late_thread(*args):
    def witness():
        return {"thread_id": threading.get_ident(), "gc": policy()}

    witnesses = []
    # Executor starts its first worker on submit, from within _decode_cp.
    with ThreadPoolExecutor(1) as pool:
        assert threading.active_count() == 1
        row = one(*args, lambda: witnesses.append(pool.submit(witness).result(timeout=30)))
    (observer,) = witnesses
    assert observer["thread_id"] != row["thread_id"] and observer["gc"] == row["gc_before"]
    return {"reader": row, "observer": observer}


def check(folder, cut):
    if not __debug__:
        raise RuntimeError("Run these checks with Python assertions enabled")
    assert sys.version_info[:3] == (3, 11, 16)
    assert os.getenv("G2_FAX_SHARED") == os.getenv("G2_FAX_OPEN") == "1"
    assert os.getenv("G2_GC_FREEZE") != "0" and os.getenv("G2_SCOPE") != "fresh"
    assert gc.isenabled() and not gc.get_freeze_count()
    source = folder / (cut + ".sqlite")
    fixture = json.loads((folder / "fixtures.json").read_text())[cut]
    assert sha(source) == fixture["sha256"]
    args = (source, fixture, CUTS[cut][1])
    before = policy()
    result = {"cut": cut, "pid": os.getpid(), "python": sys.version.split()[0]}
    result["pair"] = pair(*args)
    result["late_thread"] = late_thread(*args)
    result["exception"] = one(*args, lambda: None, corrupt=True)
    gc.disable()  # Set up the caller's policy only, outside the observed open/close.
    try:
        result["disabled_exception"] = one(*args, lambda: None, corrupt=True)
        result["initially_disabled"] = one(*args, lambda: None)
        assert not gc.isenabled()
    finally:
        gc.enable()
    assert policy() == before and sha(source) == fixture["sha256"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cut", choices=["start", "before-publish"], default="before-publish")
    print(json.dumps(check(**vars(parser.parse_args())), indent=2, sort_keys=True))
